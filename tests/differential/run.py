"""Run deterministic randomized programs against four LLVM paths and Python."""
import argparse
from collections import Counter
import hashlib
from itertools import zip_longest
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from generate import generate

VARIANTS = ("baseline", "optimized", "o2", "combined")


def save(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def check_output(folder, expected):
    # Inspect captures even after the CLI's own comparison fails. An identical
    # miscompile in all variants would pass a baseline-only comparison.
    for name in VARIANTS:
        if (folder / (name + ".stderr")).read_bytes():
            raise ValueError(f"{name} wrote to stderr")
        actual = (folder / (name + ".stdout")).read_bytes().replace(b"\r\n", b"\n")
        if actual != expected:
            pairs = zip_longest(expected.split(b"\n"), actual.split(b"\n"))
            for i, (reference, got) in enumerate(pairs, 1):
                if reference != got:
                    raise ValueError(f"{name} line {i} expected {reference!r}, got {got!r}")


def run_case(cli, root, seed, record):
    family, program = generate(seed)
    case = root / str(seed)
    case.mkdir()
    source = case / ("program." + program.extension)
    source.write_bytes(program.source.encode("ascii"))
    expected = "".join(f"{x}\n" for x in program.expected).encode("ascii")
    (case / "expected.txt").write_bytes(expected)
    record.update(family=family, flags=list(program.flags), words=len(program.expected),
                  sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    folder = case / "build"
    command = [cli, "benchmark", source, "--runs", "1", "-o", folder, *program.flags]
    with (case / "driver.log").open("wb") as log:
        proc = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=90)
    if proc.returncode:
        if all((folder / (v + ".stdout")).exists() for v in VARIANTS):
            check_output(folder, expected)
        raise ValueError(f"CLI exit {proc.returncode}, see {case / 'driver.log'}")
    check_output(folder, expected)
    info = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    if (info["error"] or [v["id"] for v in info["variants"]] != list(VARIANTS)
            or any(v["status"] != "matched" or v["exit_code"] != 0 for v in info["variants"])):
        raise ValueError("Incomplete comparison or nonzero program exit, see build/report.json")
    # Count programs with at least one observed change, once across both paths.
    active = set()
    for p in info["passes"] + info["combined_passes"]:
        if p["rewrites"]:
            active.add(p["name"])
        if p["interleave_hints"]:
            active.add("interleave-hint")
    record.update(active=sorted(active), status="passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path)
    parser.add_argument("--seed", type=int, default=1500, help="First program seed")
    parser.add_argument("--count", type=int, default=12, help="Number of consecutive seeds")
    parser.add_argument("--out", type=Path, default=Path("out/differential"))
    parser.add_argument("--require-pass", action="append", default=[], metavar="NAME",
                        help="Fail if no program exercises this pass (repeatable)")
    args = parser.parse_args()
    if args.seed < 0 or args.count < 1:
        parser.error("Use a nonnegative seed and a positive count")
    cli = args.cli.resolve()
    version = subprocess.check_output([cli, "--version"], timeout=15, text=True).strip()
    args.out.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="run-", dir=args.out.resolve()))
    print(f"{version}\nResults in {root}", flush=True)
    summary = dict(version=version, first_seed=args.seed, requested=args.count,
                   variants=VARIANTS, passed=0, words_per_variant=0, programs_by_pass=Counter(),
                   status="running", cases=[])
    for seed in range(args.seed, args.seed + args.count):
        record = dict(seed=seed)
        summary["cases"].append(record)
        try:
            run_case(cli, root, seed, record)
        except Exception as exc:
            record.update(status="failed", error=f"{type(exc).__name__} {exc}")
            summary["status"] = "failed"
            save(root / "summary.json", summary)
            print(f"Seed {seed} failed. {record['error']}\n"
                  f'Replay with python "{Path(__file__)}" "{cli}" --seed {seed} --count 1',
                  file=sys.stderr)
            return 1
        summary["passed"] += 1
        summary["words_per_variant"] += record["words"]
        summary["programs_by_pass"].update(record["active"])
        print(seed, record["family"], record["words"], "words matched", *record["active"], flush=True)
        save(root / "summary.json", summary)
    missing = sorted(set(args.require_pass) - set(summary["programs_by_pass"]))
    if missing:
        summary.update(status="failed", missing_passes=missing)
        save(root / "summary.json", summary)
        print("No observed changes for " + ", ".join(missing), file=sys.stderr)
        return 1
    summary["status"] = "passed"
    save(root / "summary.json", summary)
    print(f"{args.count} programs passed, {summary['words_per_variant']} words per variant")
    return 0


if __name__ == "__main__":
    sys.exit(main())

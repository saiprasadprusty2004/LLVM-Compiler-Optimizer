"""Benchmark stock v1.3 and v1.4 against native Clang and its duplicate."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from run import CLI, HERE, ROOT, SIZES, measure

KEYS = ["clang", "combined", "v13", "duplicate"]
SESSIONS = [(7, 1407), (13, 1413)]
PASSES = {"diffusion": "share-shuffles", "graph": "prefetch", "knapsack": "interleave",
          "matrix": "tile"}


def build_all(root, prior):
    def version(exe):
        return subprocess.check_output([exe, "--version"], text=True).strip()

    if version(prior).replace("1.3 /", "1.4 /") != version(CLI) or " 1.3 /" not in version(prior):
        raise ValueError("Expected v1.3 and v1.4 built with the same LLVM version")
    root.mkdir(parents=True, exist_ok=False)
    builds = {}
    for name in SIZES:
        d = root / name
        src = (HERE.parent if name == "diffusion" else HERE) / (name + ".cpp")
        assumptions = ["--single-thread"] if name == "graph" else []
        subprocess.run([CLI, "benchmark", src, "--march=native", *assumptions,
                        "--runs", "1", "-o", d, "--", "3", "7"], check=True)
        subprocess.run([prior, "build", src, "--march=native", "--pipeline", "combined",
                        "-o", d / "prior"], check=True)
        shutil.copyfile(d / "prior/optimized.exe", d / "v13.exe")
        subprocess.run([CLI, "analyze", src, "--march=native", "--pipeline", "combined",
                        "--no-native-passes", "-o", d / "disabled"], check=True)
        subprocess.run(["clang++", "-std=c++20", "-O2", "-march=native", src,
                        "-o", d / "clang.exe"], check=True)
        if (d / "prepared.ll").read_bytes() != (d / "prior/prepared.ll").read_bytes():
            raise ValueError("Prepared IR changed between versions")
        if (d / "disabled/optimized.ll").read_bytes() != (d / "prior/optimized.ll").read_bytes():
            raise ValueError("Disabled native passes changed the v1.3 control")
        info = json.loads((d / "report.json").read_text(encoding="utf-8"))
        stages = {p["name"]: p for p in info["combined_passes"]}
        counts = {k: stages[k]["rewrites"] for k in ("tile", "share-shuffles", "prefetch")}
        counts["interleave"] = stages["llvm-o2"]["interleave_hints"]
        print(name, counts, flush=True)
        builds[name] = dict(cpu=info["cpu"], target=info["target"], counts=counts,
                            version=version(CLI), reference=version(prior))
    (root / "builds.json").write_text(json.dumps(builds, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--prior", type=Path, default=ROOT / "build/v13-control.exe")
    p.add_argument("--cpu", type=int, default=4)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--build-only", action="store_true")
    mode.add_argument("--measure-only", action="store_true")
    args = p.parse_args()
    root = args.folder.resolve()
    if not args.measure_only:
        build_all(root, args.prior.resolve())
    if not args.build_only:
        for arg, seed in SESSIONS:
            dest = root / f"session-{seed}.json"
            if dest.exists():
                raise FileExistsError(dest)
            data = measure(root, seed, arg, 5, args.cpu, KEYS, True)
            dest.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

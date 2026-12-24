"""Check each executable against the reference, then measure balanced paired rounds."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import statistics
import subprocess
import time

ORDERS = {
    "o2": "LLVM O2",
    "v11": "All eight → O2 (v1.1)",
    "reverse": "O2 → all eight",
    "scalar": "Six scalar passes → O2",
    "split": "Six → O2 → prepare, vectorize, unroll",
    "late-vector": "Six, prepare → O2 → vectorize, unroll",
    "late-unroll": "Six, prepare, vectorize → O2 → unroll",
    "unroll-first": "Six, prepare, unroll, vectorize → O2",
    "prep-only": "Six, prepare → O2",
    "no-unroll": "Six, prepare, vectorize → O2",
    "no-vector": "Six, prepare, unroll → O2",
    "no-pre": "O2 with load PRE disabled",
    "clang": "Clang -O2",
}
EXPECTED = b"total=7800602700 weighted=1019073193687729 center=40830"


def measure(folder, blocks, seed, labels=ORDERS, paths=None):
    def run(key, steps=512, tuning=7):
        base = (paths or {}).get(key, folder / key)
        exe = base.with_suffix(".exe") if os.name == "nt" else base
        cmd = [exe, str(steps), str(tuning)]
        start = time.perf_counter_ns()
        result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True,
                                check=True, timeout=60)
        elapsed = (time.perf_counter_ns() - start) / 1e6
        if result.stderr:
            raise RuntimeError(f"{key}: {result.stderr!r}")
        return elapsed, result.stdout

    def timed(key):
        elapsed, output = run(key)
        if output.rstrip(b"\r\n") != EXPECTED:
            raise RuntimeError(f"{key} produced {output!r}")
        return elapsed

    # Include odd and even swaps, one step and both endpoints of the input range.
    checks = [(1, 1), (2, 15), (11, 8)]
    for steps, tuning in checks:
        outputs = {run(key, steps, tuning)[1] for key in labels}
        if len(outputs) != 1:
            raise RuntimeError(f"Output mismatch at {steps}, {tuning}")
    rng = random.Random(seed)
    for key in rng.sample(list(labels), len(labels)):
        timed(key)
    rounds = []
    for block in range(blocks):
        order = rng.sample(list(labels), len(labels))
        for pos in rng.sample(range(len(order)), len(order)):
            rounds.append({key: timed(key) for key in order[pos:] + order[:pos]})
        print(f"Completed {len(rounds)} rounds", flush=True)
    return dict(seed=seed, arguments=[512, 7], checks=checks, warmups=1,
                expected=EXPECTED.decode(), labels=labels, rounds_ms=rounds)


def inspect_loop(folder, key):
    ir = (folder / (key + ".ll")).read_text(encoding="utf-8")
    # Identify the diffusion stencil by its multiply and fixed-point divide.
    hot = [b for b in ir.split("\n\n") if "lshr <" in b and "mul <" in b]
    if len(hot) != 1:
        raise ValueError(f"Expected one vector stencil in {key}. Inspect IR before comparing.")
    body = hot[0]
    asm = subprocess.check_output(["llvm-objdump", "-d", "--no-show-raw-insn",
                                   "--x86-asm-syntax=intel", folder / (key + ".o")], text=True)
    (folder / (key + ".asm")).write_text(asm, encoding="utf-8")
    code = asm.split("Disassembly of section .text:")[-1]
    return dict(loads=body.count("load <"), carries=body.count("phi <"),
                shuffles=body.count("shufflevector"),
                disassembly_digest=hashlib.sha256(code.encode()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--blocks", type=int, default=2, choices=range(1, 9))
    parser.add_argument("--seed", type=int, default=1107)
    args = parser.parse_args()
    folder = args.folder.resolve()
    loops = {k: inspect_loop(folder, k) for k in ORDERS if k != "clang"}
    report = measure(folder, args.blocks, args.seed)
    report["loops"] = loops
    report["llvm"] = subprocess.check_output(["llvm-config", "--version"], text=True).strip()
    (folder / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for key in ORDERS:
        samples = [r[key] for r in report["rounds_ms"]]
        print(key, statistics.median(samples))

"""Isolate the extra unroll after O2 while retaining the same cleanup passes."""
import json
from pathlib import Path
import subprocess
import sys

from run import HERE, ROOT, SIZES, measure

root = Path(sys.argv[1]).resolve()
cpu = int(sys.argv[2]) if len(sys.argv) > 2 else 4
d = root / "graph"
# Build a private copy of the loop stage. Leave the source and CLI untouched.
source = (ROOT / "src/pipeline/Loops.cpp").read_text(encoding="utf-8")
line = "stages.addPass(LoopUnrollPass(opts));"
if source.count(line) != 1:
    raise ValueError("Expected v1.2 loop stage")
variant = d / "skip.cpp"
variant.write_text(source.replace(line, "// Skip just the final unroll pass."), encoding="utf-8")
runner = d / "skip-runner.exe"
subprocess.run(["clang++", "-O2", "-std=c++20", "-Iinclude", "-Isrc/pipeline",
                HERE / "interleave.cpp", variant, "build/liboptimizer.a", "-lLLVM-23",
                "-o", runner], cwd=ROOT, check=True)
out = d / "ablation"
out.mkdir()
subprocess.run([runner, HERE / "graph.cpp", out, "0"], check=True)
for ext in ("ll", "exe"):
    (d / ("skip." + ext)).write_bytes((out / ("ic0." + ext)).read_bytes())

# Restrict this diagnostic process to the workload with an extra successful unroll.
for dataset, seed in [(7, 3407), (13, 3413)]:
    result = measure(root, seed, dataset, 4, cpu, ["clang", "combined", "skip", "duplicate"], True,
                     {"graph": SIZES["graph"]})
    (root / f"graph-{seed}.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(dataset, result["cases"]["graph"]["checks"], flush=True)

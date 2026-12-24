"""Check which pre-vectorization step first changes the heat stencil.

Run after the main experiment. The opt prefix variants are independent of
the native v1.1 driver variants, which serve as controls in the same rounds.
"""

import json
import os
from pathlib import Path
import statistics
import subprocess
import sys

import measure

PREP = ["simplifycfg", "early-cse", "instcombine", "loop-simplify", "lcssa",
        "loop(loop-rotate)", "loop-mssa(licm)", "loop(indvars)", "simplifycfg",
        "instcombine"]


def compile_order(folder, name, passes):
    path = folder / (name + ".ll")
    pipeline = "function(" + ",".join(passes) + "),default<O2>"
    subprocess.run(["opt", "-passes=" + pipeline, "-mcpu=generic", "-relocation-model=pic",
                    "-S", folder / "six/optimized.ll", "-o", path], check=True)
    obj = path.with_suffix(".o")
    subprocess.run(["llc", "-O=2", "-filetype=obj", "-relocation-model=pic",
                    path, "-o", obj], check=True)
    subprocess.run(["clang++", obj, "-o", path.with_suffix(".exe" if os.name == "nt" else "")],
                   check=True)


if __name__ == "__main__":
    d = Path(sys.argv[1]).resolve()
    controls = ["o2", "v11", "split", "clang"]
    probes = {
        "common": PREP[:5],
        "rotate": PREP[:6],
        "indvars": PREP[:5] + [PREP[7]],
        "neither": [x for i, x in enumerate(PREP) if i not in (5, 7)],
    }
    for name, passes in probes.items():
        compile_order(d, name, passes)
    labels = {k: measure.ORDERS[k] for k in controls}
    labels.update({k: ",".join(p) for k, p in probes.items()})
    data = measure.measure(d, 2, 2407, labels)
    data["loops"] = {k: measure.inspect_loop(d, k) for k in labels if k != "clang"}
    (d / "isolate.json").write_text(json.dumps(data, indent=2) + "\n")
    for key in labels:
        print(key, statistics.median(r[key] for r in data["rounds_ms"]),
              data["loops"].get(key, {}).get("loads"))

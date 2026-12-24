"""Measure the v1.3 native pipeline against direct Clang and a no-tiling control."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from run import CLI, HERE, SIZES, measure

KEYS = ["clang", "combined", "untiled", "duplicate"]
SESSIONS = [(7, 1307), (13, 1313)]


def build_all(root):
    root.mkdir(parents=True, exist_ok=False)
    metadata = {}
    for name in SIZES:
        d = root / name
        src = (HERE.parent if name == "diffusion" else HERE) / (name + ".cpp")
        subprocess.run([CLI, "benchmark", src, "--march=native", "--runs", "1",
                        "-o", d, "--", "3", "7"], check=True)
        subprocess.run([CLI, "build", src, "--march=native", "--pipeline", "combined",
                        "--no-tiling", "-o", d / "control"], check=True)
        shutil.copyfile(d / "control/optimized.exe", d / "untiled.exe")
        subprocess.run(["clang++", "-std=c++20", "-O2", "-march=native", src,
                        "-o", d / "clang.exe"], check=True)
        info = json.loads((d / "report.json").read_text(encoding="utf-8"))
        if info["march"] != "native" or (d / "prepared.ll").read_bytes() != (
                d / "control/prepared.ll").read_bytes():
            raise ValueError("Expected identical native input IR")
        stage = next(p for p in info["combined_passes"] if p["name"] == "tile")
        equal = (d / "combined.ll").read_bytes() == (d / "control/optimized.ll").read_bytes()
        if bool(stage["rewrites"]) == equal or bool(stage["rewrites"]) != (name == "matrix"):
            raise ValueError("Unexpected tiling decision on " + name)
        metadata[name] = dict(cpu=info["cpu"], target=info["target"], tile=stage, same_ir=equal)
    (root / "builds.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--cpu", type=int, default=4)
    parser.add_argument("--build-only", action="store_true")
    parser.add_argument("--measure-only", action="store_true")
    args = parser.parse_args()
    root = args.folder.resolve()
    if not args.measure_only:
        build_all(root)
    if not args.build_only:
        for dataset, seed in SESSIONS:
            path = root / f"session-{seed}.json"
            if path.exists():
                raise FileExistsError(path)
            result = measure(root, seed, dataset, 5, args.cpu, KEYS, True)
            path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

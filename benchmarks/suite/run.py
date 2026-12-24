"""Build and time v1.2, Clang and matched vector interleaving experiments on CLANG64."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CLI = ROOT / "build/llvm-optimizer.exe"
RUNNER = ROOT / "build/interleave.exe"
SIZES = {"diffusion": 512, "graph": 32, "knapsack": 6144, "matrix": 24}
KEYS = ["clang", "combined", "o2", "ic2", "ic4", "clang2", "clang4"]
NATIVE_KEYS = ["clang", "combined", "native", "clang-native"]


def build(root):
    def call(*cmd):
        subprocess.run(cmd, check=True, cwd=ROOT, timeout=180)

    root.mkdir(parents=True, exist_ok=False)
    clang = ["clang++", "-std=c++20", "-O2"]
    call(*clang, "-Iinclude", HERE / "interleave.cpp", "build/liboptimizer.a",
         "-lLLVM-23", "-o", RUNNER)
    for name in SIZES:
        src = (HERE.parent if name == "diffusion" else HERE) / (name + ".cpp")
        d = root / name
        call(CLI, "benchmark", src, "--runs", "1", "-o", d, "--", "2", "7")
        call(*clang, src, "-o", d / "clang.exe")
        call(*clang, "-fno-discard-value-names", "-S", "-emit-llvm", src, "-o", d / "clang.ll")
        for n in ["0", "2", "4"]:
            call(RUNNER, src, d, n)
            if n != "0":
                call(*clang, "-mllvm", "-force-vector-interleave=" + n, src,
                     "-o", d / f"clang{n}.exe")


def build_native(root):
    # Match the CLI's frontend flags and mem2reg preparation. The tagged
    # executable accepts target-specific function attributes through .ll input.
    for name in SIZES:
        d = root / name
        src = (HERE.parent if name == "diffusion" else HERE) / (name + ".cpp")
        clang = ["clang++", "-std=c++20", "-O2", "-march=native"]
        subprocess.run([*clang, src, "-o", d / "clang-native.exe"], check=True)
        subprocess.run([*clang, "-S", "-emit-llvm", "-Xclang", "-disable-llvm-passes",
                        "-fno-discard-value-names", src, "-o", d / "raw.ll"], check=True)
        subprocess.run(["opt", "-passes=mem2reg", "-S", d / "raw.ll", "-o",
                        d / "host.ll"], check=True)
        subprocess.run([CLI, "build", d / "host.ll", "--cxx", "--pipeline", "combined",
                        "-o", d / "host"], check=True)
        shutil.copyfile(d / "host/optimized.exe", d / "native.exe")


def timed(path, args):
    # The Windows cycle counter supplements launch-to-exit time on a busy host.
    t = time.perf_counter_ns()
    with subprocess.Popen([path, *map(str, args)], stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        try:
            out, err = proc.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            raise
        ms = (time.perf_counter_ns() - t) / 1e6
        if err or proc.returncode:
            raise RuntimeError((path, args, proc.returncode, err))
        cycles = ctypes.c_ulonglong()
        if not ctypes.windll.kernel32.QueryProcessCycleTime(wintypes.HANDLE(proc._handle),
                                                            ctypes.byref(cycles)):
            raise ctypes.WinError()
    return out, {"ms": ms, "cycles": cycles.value}


def validate(root, name, args, paths):
    d = root / name
    if "ic2" in paths and (d / "combined.ll").read_bytes() != (d / "ic0.ll").read_bytes():
        raise ValueError("Default experimental runner changed IR for " + name)
    result = {}
    for case in [(1, 1), (3, 15), args]:
        reference, _ = timed(d / "baseline.exe", case)
        for key, path in paths.items():
            out, _ = timed(path, case)
            if out != reference:
                raise ValueError((key, case, out, reference))
        result[" ".join(map(str, case))] = reference.decode().strip()
    return result, reference


def measure(root, seed, dataset, blocks, cpu, keys, control, sizes=SIZES):
    k32 = ctypes.windll.kernel32
    handle = wintypes.HANDLE(-1)
    if cpu is not None:
        if not 0 <= cpu < min(os.cpu_count(), 64):
            raise ValueError("Expected an available logical processor")
        if not k32.SetProcessAffinityMask(handle, ctypes.c_size_t(1 << cpu)):
            raise ctypes.WinError()
    rng = random.Random(seed)
    data = dict(dataset=dataset, seed=seed, blocks=blocks, logical_cpu=cpu, control=control,
                version=subprocess.check_output([CLI, "--version"], text=True).strip(),
                clang=subprocess.check_output(["clang++", "--version"], text=True).splitlines()[0],
                cases={})
    refs, binaries = {}, {}
    for name, size in sizes.items():
        args = (size, dataset)
        d = root / name
        binaries[name] = {}
        for i, k in enumerate(keys):
            src = d / ("clang.exe" if k == "duplicate" else f"{k}.exe")
            if control:
                dest = d / f"check-{seed}" / str(i) / "program.exe"
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dest)
                src = dest
            binaries[name][k] = src
        checks, refs[name] = validate(root, name, args, binaries[name])
        hashes = {k: hashlib.sha256(path.read_bytes()).hexdigest() for k, path in binaries[name].items()}
        if control and hashes["duplicate"] != hashes["clang"]:
            raise ValueError("Duplicate control changed")
        data["cases"][name] = dict(args=args, checks=checks, hashes=hashes, rounds=[])
    print("Correctness checks and warm-ups passed", flush=True)
    for block in range(blocks):
        # Shuffle programs between groups so changes in host load affect all of them.
        for name in rng.sample(list(sizes), len(sizes)):
            case = data["cases"][name]
            order = rng.sample(keys, len(keys))
            for start in rng.sample(range(len(order)), len(order)):
                row = {}
                for key in order[start:] + order[:start]:
                    path = binaries[name][key]
                    out, row[key] = timed(path, case["args"])
                    if out != refs[name]:
                        raise ValueError((name, key, out, refs[name]))
                case["rounds"].append(row)
            print(name, len(case["rounds"]), "rounds", flush=True)
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--build", action="store_true", help="Create a new output folder and compile")
    p.add_argument("--native", action="store_true", help="Compare portable and host-specific builds")
    p.add_argument("--control", action="store_true", help="Use equal filenames and duplicate Clang")
    p.add_argument("--blocks", type=int, choices=range(1, 11), default=2)
    p.add_argument("--seed", type=int, default=1507)
    p.add_argument("--dataset", type=int, choices=range(1, 16), default=7)
    p.add_argument("--cpu", type=int)
    args = p.parse_args()
    root = args.folder.resolve()
    if args.build:
        build(root)
    dest = root / f"session-{args.seed}.json"
    if dest.exists():
        p.error("Use a fresh seed for a new session")
    if args.native and not all((root / name / "native.exe").exists() for name in SIZES):
        build_native(root)
    keys = list(NATIVE_KEYS if args.native else KEYS)
    if args.control:
        keys.append("duplicate")
    data = measure(root, args.seed, args.dataset, args.blocks, args.cpu, keys, args.control)
    dest.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

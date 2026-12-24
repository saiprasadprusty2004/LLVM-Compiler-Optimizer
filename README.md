# LLVM Compiler Optimizer

[![Ubuntu tests](https://github.com/saiprasadprusty2004/LLVM-Compiler-Optimizer/actions/workflows/ci.yml/badge.svg)](https://github.com/saiprasadprusty2004/LLVM-Compiler-Optimizer/actions/workflows/ci.yml)

Inspect eight optimization stages, build an executable, and compare four pipelines from one C, C++ or LLVM IR file. The default pipeline combines six custom integer and control-flow passes with LLVM's loop vectorizer and unroller. This C++20 project uses LLVM 23 and produces offline HTML and JSON reports.

## Compare the new loop optimizations

[v1.1 comparison report](docs/diffusion-eight/comparison.html) · [Paired timing samples](docs/diffusion-eight/comparison.json) · [IR and pass remarks](docs/diffusion-eight/report.html)

On the 512-step [heat diffusion simulation](benchmarks/diffusion.cpp), the extended pipeline reduced median runtime from **965.21 ms to 338.07 ms** across 20 paired rounds on Windows. A direct Clang 23.1.8 `-O2` build took **193.51 ms**. This closes 81.3% of the original time gap on this workload. The extended pipeline followed by LLVM O2 took 333.42 ms, slower than target-aware LLVM O2 alone at 215.10 ms.

After building, run this comparison from a PowerShell session configured as described below. Use fresh output directories for subsequent runs. The first command also produces the standard four-way report in a separate timing series.

```powershell
./build/llvm-optimizer benchmark benchmarks/diffusion.cpp --runs 16 -o out/diffusion-eight -- 512 7
./build/llvm-optimizer build benchmarks/diffusion.cpp --pipeline five -o out/diffusion-eight/five
clang++ -O2 -std=c++20 benchmarks/diffusion.cpp -o out/diffusion-eight/clang-direct.exe
python benchmarks/compare.py out/diffusion-eight
```

Open `out/diffusion-eight/comparison.html` for the paired results and `report.html` for IR, vector widths and unrolling remarks. The [comparison script](benchmarks/compare.py) also works on Linux with the same executables without the `.exe` extension.

## Original five passes

**Start with [transform.ll](examples/transform.ll).** The five passes reduce this function from 16 instructions to 11. One of the most interesting changes leaves the count unchanged. Loop-invariant code motion moves a multiplication out of the loop so it runs once instead of once per iteration.

| Pass | Change in the example | Instructions |
| --- | --- | ---: |
| Constant folding | Compute `2 + 2` | 16 → 15 |
| Algebraic simplification | Remove the addition of zero | 15 → 14 |
| Sparse conditional constant propagation | Resolve the comparison and discard the unreachable alternative | 14 → 12 |
| Loop-invariant code motion | Move `scale * 4` into the loop preheader | 12 → 12 |
| Dead code elimination | Remove a multiplication whose value is unused | 12 → 11 |

[Inspect the IR comparison](docs/demo/report.html) · [Read the pass counts](docs/demo/report.json) · [Review the algorithms and tests](docs/design.md)

## Run the demo

After building, run these commands from the repository root. On Windows, use the PowerShell setup below in each new shell.

```sh
./build/llvm-optimizer analyze examples/transform.ll --pipeline five
./build/llvm-optimizer analyze benchmarks/diffusion.cpp --pass vectorize
./build/llvm-optimizer build examples/scale.cpp
./build/llvm-optimizer benchmark benchmarks/mix.c --runs 9 -- 100000000
```

- **analyze** saves `prepared.ll`, `optimized.ll`, `report.html` and `report.json`. Select a stage with `--pass fold|simplify|sccp|licm|dce|strength-reduction|vectorize|unroll`. The loop stages include preparation. A standalone function needs no entry point.
- **build** also writes `optimized.exe` on Windows or `optimized` on Linux. It links complete programs for the local target. Use `--cxx` for an IR file that needs the C++ runtime.
- **benchmark** executes the program. Use trusted, deterministic inputs that need no interactive input. Pass program arguments after `--`. Each process has a 60-second limit. The default is seven measured runs per variant, with one warm-up.

All commands accept `--pipeline five` for the original custom passes. The standard O2 comparison now uses the target cost model with either selection. Results go to a fresh directory under `out/`. Use `-o NEW_DIRECTORY` to choose another location. A failed link preserves the IR and report. Open the HTML file directly in a browser. GitHub displays the source of HTML files, so download the sample or open it from a checkout.

## Build on Windows

Install [MSYS2](https://www.msys2.org/) and Python 3. In an MSYS2 **CLANG64** shell, update packages, reopening the shell if requested. Install the matching LLVM 23 tools.

```sh
pacman -Syu
pacman -S --needed mingw-w64-clang-x86_64-{clang,llvm,llvm-tools,lld,cmake,ninja}
```

In PowerShell, from the repository root, run the following. The first line sets the toolchain path for this session, including the DLLs used by the executables.

```powershell
. ./scripts/Use-LLVM.ps1
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel 2
ctest --test-dir build --output-on-failure
```

The helper checks the user-local MSYS2 installation and `C:\msys64`. For another installation, pass `-Prefix 'D:\msys64\clang64'`. MSYS2 is a rolling distribution. Check `llvm-config --version` before building. The sample reports used 23.1.8.

## Build on Ubuntu 24.04

Install Clang 23, LLVM development libraries, LLVM tools, Ninja, CMake and Python 3. The [Ubuntu workflow](.github/workflows/ci.yml) uses the [LLVM package repository](https://apt.llvm.org/) and shows the installation commands.

```sh
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DLLVM_DIR=/usr/lib/llvm-23/lib/cmake/llvm \
  -DCMAKE_C_COMPILER=clang-23 -DCMAKE_CXX_COMPILER=clang++-23
cmake --build build --parallel 2
ctest --test-dir build --output-on-failure
```

## Historical benchmark examples

See the [initial comparison](docs/diffusion-512/comparison.html) for the original 133,171,200 cell updates per execution. To reproduce it on Windows, use the following commands from commit `86ddf14`.

```powershell
./build/llvm-optimizer benchmark benchmarks/diffusion.cpp --runs 16 -o out/diffusion-512 -- 512 7
clang++ -O2 -std=c++20 benchmarks/diffusion.cpp -o out/diffusion-512/clang-direct.exe
python docs/diffusion-512/repeat.py
```

The [sample workload](benchmarks/mix.c) ran 100 million iterations on Windows with LLVM 23.1.8. Every variant printed `1392620911` and exited successfully. The medians below describe this run only.

| IR pipeline | IR instructions | Median runtime | Range over 9 runs |
| --- | ---: | ---: | ---: |
| Prepared IR | 32 | 119.77 ms | 115.77–125.76 ms |
| Custom | 32 | 121.22 ms | 114.92–124.89 ms |
| LLVM `-O2` | 29 | 173.89 ms | 167.65–192.10 ms |
| Custom then LLVM `-O2` | 29 | 160.81 ms | 156.15–168.98 ms |

The custom pipeline moved one multiplication. Its runtime range overlaps the baseline. Adding the passes before LLVM's standard pipeline reduced the median on this workload. Repeat on several workloads and machines before drawing a broader conclusion.

[Sample HTML](docs/performance/report.html) · [Raw timing data](docs/performance/report.json) · [Measurement method](docs/design.md#measurements)

![Four pipeline measurements and observed runtime ranges](docs/performance/preview.png)

## Scope

Each command takes one translation unit or textual IR module. The custom passes focus on scalar integers and direct branches. LLVM handles dependence checks, vector tails and unroll profitability. Tests cover representative cases and do not prove equivalence for arbitrary programs. See [design and limitations](docs/design.md) for the exact rules.

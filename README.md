# LLVM Compiler Optimizer

[![Ubuntu tests](https://github.com/saiprasadprusty2004/LLVM-Compiler-Optimizer/actions/workflows/ci.yml/badge.svg)](https://github.com/saiprasadprusty2004/LLVM-Compiler-Optimizer/actions/workflows/ci.yml)

Inspect optimization passes, build an executable, and compare four pipelines from one C, C++ or LLVM IR file. The C++20 optimizer uses LLVM 23 and writes offline HTML and JSON reports.

## v1.5 · Randomized differential testing

**72 generated programs passed across all four pipelines.** The Windows release run compared 60,028 output values per pipeline with independent Python calculations. All 240,112 comparisons matched. Seeds 1500–1571 generated 12 distinct programs in each of six families using Python 3.12.2 and LLVM 23.1.8.

[Test guide](tests/differential/README.md) · [Generator](tests/differential/generate.py) · [12 fixed seeds](docs/differential-v15/fixed.json) · [60 additional seeds](docs/differential-v15/extended.json)

Randomized C, C++ and LLVM IR programs exercise integer wraparound, branches, loop boundaries, matrix tiling, two-buffer updates, vector shuffles and indirect lookups. The Python check catches shared incorrect results even when the four executables agree. The Windows runs recorded tiling, shuffle sharing, prefetching and interleave hints in 12 programs each. These are bounded correctness checks.

```sh
ctest --test-dir build -R differential --output-on-failure
python tests/differential/run.py build/llvm-optimizer --seed 1512 --count 60
python tests/differential/run.py build/llvm-optimizer --seed 1517 --count 1
```

On Windows use `build/llvm-optimizer.exe` in the Python commands. CTest runs 12 fixed seeds. GitHub Actions adds six new seeds per workflow run. On a failure the runner prints a replay command and keeps the source, expected output, logs and available IR. The [test guide](tests/differential/README.md) explains how to inspect the first difference.

## v1.4 · Shared SIMD shuffles, indirect prefetching and loop interleaving

[Offline report](docs/native-v14/comparison.html) · [Paired results](docs/native-v14/summary.json) · [Reproduce the study](benchmarks/suite/README.md) · [Pass implementation](src/passes/Native.cpp) · [Safety and cost checks](docs/design.md#native-loop-optimizations-in-v14)

**Graph traversal took 23.8% less time than direct Clang in the median paired round and 21.0% less than v1.3.** Matrix multiplication retained the v1.3 tiling advantage. Heat diffusion and knapsack had small paired leads, but their pooled medians favored Clang. Neither establishes a clear win.

| Workload | Clang `-O2 -march=native` | v1.3 | v1.4 | Paired time Δ vs Clang | v1.4 wins |
| --- | ---: | ---: | ---: | ---: | ---: |
| Matrix multiplication | 113.24 ms | 78.53 ms | **73.60 ms** | −35.68% | 37/40 |
| Graph traversal | 186.47 ms | 202.76 ms | **130.64 ms** | −23.78% | 35/40 |
| Heat diffusion | 93.53 ms | 107.12 ms | 94.88 ms | −3.63% | 24/40 |
| 0/1 knapsack | 120.97 ms | 116.45 ms | 127.82 ms | −0.93% | 22/40 |

The time columns show independent medians. The paired column takes the median of v1.4's percentage change within each round. Timing varied substantially on this Windows host (Core i7-10750H, LLVM 23.1.8). Even two identical Clang executables differed by 24% in the paired graph comparison on input 13. The [report](docs/native-v14/comparison.html) includes per-input results and process cycles. All 640 timed runs matched the prepared reference.

In this build, sharing shifts cut the diffusion loop's cross-lane permutations from four to two per 16 cells. Graph traversal prefetched both ends of a row four queue entries ahead. LLVM interleaved eight vector groups in the main knapsack loop. Matrix IR matched v1.3 byte for byte.

```sh
./build/llvm-optimizer analyze benchmarks/diffusion.cpp --pipeline combined --march=native
./build/llvm-optimizer build benchmarks/suite/knapsack.cpp --pipeline combined --march=native
./build/llvm-optimizer benchmark benchmarks/suite/graph.cpp --march=native --single-thread --runs 7 -- 32 7
```

The new passes target eligible x86-64 AVX2 loops with `--march=native`. Use `--no-native-passes` to keep CPU targeting and tiling while disabling all three. **Only use `--single-thread` for single-threaded execution with no asynchronous access to the arrays.** This promise allows speculative reads of mutable non-thread-local queues. The default skips those reads.

## v1.3 · Native CPU targeting and matrix tiling

[Benchmark report](docs/native-v13/comparison.html) · [Paired results](docs/native-v13/summary.json) · [Reproduce all four workloads](benchmarks/suite/README.md) · [Tiling implementation](src/passes/Tiling.cpp)

**The tiled matrix program completed in 67.08 ms versus 104.28 ms for Clang, a 1.55× speedup by median runtime.** It beat direct Clang `-O2 -march=native` in 38 of 40 rounds on an Intel Core i7-10750H with LLVM 23.1.8 on Windows. Disabling tiling gave a median of 104.71 ms.

| Workload | Clang native | v1.3 native | v1.3 untiled | v1.3 wins vs Clang |
| --- | ---: | ---: | ---: | ---: |
| Matrix multiplication | 104.28 ms | **67.08 ms** | 104.71 ms | 38/40 |
| Heat diffusion | 76.24 ms | 79.57 ms | 81.40 ms | 12/40 |
| 0/1 knapsack | 102.98 ms | 102.96 ms | 103.45 ms | 23/40 |
| Breadth-first search | 166.96 ms | 159.62 ms | 167.11 ms | 20/40 |

The table shows pooled medians for two inputs. The [report](docs/native-v13/comparison.html) also shows within-round differences, including a **34.0%** median time reduction for the matrix workload. The pass left the other three programs' IR unchanged. Timing variation and the duplicate Clang control make small leads inconclusive. All 640 timed executions matched the reference output.

```sh
./build/llvm-optimizer analyze benchmarks/suite/matrix.cpp --pass tile --march=native
./build/llvm-optimizer build benchmarks/suite/matrix.cpp --pipeline combined --march=native
./build/llvm-optimizer benchmark benchmarks/suite/matrix.cpp --march=native --runs 7 -- 24 7
```

The default target remains portable. Use `--march=native` or `-march=native` for the current host. Native executables may require instructions unavailable on another CPU. Tiling runs automatically on eligible loops. Add `--no-tiling` for a matched control. The combined pipeline runs six scalar passes, matrix tiling, LLVM O2, then vectorization and unrolling. See the [eligibility rules](docs/design.md#matrix-tiling-and-native-targeting).

## v1.2 moves LLVM -O2 ahead of loop preparation

[Paired benchmark report](docs/diffusion-v12/comparison.html) · [All 250 samples](docs/diffusion-v12/comparison.json) · [Four-way CLI report](docs/diffusion-v12/report.html) · [Reproduce the comparison](benchmarks/order/README.md)

The v1.2 combined pipeline ran **six scalar passes → LLVM -O2 → loop preparation and vectorization → unrolling and cleanup**. In the [diffusion simulation](benchmarks/diffusion.cpp), LLVM could reuse two neighboring vectors across iterations. The inner loop contained three vector loads instead of five.

On Windows with LLVM 23.1.8, v1.2 reduced the pooled median runtime by **26.9%** and finished ahead of v1.1 in **43 of 50 paired rounds**. Each run updated 133,171,200 cells. All five builds produced the same checksum.

| Pipeline | Session 1 median | Session 2 median | Pooled median |
| --- | ---: | ---: | ---: |
| v1.1 combined | 336.05 ms | 548.24 ms | 457.10 ms |
| **v1.2 combined** | **247.44 ms** | **432.14 ms** | **333.92 ms** |
| LLVM -O2 | 232.58 ms | 483.45 ms | 316.93 ms |
| Direct Clang -O2 | 219.40 ms | 409.35 ms | 305.33 ms |
| Custom eight stages | 415.21 ms | 580.76 ms | 479.99 ms |

Each session used 25 rounds with balanced execution positions. Timings varied substantially between sessions. The two sessions agree on the improvement over v1.1 and disagree on the ranking against LLVM -O2. The four-way CLI report is a separate run. See the [design notes](docs/design.md#combined-pipeline-in-v12) for the pass-order investigation.

```sh
./build/llvm-optimizer analyze benchmarks/diffusion.cpp --pipeline combined
./build/llvm-optimizer build benchmarks/diffusion.cpp --pipeline combined
./build/llvm-optimizer benchmark benchmarks/diffusion.cpp --runs 16 -- 512 7
```

The benchmark includes Combined by default. Use `--pipeline combined` for analyze or build. The HTML and JSON reports show the actual stage sequence and instruction counts.

## Earlier loop optimizations in v1.1

[v1.1 comparison report](docs/diffusion-eight/comparison.html) · [Paired timing samples](docs/diffusion-eight/comparison.json) · [IR and pass remarks](docs/diffusion-eight/report.html)

On the 512-step [heat diffusion simulation](benchmarks/diffusion.cpp), the extended pipeline reduced median runtime from **965.21 ms to 338.07 ms** across 20 paired rounds on Windows. A direct Clang 23.1.8 `-O2` build took **193.51 ms**. This closes 81.3% of the original time gap on this workload. The extended pipeline followed by LLVM O2 took 333.42 ms, slower than target-aware LLVM O2 alone at 215.10 ms.

To reproduce this earlier comparison, build the `v1.1` tag and run these commands in a PowerShell session configured as described below. Use fresh output directories for subsequent runs. The first command also produces the standard four-way report in a separate timing series.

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

- **analyze** saves `prepared.ll`, `optimized.ll`, `report.html` and `report.json`. Select a stage with `--pass fold|simplify|sccp|licm|dce|strength-reduction|tile|vectorize|unroll`. With `--march=native` you can also inspect `interleave`, `share-shuffles` or `prefetch` on prepared IR. The vectorizer and unroller include preparation. A standalone function needs no entry point.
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

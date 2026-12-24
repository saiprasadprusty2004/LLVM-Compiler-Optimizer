# Checking where LLVM O2 belongs

The v1.2 benchmark now runs six scalar stages, LLVM O2 and then both loop stages in its combined variant. This directory contains the original pass-order experiment and a check against the v1.1 executable. The experiment targets the Windows CLANG64 environment with LLVM 23 and the dynamic LLVM library.

## Verify v1.2 against the tag

Build v1.2 as described in the project README. Run the commands below from the v1.2 repository root. The detached worktree keeps v1.1 separate. Both executables must compile the same source path so the prepared IR is byte-identical.

```powershell
. ./scripts/Use-LLVM.ps1
git worktree add --detach build/source-v11 v1.1
cmake -S build/source-v11 -B build/legacy -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/legacy --parallel 2
./build/legacy/llvm-optimizer benchmark benchmarks/diffusion.cpp --runs 1 -o out/verification-v11 -- 512 7
./build/llvm-optimizer benchmark benchmarks/diffusion.cpp --runs 16 -o out/diffusion-v12 -- 512 7
clang++ -std=c++20 -O2 benchmarks/diffusion.cpp -o out/diffusion-v12/clang-direct.exe
python benchmarks/order/verify.py out/verification-v11 out/diffusion-v12
```

The first CLI invocation produces v1.1 binaries. The comparison uses fresh samples from both builds. It checks identical prepared and control IR, pass order, checksums, exit codes and stderr. It records static vector load counts and a digest of the object disassembly. Open `comparison.html` for paired results and `report.html` for the separate four-way benchmark.

## Reproduce the exploratory pass-order study

Use a fresh directory. The emitter writes a separate executable and IR file for each ordering. The second invocation disables load partial redundancy elimination in a separate process so it cannot affect the other variants.

```powershell
. ./scripts/Use-LLVM.ps1
cmake --build build --parallel 2
clang++ -std=c++20 -O2 -Iinclude -Isrc benchmarks/order/emit.cpp build/liboptimizer.a -lLLVM-23 -o build/order-emit.exe
$dir = 'out/order-repeat'
./build/order-emit.exe benchmarks/diffusion.cpp $dir
./build/order-emit.exe benchmarks/diffusion.cpp $dir no-pre
clang++ -std=c++20 -O2 benchmarks/diffusion.cpp -o "$dir/clang.exe"
python benchmarks/order/measure.py $dir
./build/llvm-optimizer analyze benchmarks/diffusion.cpp --pipeline five -o "$dir/five"
./build/llvm-optimizer analyze "$dir/five/optimized.ll" --pass strength-reduction -o "$dir/six"
python benchmarks/order/isolate.py $dir
python benchmarks/order/report.py $dir
```

## Read the experiment

Each ordering starts with a clone of one prepared module. The emitter recreates v1.1 by calling the eight custom stages followed by the standard pipeline. The separate Clang build is an external reference. The input is the same 512 × 512 diffusion grid for 512 steps with tuning 7. The simulation updates 510 × 510 interior cells per step.

| Symbol | Meaning in the emitter |
| --- | --- |
| O | LLVM's target-aware default O2 pipeline |
| A | Full eight-stage v1.1 pipeline |
| S | First six stages, including the original LICM and strength reduction |
| P | Loop preparation from v1.1, separated from vectorization |
| V | LLVM vectorizer with its normal legality and profitability checks |
| U | v1.1 unrolling and cleanup |

The timer includes process creation and output capture. It excludes compilation and report generation. Every group of 13 rounds starts with a shuffled list and runs all its cyclic rotations in random order. Each executable therefore appears equally often in each position. The default uses two groups. Check both the median time and its variation before ranking similar orderings.

The script compares output at three additional parameter settings, then checks the full workload against its reference checksums on every invocation. It counts vector loads and loop-carried vectors in the IR block with the stencil's multiply and right shift. These are static counts per vector iteration. They do not measure cache misses or hardware stalls.

The optional follow-up in `isolate.py` uses the same six scalar transformations. It runs LLVM's `opt` on four different preparation sequences before O2. The common prefix simplifies control flow and loops, eliminates common expressions, combines instructions and creates loop-closed SSA form. Two probes add either rotation or induction-variable normalization to that prefix. The fourth uses the full preparation sequence except those two steps. The timing harness repeats four controls alongside them.

To inspect the earlier scalar transformation, use LLVM 23 on the six-pass IR. Inspect the dumps for the values carried from one column to the next by phi nodes. These extra diagnostic commands are separate from the timed library builds. The function name below is specific to the sample on CLANG64.

```powershell
foreach ($state in 'true','false') {
    opt '-passes=default<O2>' "-enable-load-pre=$state" -mcpu=generic -relocation-model=pic -S "$dir/six/optimized.ll" -o "$dir/pre-$state.ll" "-print-before=gvn" "-print-after=gvn" "-filter-print-funcs=_ZN12_GLOBAL__N_18simulateEPA512_jS1_jj" 2> "$dir/solver-gvn-$state.txt"
}
```

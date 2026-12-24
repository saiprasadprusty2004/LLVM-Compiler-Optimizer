# Native CPU and tiling benchmarks

## Reproduce v1.3 on Windows

Build v1.3 in Release mode, then run these commands from the project root. Pick an available logical processor and a fresh directory. The default study uses logical processor 4.

```powershell
. ./scripts/Use-LLVM.ps1
$d = "out/native-repeat"
python benchmarks/suite/native.py $d --cpu 4
python benchmarks/suite/native_report.py $d
```

Open `comparison.html`. The first script builds native Clang, the native combined pipeline, the same pipeline with tiling disabled and an identical Clang copy. It checks that the two optimizer builds started with identical IR. Only matrix multiplication should change after tiling. Each input uses 20 rounds with five appearances per execution position, after two smaller checks and a full warm-up. The harness runs all executables under the same filename in separate directories. The full study uses inputs 7 and 13 on the four programs listed below.

The CLI's separate four-way report in each subdirectory is a short smoke test. The suite times the full workloads separately. Use the [checked-in results](../../docs/native-v13/summary.json) and raw samples to inspect how the paired differences vary. To regenerate just the report, run `python benchmarks/suite/native_report.py docs/native-v13`.

## Historical v1.2 comparison

The suite uses the v1.2 combined pipeline, direct Clang -O2 and a common prepared-IR reference. It adds three C++20 programs to the existing heat diffusion benchmark.

## Findings on an Intel Core i7-10750H with LLVM 23.1.8

These are median within-round changes in elapsed time from the final 20-round session. Negative values mean less time. The third column compares both compilers with the same native CPU features. The last column changes the target as well as the compiler.

| Workload | Portable v1.2 vs portable Clang | Native v1.2 vs native Clang | Native v1.2 vs portable Clang |
| --- | ---: | ---: | ---: |
| Diffusion | +3.3% | +2.8% | −59.3% |
| Matrix | −0.4% | −1.1% | −42.4% |
| Knapsack | −0.4% | −1.2% | −26.9% |
| Graph | +8.8% | −2.9% | −0.1% |

Native v1.2 beat portable Clang in every timed round on the first three workloads in both native sessions. Clang benefited similarly from the native target. At equal targets, the small leads overlap measurement noise. The duplicate Clang executable alone showed a middle 50% range of −4.6% to +13.2% on graph traversal in the final session.

- **Diffusion.** Portable Clang and v1.2 use the same 37-opcode stencil loop, with different index registers and branch addresses. Forcing interleaving to four produced 12 stack references in the wider loop and increased median paired runtime by 13.4% relative to ordinary Clang in the first session. Native IR uses eight 32-bit lanes and the backend emits AVX2 packed multiplication.
- **Matrix.** The 19-instruction inner loop matched exactly between portable builds. The native version uses vector fused multiply-add. In the initial experiment the LLVM-only and v1.2 binaries even matched byte for byte while their execution times differed, motivating the duplicate control.
- **Knapsack.** Both portable loops use 22 instructions, differing mostly in register allocation. Native code uses packed signed maximum instructions. The small native lead over equally targeted Clang varied within the spread of the paired timings.
- **Graph.** The final unroll stage doubled the stores in the initialization loop. Skipping it reproduced Clang's main-function disassembly. The adjusted version won 9 of 16 rounds against v1.2 on each input. This is weak evidence for a performance effect. The irregular traversal gained little from wider vectors.

## Reproduce

For this earlier experiment, copy the suite directory into a checkout of the v1.2 tag and build that version in Release mode with MSYS2 CLANG64, Python and LLVM 23. Run the commands from that checkout. Choose a new output directory for each full study.

```powershell
. ./scripts/Use-LLVM.ps1
$d = "out/suite-repeat"
python benchmarks/suite/run.py $d --build --cpu 4
python benchmarks/suite/run.py $d --native --cpu 4 --seed 1729 --dataset 13 --blocks 4
python benchmarks/suite/run.py $d --native --control --cpu 4 --seed 2213 --dataset 7 --blocks 4
python benchmarks/suite/graph_check.py $d
python benchmarks/suite/report.py $d
```

Open `comparison.html` in that directory. The harness uses CPython's Windows process handle to record cycle counts. Use an available logical processor for all commands, including the graph diagnostic. The disassembly checks target x86-64 and LLVM 23.1.8. Timings include process creation and output capture, excluding compilation. The native executables depend on the host CPU features.

| Program | Timed work per invocation | Input parameter |
| --- | --- | --- |
| Heat diffusion | 512 steps on a 510 × 510 interior | Horizontal coefficient tuning |
| Dense matrix multiplication | 24 products of 320 × 320 matrices, accumulated with a changing row offset | Data seed |
| Graph traversal | 32 breadth-first searches, each examining 131,072 × 7 directed edges | Graph and root seed |
| 0/1 knapsack | 6,144 items and 65,536 states per item | Weight and value seed |

Each program emits an aggregate checksum. The matrix inputs are bounded integers stored in floats. All sums stay exact even when the native compiler uses fused operations. Agreement on these tests cannot prove equivalence on arbitrary inputs.

## Experiments

- The interleaving runner links to the unmodified static library. It asserts that leaving the interleave count automatic produces byte-identical combined IR. Counts 2 and 4 are also applied to Clang as matched controls.
- The native run uses Clang's `-march=native` on both paths. v1.2 accepts the frontend's target-specific IR after mem2reg, avoiding an extra source-level optimization pipeline. The native mode is a benchmark experiment. It does not change CLI defaults.
- The final session copies the executables into separate directories under a common filename. A byte-identical copy of the direct Clang build estimates measurement noise. The additional graph experiment recompiles a private copy of the loop stage with only the final unroll pass omitted. LLVM's built-in O2 unrolling and the subsequent cleanup are preserved.
- Before timing, each executable matches the prepared baseline on two small cases and one full-size warm-up. Every timed run must match the full reference stdout exactly, return zero and produce no stderr. Each group shuffles the order and schedules every cyclic rotation in random order. Every build occupies each position equally often.
- Compare time changes within a round. A negative value indicates less time than the reference. The interquartile range describes variation, without claiming statistical significance. Differences between sessions can reflect CPU frequency, background activity and different inputs.

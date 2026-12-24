# Architecture and validation

## From source to IR

The [CLI](../tools/llvm-optimizer/main.cpp) owns the output directory and command selection. The [driver](../src/driver/Driver.cpp) passes arguments directly to the LLVM tools. C and C++ use the corresponding Clang driver with `-O2 -Xclang -disable-llvm-passes`. This requests optimized frontend settings while holding back the standard IR pass pipeline. The driver promotes eligible stack slots to SSA values before taking the common snapshot. The frontend can already have folded source expressions.

Textual IR goes straight to the parser and verifier. Use handwritten IR when testing the exact instructions a pass receives. Functions with `optnone` skip the custom pipeline. Rewrites are counted only after preparation.

## Passes

The [pipeline](../src/pipeline/Pipeline.cpp) uses LLVM's new pass manager. It invalidates analyses after changes and verifies the module after each custom pass. Each pass runs once per eligible function in the sequence below.

1. [Constant folding](../src/passes/ConstantFolding.cpp) uses APInt arithmetic at the original width for unflagged integer addition, subtraction and multiplication. It skips overflow flags and division.
2. [Simplification](../src/passes/Simplify.cpp) removes additive zero, subtraction of zero and multiplication by one. It skips floating-point operations.
3. [SCCP](../src/passes/SCCP.cpp) tracks reachable edges and a three-state lattice of unknown, constant and varying values. It revisits users when facts change and joins reachable inputs at phi nodes. A new loop backedge can invalidate an earlier constant. Only after convergence does it replace constants, fold known conditional branches and remove unreachable blocks. Unsupported values are treated as varying.
4. [LICM](../src/passes/LICM.cpp) visits inner loops first. An eligible instruction must be safe even for zero iterations and its operands must dominate the existing preheader terminator. The pass hoists only plain integer addition, subtraction and multiplication. It leaves loads, division and calls inside the loop.
5. [Dead code elimination](../src/passes/DeadCode.cpp) starts with unused, trivially dead integer instructions. Removing a use can make the producer dead. Calls and memory operations are excluded.
6. [Strength reduction](../src/passes/StrengthReduction.cpp) rewrites multiplication, unsigned division and unsigned remainder by powers of two greater than one into left shifts, logical right shifts and bit masks. It uses the operand's bit width and skips flagged multiplication, exact division, signed division and signed remainder.
7. [Matrix tiling](../src/passes/Tiling.cpp) replaces eligible three-loop products with 4 × 16 register tiles. Each successful replacement counts as one rewrite.
8. [Loop vectorization](../src/pipeline/Loops.cpp) feeds canonical loops to LLVM's vectorizer. Preparation simplifies control flow, eliminates repeated expressions, rotates loops, moves invariants and normalizes induction variables. LLVM decides whether grouping iterations is legal and profitable. It can emit runtime alias checks and a scalar remainder.
9. [Loop unrolling](../src/pipeline/Loops.cpp) uses LLVM's O2 unrolling policy with partial unrolling enabled, runtime unrolling disabled and a full unroll limit of 32. It simplifies the resulting instructions and branches. When requested alone this stage prepares loops first.

For stages 8 and 9 the rewrite totals count successful vectorization and unrolling remarks. The reports include the messages. The instruction deltas include preparation and cleanup. Stages 6 through 9 are skipped with `--pipeline five`.

Both the extended pipeline and the standard O2 pipeline get a target machine for native IR. Earlier reports used a target-independent O2 pass builder. A direct Clang O2 build remains a separate comparison because the frontend and pipeline configuration can differ. The larger IR after vectorization includes checks and tail handling. Its instruction count alone cannot predict runtime.

A rewrite counts an instruction replacement, hoist, branch fold or dead instruction deletion. Removing an unreachable block may remove several instructions in one rewrite. The verifier checks IR structure. Runtime checks address behavior on concrete inputs.

## Native loop optimizations in v1.4

[Native.cpp](../src/passes/Native.cpp) uses loop structure and target information, independent of source filenames and symbols. The three optimizations require `--march=native`, x86-64 with 64-bit indices, AVX2 on the host and at least 256-bit fixed-width vectors in LLVM's target model. They skip cold, size-optimized, optnone and ASan, MSan or TSan functions. `--no-native-passes` retains v1.3 targeting and tiling. The portable, five-pass, prepared and standard LLVM O2 paths keep their previous behavior.

### Interleaving a two-buffer update

The combined pipeline inserts a function pass at the start of vectorization inside LLVM O2. Custom runs it after loop preparation. The pass looks for a single-block loop of up to 24 instructions with two simple i32 loads from one row and one store to another. The result must be the signed maximum of one load and the other plus a loop invariant. The rows are distinct local arrays or a pair of pointers that swap on a backedge. ScalarEvolution must establish four-byte strides and at least 1,024 iterations. The target must offer at least 16 vector registers.

The pass preserves existing directives by skipping loops with metadata beyond mustprogress. It requests `llvm.loop.interleave.count = 8` only on matching loops. LLVM handles legality, vector width and the tail. This avoids duplicate stores at the leading boundary. Reports record `interleave_hints` separately from completed rewrites, under `llvm-o2` for Combined or `vectorize` for Custom.

### Sharing vector shuffles

After unrolling, the pass recognizes two shifts with exact lane indices 7 through 14 on eight i32 lanes. Given previous and current right vectors P and C, the center is P[7] followed by C[0..6]. The left neighbor starts with P[6], P[7] and ends with C[0..5]. A shared permutation of P[4..7] and C[0..3] feeds two independent lane-local shifts. This keeps the existing loads.

The pass verifies that the previous center's final element came from lane 6 of the same previous right vector. For loop-carried inputs it requires matching single-use header phis, a preheader and a unique latch. On entry the previous center's last element is packed into lane 6 of the initial P, preserving arbitrary boundary values. The center must have another use and the vector loads must be simple. Innermost loops with a known upper bound below eight iterations are skipped.

### Prefetching indirect rows

The pass recognizes a canonical i64 induction variable reading an i32 queue to index a table. It accepts initialized local globals in the default address space, with only direct indexing and simple loads or stores in the function. Escapes, atomic or volatile accesses to these arrays and lifetime markers reject the match. Mutable non-thread-local globals require `--single-thread`. Supply this promise only when execution is single-threaded and there are no asynchronous accesses to those arrays. It does not change how a program is scheduled.

The extra queue read uses alignment 1. Both the future queue index and the loaded row index are masked to their respective power-of-two extents. The speculative value is frozen before use and feeds only read-prefetch hints. A queue entry beyond the current logical tail cannot change the program's own index or control flow.

The queue must have at least 1,024 entries and the table must occupy at least 256 KiB. Rows range from eight bytes to one cache line. LLVM's cache-line estimate defaults to 64 bytes here when unspecified. A second hint covers the last byte if a row may straddle lines. Eligible innermost loops have 12–256 instructions and no known maximum below 128 trips. Look-ahead is eight entries below 48 instructions, four through 160 and two above that. These thresholds are heuristics. Unknown trip counts can still yield short runs.

The [native integration checks](../tests/integration/native_checks.py) exercise successful matches, near misses, unsupported features and output comparisons. The [benchmark suite](../benchmarks/suite/README.md) compares the released pipelines against direct Clang.

## Matrix tiling and native targeting

The tile pass recognizes rectangular, unsigned 32-bit counted loops in row, reduction, column order. It requires constant bounds up to 65,536, a 64-bit index layout and contiguous two-dimensional float arrays with distinct local globals. The row count must be divisible by four and the column count by sixteen. The reduction length can be odd. The left operand can use a cyclic column offset that stays fixed throughout the nest.

The matcher requires a single store updating the same cell as the accumulator load with LLVM fma or fmuladd. It rejects ambiguous aliasing, volatile and atomic operations, strict floating-point functions, conditional stores, unsupported calls and values that escape the nest. The output dimensions and array indexing must agree exactly. An unmatched kernel falls through to the remaining optimizer stages.

The rewrite visits four rows and sixteen columns together. Eight vector accumulators hold the output tile through the reduction. Each step loads two eight-lane vectors from the right matrix and reuses them across all four rows. The replacement preserves each cell's reduction order and the original multiply-add intrinsic. The pass uses unaligned accesses and generates only complete tiles. LLVM chooses how to lower the vectors for the target.

Native mode passes `-march=native` to Clang, uses the host CPU in the LLVM target machine and requests `-mcpu=native` from llc. It applies to all benchmark variants. Imported IR with a different architecture is rejected in this mode. Native IR retains explicit feature constraints. The JSON field `march` records the selected mode.

The integration suite checks a rectangular product with nonzero initial sums against a Python oracle, verifies the cyclic index case and checks that the matcher skips guarded, partial, volatile and overlapping updates.

## Combined pipeline in v1.2

v1.3 inserts stage 7 before O2. The following describes the v1.2 ordering available with `--no-tiling`.

The combined variant runs stages 1–6, LLVM's target-aware default O2 pipeline, then stages 8–9 in the current numbering. Loop preparation belongs to stage 8. LLVM can itself vectorize and unroll during O2. The final two stages only report additional transformations. They use fresh analysis managers because O2 can replace functions. The five-pass benchmark still combines stages 1–5 with O2.

In the [diffusion loop](../benchmarks/diffusion.cpp), adjacent output cells use overlapping input values. In v1.1, preparing loops before O2 interfered with LLVM's ability to eliminate redundant loads. Moving O2 earlier let the vector loop carry two values across iterations and use three vector loads instead of five. The [experiment](../benchmarks/order/README.md) isolates rotation and induction-variable normalization and includes a control with load partial redundancy elimination disabled. This behavior depends on the loop, target and LLVM version.

Use `--pipeline combined` with analyze or build to run the same sequence as the combined benchmark. The JSON field `passes` describes the selected standalone pipeline. In benchmark mode `passes` describes Custom and `combined_passes` describes Combined. The aggregate `llvm-o2` entry has a null rewrite count because only its instruction totals are instrumented.

## Measurements

The [benchmark runner](../src/benchmarks/Benchmark.cpp) clones one prepared module four times. The baseline performs no extra IR optimization. The standard comparison uses LLVM's default per-module O2 pipeline. Every variant uses the same `llc -O=2` object generation and the same link driver. This isolates the IR pipelines from frontend differences. It is not an end-to-end comparison of Clang compiler flags.

The runner captures stdout, stderr and exit status on each invocation. It compares them with the first baseline run and rejects any mismatch. A nonzero exit is acceptable if all variants agree. Programs that print timestamps, executable paths or random values can fail this check. Filesystem or network effects are outside the comparison.

After one warm-up for each executable, the runner rotates the starting variant each round. The runtime clock covers process startup, execution and output capture. Report rendering and reading back logs are outside that clock. IR optimization time is a single observation including pipeline setup and checks. The baseline has no IR pass time. The [report generator](../src/reports/Report.cpp) saves individual samples in JSON and renders counts, medians and ranges offline. The checked-in samples replace local workspace paths with a dot.

## Tests

The [v1.5 differential suite](../tests/differential/README.md) generates complete programs from isolated seeds. Each program passes through the same CLI and four pipelines as a benchmark. The Python runner checks all four captured results against independent calculations, including cases where all four binaries could agree on a wrong answer. Each run saves the generated sources, expected values, source hashes and observed pass activity. Fixed seeds support regression testing and GitHub Actions adds a rotating set. A failure stops the run and reports the seed for isolated replay.

The loop fixtures check vector operations, preservation of volatile stores, full unrolling and explicit unroll suppression. The integration suite checks the 510-cell row including its scalar tail at multiple iteration counts. The strength-reduction tests cover power-of-two arithmetic and exclusions.

[CTest runs the integration suite](../tests/integration/check.py) in a temporary path containing spaces. [FileCheck fixtures](../tests/ir) check both transformations and operations that must stay in place. Additional tests cover all 256 values of a small unsigned byte function, both sides of a runtime branch, loops of zero, one and five iterations, malformed IR, a missing entry point, output directory collisions, C and C++ linkage, and a deliberate mismatch between benchmark variants.

The implementation targets LLVM 23 APIs. Reconfigure the build if the LLVM installation moves because the driver records tool paths at configure time. Reports contain program IR, arguments and possibly absolute paths. Review those fields before sharing results.

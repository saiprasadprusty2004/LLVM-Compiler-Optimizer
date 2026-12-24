# Randomized differential testing

Each seed produces a standalone, deterministic C, C++ or LLVM IR program, its input data and a sequence of expected values calculated in Python. The runner invokes the real CLI in benchmark mode with one measured round plus its warm-up. It checks the prepared, custom, LLVM O2 and combined executables. This suite measures correctness only.

## Run a campaign

Use a Release build from the repository root. On Windows first run `. ./scripts/Use-LLVM.ps1` and use `build/llvm-optimizer.exe` in place of `build/llvm-optimizer`.

```sh
ctest --test-dir build -R differential --output-on-failure
python tests/differential/run.py build/llvm-optimizer --seed 1512 --count 60
python tests/differential/run.py build/llvm-optimizer --seed 1517 --count 1
```

The first command runs the fixed regression seeds and harness self-tests. The second generates 60 programs. The last replays one program. Each invocation creates a fresh `run-*` directory under `out/differential` or the supplied `--out` path. CTest writes under `build/differential`. Retain the generator revision and Python version alongside the seed when reproducing a failure. Each summary records the SHA-256 digest of the exact source.

CTest always runs seeds 1500–1511, two examples from each family. It requires observed changes from folding, SCCP, tiling and strength reduction. Ubuntu CI also runs six consecutive seeds starting at `3000 + 6 * GITHUB_RUN_NUMBER`. Re-running the same workflow uses the same seeds.

## Generated programs

The seed modulo six selects a family. A separate random generator initialized with that seed chooses the operations, constants, shapes and inputs. A single case reproduces without running any preceding cases.

| Remainder | Program | Python reference |
| --- | --- | --- |
| 0 | C branch and loop with randomized expression chains | Evaluate each step modulo 2³² across 128 combinations of values and trip counts |
| 1 | LLVM IR with branch joins, loop-carried phis, a dead instruction and a constant branch | Evaluate at 8, 16 or 32 bits, including wraparound and zero iterations |
| 2 | C++ matrix products with varied rectangular dimensions | Compute each output cell directly using integer dot products |
| 3 | C++ two-row maximum updates with varying weights | Update one row backwards and compare every final entry |
| 4 | LLVM IR with two neighboring vector shifts and independent boundary vectors | Apply the operation to adjacent words in a flat stream across all vector boundaries |
| 5 | LLVM IR with a permuted queue of indirect row indices | Evaluate each lookup algebraically through the last queue entry |

The first three families use portable settings. The last three target the host. Only the indirect case passes `--single-thread` and its arrays are private to a single-threaded program. The queue length is printed before traversal to keep a dedicated loop preheader. Array indices stay in range. Scalar shifts are narrower than the type, divisors are nonzero and wrapping arithmetic uses unsigned C operations or unflagged IR. Matrix values and all partial sums are integers below 2²⁴, so the float operations are exact. Row updates stay within signed int range.

## Reading results

The CLI compares stdout, stderr and exit status byte for byte between variants on warm-up and the measured run. The harness also checks the final capture for **each** variant against the Python result, normalizing CRLF to LF, requiring empty stderr and zero exit status. This catches a shared wrong result even if all variants agree. Self-tests cover this condition, truncated and extended output, stderr, deterministic replay and timeout diagnostics.

The runner stops at the first failing program and returns a nonzero status. The case folder contains the generated source, `expected.txt`, `driver.log` and the available IR, reports and captured output under `build/`. Compare the reported line with the corresponding expected line. A CLI timeout is 90 seconds per program. GitHub Actions keeps text diagnostics for seven days on failure.

`summary.json` records program status and the number of programs where a pass reported a change in either optimized pipeline. Each program counts at most once per pass. An interleave hint records a request to LLVM. Pass counters do not measure source coverage or prove a particular machine instruction was emitted. To require an observed change on a suitable host, add one or more `--require-pass` options. For example, the Windows extended run used `--require-pass share-shuffles --require-pass prefetch --require-pass interleave-hint --require-pass tile`.

These bounded generators exercise selected program shapes. They do not establish equivalence for arbitrary IR, concurrency, floating-point rounding or undefined behavior.

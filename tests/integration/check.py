"""Exercise the installed CLI as a reviewer would, using a fresh workspace."""
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
from native_checks import check_native

ROOT = Path(__file__).resolve().parents[2]
CLI, FILECHECK = sys.argv[1:]
EXE = "optimized.exe" if os.name == "nt" else "optimized"


def run(*args, ok=True):
    p = subprocess.run(args, text=True, capture_output=True, timeout=60)
    if (p.returncode == 0) != ok:
        raise AssertionError(f"{args}: exit {p.returncode}\n{p.stdout}\n{p.stderr}")
    return p


def report(folder):
    return json.loads((folder / "report.json").read_text(encoding="utf-8"))


def check(tmp):
    assert "llvm-optimizer 1.5 / LLVM 23" in run(CLI, "--version").stdout
    scalar = ["fold", "simplify", "sccp", "licm", "dce", "strength-reduction", "tile"]
    loops = ["vectorize", "unroll"]
    order = scalar + ["llvm-o2"] + loops
    # Test every pass on its own, including at least one negative case.
    for source in sorted((ROOT / "tests/ir").glob("*.ll")):
        folder = tmp / source.stem
        run(CLI, "analyze", source, "--pass", source.stem, "-o", folder)
        run(FILECHECK, source, "--input-file=" + str(folder / "optimized.ll"))
        changes = report(folder)["passes"]
        assert len(changes) == 1 and changes[0]["rewrites"] > 0

    example = ROOT / "examples/transform.ll"
    run(CLI, "analyze", example, "-o", tmp / "all")
    combined = report(tmp / "all")
    assert [p["name"] for p in combined["passes"]] == scalar + loops
    assert all(p["rewrites"] > 0 for p in combined["passes"][:5])
    run(CLI, "analyze", example, "--pipeline", "five", "-o", tmp / "five")
    assert len(report(tmp / "five")["passes"]) == 5
    assert report(tmp / "five")["after"] == 11
    assert combined["before"] > combined["after"]
    run(CLI, "analyze", example, "-o", tmp / "all", ok=False)
    assert combined == report(tmp / "all")
    run(CLI, "analyze", example, "--pipeline", "combined", "-o", tmp / "full")
    assert [p["name"] for p in report(tmp / "full")["passes"]] == order
    run(CLI, "analyze", example, "--pass", "combined", "-o", tmp / "invalid", ok=False)
    run(CLI, "benchmark", ROOT / "examples/sum.c", "--pipeline", "five",
        "--runs", "1", "-o", tmp / "legacy")
    legacy = report(tmp / "legacy")
    assert [p["name"] for p in legacy["combined_passes"]] == scalar[:5] + ["llvm-o2"]

    # Compare the pipeline against an independently computed result for every
    # possible i8 input. The two paths merge at a phi and wrap at 8 bits.
    exhaustive = tmp / "all-bytes.ll"
    exhaustive.write_text("""
define i8 @byte(i8 %x) {
  %input = add i8 %x, 0
  %k = add i8 250, 10
  %low = icmp ult i8 %input, 128
  br i1 %low, label %a, label %b
a:
  %u = mul i8 %input, %k
  br label %merge
b:
  %v = sub i8 %input, %k
  br label %merge
merge:
  %value = phi i8 [%u, %a], [%v, %b]
  ret i8 %value
}
define i32 @main() {
""" + "\n".join(
        f"  %r{x} = call i8 @byte(i8 {x})\n"
        f"  %e{x} = icmp ne i8 %r{x}, {(x * 4 if x < 128 else x - 4) % 256}\n"
        f"  %bad{x} = or i1 %e{x}, {'false' if x == 0 else '%bad' + str(x-1)}"
        for x in range(256)) + "\n  %result = zext i1 %bad255 to i32\n  ret i32 %result\n}\n")
    run(CLI, "build", exhaustive, "-o", tmp / "bytes")
    run(tmp / "bytes" / EXE)

    bad = tmp / "broken.ll"
    bad.write_text("not valid IR")
    run(CLI, "analyze", bad, "-o", tmp / "broken", ok=False)
    assert bad.read_text() == "not valid IR"
    run(CLI, "build", example, "-o", tmp / "nolink", ok=False)
    assert report(tmp / "nolink")["error"]
    assert (tmp / "nolink/optimized.ll").exists()

    for name, expected in [("sum.c", "135"), ("scale.cpp", "16 40 56 88 104 136")]:
        folder = tmp / name
        run(CLI, "build", ROOT / "examples" / name, "-o", folder)
        assert run(folder / EXE).stdout.strip() == expected
        run(CLI, "benchmark", ROOT / "examples" / name, "-o", tmp / ("check-"+name), "--runs", "1")

    # Assemble runnable IR from the branch and loop fixtures. Compare results
    # for zero, one and many iterations, and for both runtime outcomes.
    source = tmp / "branches.ll"
    source.write_text((ROOT / "tests/ir/licm.ll").read_text()
                      + "\n" + (ROOT / "tests/ir/sccp.ll").read_text() + """
define i32 @main(i32 %argc, ptr %argv) {
  %n = sub i32 %argc, 1
  %flag = icmp eq i32 %n, 1
  %v = call i32 @unknown(i1 %flag)
  %acc = call i32 @loop(i32 4, i32 %n)
  %result = add i32 %v, %acc
  ret i32 %result
}
""")
    folder = tmp / "branches"
    run(CLI, "build", source, "-o", folder)
    for n in [0, 1, 5]:
        expected = sum(16 + i * 4 + 4 // n for i in range(n)) + (12 if n == 1 else 0)
        assert subprocess.run([folder / EXE] + ["x"] * n, timeout=10).returncode == expected

    folder = tmp / "bench"
    run(CLI, "benchmark", ROOT / "benchmarks/mix.c", "-o", folder, "--runs", "2", "--", "10000")
    results = report(folder)
    page = (folder / "report.html").read_text(encoding="utf-8")
    assert [v["id"] for v in results["variants"]] == ["baseline", "optimized", "o2", "combined"]
    for v in results["variants"]:
        assert len(v["samples_ms"]) == 2 and v["status"] == "matched"
        assert median(v["samples_ms"]) == v["median_ms"]
        assert f"{v['median_ms']:.3f}" in page

    # A program that reports its own executable name produces distinct output.
    mismatch = tmp / "mismatch.c"
    mismatch.write_text('#include <stdio.h>\nint main(int n,char** v){puts(v[0]);return 0;}')
    run(CLI, "benchmark", mismatch, "-o", tmp / "mismatch", "--runs", "1", ok=False)
    failed = report(tmp / "mismatch")
    assert "differs" in failed["error"]
    assert all("median_ms" not in v for v in failed["variants"])

    # A 510-cell row exercises a scalar remainder when the vector width is four.
    diff = tmp / "diffusion"
    run(CLI, "benchmark", ROOT / "benchmarks/diffusion.cpp", "--runs", "1",
        "-o", diff, "--", "3", "7")
    stages = {p["name"]: p for p in report(diff)["passes"]}
    assert stages["strength-reduction"]["rewrites"] > 0
    assert any("vectorized loop" in msg for msg in stages["vectorize"]["remarks"])
    result = report(diff)
    pipeline = result["combined_passes"]
    assert [p["name"] for p in pipeline] == order
    assert pipeline[6]["rewrites"] == 0
    assert pipeline[7]["rewrites"] is None
    assert pipeline[0]["before"] == result["before"]
    assert all(a["after"] == b["before"] for a, b in zip(pipeline, pipeline[1:]))
    assert pipeline[-1]["after"] == result["variants"][-1]["instructions"]
    assert "Combined stages" in (diff / "report.html").read_text(encoding="utf-8")
    built = tmp / "combined"
    run(CLI, "build", ROOT / "benchmarks/diffusion.cpp", "--pipeline", "combined", "-o", built)
    assert report(built)["passes"] == pipeline
    assert (built / "optimized.ll").read_bytes() == (diff / "combined.ll").read_bytes()
    assert run(built / EXE, "3", "7").stdout == (diff / "baseline.stdout").read_text()
    for steps, tuning in [(1, 1), (2, 15), (11, 8)]:
        outputs = [run(diff / (name + (".exe" if os.name == "nt" else "")),
                       str(steps), str(tuning)).stdout
                   for name in ("baseline", "optimized", "o2", "combined")]
        assert len(set(outputs)) == 1


def check_tiling(tmp):
    # Compare every cell of a rectangular product against an independent oracle.
    expected = [i + 2*j + sum((i+k)*(k*j+1) for k in range(17))
                for i in range(8) for j in range(32)]
    kernel = "static const int expected[] = {" + ",".join(map(str, expected)) + "};\n" + """
static float a[8][17], b[17][32], c[8][32];
int main(void) {
  for (unsigned i = 0; i < 8; ++i) {
    for (unsigned k = 0; k < 17; ++k) a[i][k] = i + k;
    for (unsigned j = 0; j < 32; ++j) c[i][j] = i + 2*j;
  }
  for (unsigned k = 0; k < 17; ++k)
    for (unsigned j = 0; j < 32; ++j) b[k][j] = k * j + 1;
  for (unsigned i = 0; i < 8; ++i)
    for (unsigned k = 0; k < 17; ++k)
      for (unsigned j = 0; j < 32; ++j)
        c[i][j] = __builtin_fmaf(a[i][k], b[k][j], c[i][j]);
  for (unsigned i = 0; i < 8; ++i)
    for (unsigned j = 0; j < 32; ++j)
      if (c[i][j] != expected[i*32+j]) return 1;
  return 0;
}
"""
    src = tmp / "rect.cpp"
    src.write_text(kernel)
    for name, flags in [("portable", []), ("host", ["--march=native"])]:
        folder = tmp / name
        run(CLI, "benchmark", src, *flags, "--runs", "1", "-o", folder)
        info = report(folder)
        assert info["march"] == ("native" if flags else "default")
        assert info["combined_passes"][6]["rewrites"] == 1
        assert all(v["exit_code"] == 0 for v in info["variants"])
        if flags:
            assert '"target-cpu"' in (folder / "prepared.ll").read_text()
    run(CLI, "analyze", src, "--pass", "tile", "-o", tmp / "tile-only")
    transformed = (tmp / "tile-only/optimized.ll").read_text()
    assert "tile.reduce" in transformed and "phi <8 x float>" in transformed
    run(CLI, "build", src, "--pipeline", "combined", "--no-tiling", "-march=native",
        "-o", tmp / "untiled")
    assert "tile" not in [p["name"] for p in report(tmp / "untiled")["passes"]]
    run(tmp / "untiled" / EXE)
    run(CLI, "analyze", src, "--pass", "tile", "--no-tiling", ok=False)
    for label, change in [
        ("alias", kernel.replace("__builtin_fmaf(a[i][k]", "__builtin_fmaf(c[i][k]")),
        ("tail", kernel.replace("j < 32", "j < 31")),
        ("volatile", kernel.replace("static float a", "static volatile float a")),
        ("guard", kernel.replace("c[i][j] = __builtin", "if (k != j) c[i][j] = __builtin")),
    ]:
        src.write_text(change)
        run(CLI, "analyze", src, "--pass", "tile", "-o", tmp / label)
        assert report(tmp / label)["passes"][0]["rewrites"] == 0
    matrix = ROOT / "benchmarks/suite/matrix.cpp"
    run(CLI, "benchmark", matrix, "--march=native", "--runs", "1", "-o", tmp / "matrix",
        "--", "3", "7")
    assert report(tmp / "matrix")["combined_passes"][6]["rewrites"] == 1
    run(CLI, "analyze", tmp / "matrix/prepared.ll", "--march=native", "--pass", "tile",
        "-o", tmp / "native-ir")
    assert report(tmp / "native-ir")["passes"][0]["rewrites"] == 1


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="LLVM optimizer tests ") as d:
        check(Path(d))
        check_tiling(Path(d))
        check_native(Path(d), CLI, run)
    print("Pass fixtures, CLI, negative cases, executables and four-way comparison passed.")

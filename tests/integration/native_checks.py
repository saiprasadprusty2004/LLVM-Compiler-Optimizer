"""Regression tests for the native-only pipeline and its rejection paths."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAP = """
@a = internal global [4096 x i32] zeroinitializer
@b = internal global [4096 x i32] zeroinitializer
declare i32 @llvm.smax.i32(i32, i32)
define void @update(i32 %bonus) {
entry:
  br label %body
body:
  %i = phi i64 [1, %entry], [%next, %body]
  %j = sub i64 %i, 1
  %p = getelementptr i32, ptr @a, i64 %i
  %q = getelementptr i32, ptr @a, i64 %j
  %r = getelementptr i32, ptr @b, i64 %i
  %x = load i32, ptr %p
  %y = load i32, ptr %q
  %v = add i32 %y, %bonus
  %z = call i32 @llvm.smax.i32(i32 %x, i32 %v)
  store i32 %z, ptr %r
  %next = add nuw i64 %i, 1
  %more = icmp ult i64 %next, 4096
  br i1 %more, label %body, label %exit
exit:
  ret void
}
"""
QUEUE = """
@q = internal global [65536 x i32] zeroinitializer
@t = internal global [65536 x [7 x i32]] zeroinitializer
define i32 @lookup() {
entry:
  br label %body
body:
  %i = phi i64 [0, %entry], [%next, %body]
  %total = phi i32 [0, %entry], [%sum, %body]
  %ptr = getelementptr i32, ptr @q, i64 %i
  %u = load i32, ptr %ptr
  %idx = zext i32 %u to i64
  %row = getelementptr [7 x i32], ptr @t, i64 %idx
  %x = load i32, ptr %row
  %v = add i32 %x, 2
  %sum = add i32 %total, %v
  %next = add nuw i64 %i, 1
  %more = icmp ult i64 %next, 65536
  br i1 %more, label %body, label %exit
exit:
  ret i32 %sum
}
"""
MASK = "<" + ", ".join(f"i32 {i}" for i in range(7, 15)) + ">"
SHIFT = """
define void @stencil(ptr %a, ptr %b, <8 x i32> %s1, <8 x i32> %s2) {
entry:
  br label %body
body:
  %i = phi i64 [0, %entry], [%next, %body]
  %prev = phi <8 x i32> [%s1, %entry], [%cur, %body]
  %prior = phi <8 x i32> [%s2, %entry], [%mid, %body]
  %p = getelementptr <8 x i32>, ptr %a, i64 %i
  %q = getelementptr <8 x i32>, ptr %b, i64 %i
  %cur = load <8 x i32>, ptr %p
  %mid = shufflevector <8 x i32> %prev, <8 x i32> %cur, <8 x i32> MASK
  %left = shufflevector <8 x i32> %prior, <8 x i32> %mid, <8 x i32> MASK
  %sum = add <8 x i32> %mid, %left
  store <8 x i32> %sum, ptr %q
  %next = add nuw i64 %i, 1
  %more = icmp ult i64 %next, 32
  br i1 %more, label %body, label %exit
exit:
  ret void
}
""".replace("MASK", MASK)


def check_native(tmp, cli, run):
    def info(d):
        return json.loads((d / "report.json").read_text(encoding="utf-8"))

    # Check real program behavior, including a non-vector tail and odd and even swaps.
    supported = False
    for program in ("diffusion", "graph", "knapsack"):
        src = ROOT / "benchmarks" / ("" if program == "diffusion" else "suite") / (program + ".cpp")
        folder = tmp / ("native-" + program)
        flags = ["--single-thread"] if program == "graph" else []
        run(cli, "benchmark", src, "--runs", "1", "-o", folder, "--march=native",
            *flags, "--", "3", "7")
        bench = info(folder)
        assert bench["native_passes"] and bench["single_thread"] == bool(flags)
        assert all(v["status"] == "matched" and v["exit_code"] == 0 for v in bench["variants"])
        assert [s["name"] for s in bench["combined_passes"]][-2:] == ["share-shuffles", "prefetch"]
        for count, seed in [(2, 1), (11, 15)]:
            suffix = ".exe" if os.name == "nt" else ""
            outputs = [run(folder / (name + suffix), str(count), str(seed)).stdout
                       for name in ("baseline", "combined", "o2")]
            assert len(set(outputs)) == 1
        if program == "diffusion":
            supported = ("+avx2" in (folder / "prepared.ll").read_text()
                         and bench["target"].startswith("x86_64"))
            off = tmp / "native-off"
            run(cli, "analyze", src, "--march=native", "--no-native-passes",
                "--pipeline", "combined", "-o", off)
            assert not info(off)["native_passes"]
            assert not any(p["interleave_hints"] for p in info(off)["passes"])
            assert info(off)["passes"][-1]["name"] == "unroll"

    def test(stage, text, expect=False, single=False):
        d = tmp / f"native-case-{test.number}"
        test.number += 1
        src = d.with_suffix(".ll")
        src.write_text(text)
        flags = ["--single-thread"] if single else []
        run(cli, "analyze", src, "--march=native", "--pass", stage, "-o", d, *flags)
        p, = info(d)["passes"]
        active = expect and supported
        assert p["rewrites"] + p["interleave_hints"] == int(active), (d, p)
        ir = (d / "optimized.ll").read_text()
        if not active:
            assert ir == (d / "prepared.ll").read_text()
        elif stage == "interleave":
            assert '!"llvm.loop.interleave.count", i32 8' in ir
        elif stage == "share-shuffles":
            assert "shared.lanes" in ir and "insertelement" in ir
        else:
            assert ir.count("call void @llvm.prefetch") == 2 and "freeze i32" in ir
        return ir

    test.number = 0
    test("share-shuffles", SHIFT, True)
    test("share-shuffles", SHIFT.replace("[%mid, %body]", "[%cur, %body]"))
    test("share-shuffles", SHIFT.replace("i32 14>", "i32 13>"))
    test("share-shuffles", SHIFT.replace("%next, 32", "%next, 2"))
    test("share-shuffles", SHIFT.replace("load <8", "load volatile <8"))
    test("share-shuffles", SHIFT.replace("%s2) {", "%s2) optsize {"))
    test("share-shuffles", SHIFT.replace("%s2) {", '%s2) "target-features"="-avx2" {'))
    test("interleave", MAP, True)
    test("interleave", MAP.replace("ptr @b", "ptr @a"))
    test("interleave", MAP.replace("%next, 4096", "%next, 32"))
    test("interleave", MAP.replace("load i32", "load volatile i32"))
    test("interleave", MAP.replace("label %exit", "label %exit, !llvm.loop !0")
         + '\n!0 = distinct !{!0, !1}\n!1 = !{!"llvm.loop.vectorize.enable", i1 false}\n')
    test("prefetch", QUEUE)
    test("prefetch", QUEUE, True, True)
    test("prefetch", QUEUE.replace("internal global", "internal constant"), True)
    for bad in [QUEUE.replace("load i32", "load volatile i32"),
                QUEUE.replace("%next, 65536", "%next, 10"),
                QUEUE.replace("[65536 x [7", "[1024 x [7"),
                QUEUE.replace("@q = internal", "@q ="),
                QUEUE.replace("load i32, ptr %ptr", "load atomic i32, ptr %ptr monotonic, align 4"),
                QUEUE.replace("entry:", "entry:\n  %escaped = ptrtoint ptr @q to i64")]:
        test("prefetch", bad, single=True)
    run(cli, "analyze", tmp / "native-case-0.ll", "--pass", "share-shuffles", ok=False)
    run(cli, "analyze", tmp / "native-case-0.ll", "--march=native", "--pass", "prefetch",
        "--no-native-passes", ok=False)

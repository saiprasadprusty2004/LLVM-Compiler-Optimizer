"""Render the three suite sessions and compare candidates within each round."""
from collections import Counter
from html import escape
import json
from pathlib import Path
import re
from statistics import median, quantiles
import subprocess
import sys

NAMES = {"diffusion": "Heat diffusion", "matrix": "Matrix multiplication",
         "knapsack": "0/1 knapsack", "graph": "Graph traversal"}
WORK = {"diffusion": "133.2M interior cell updates", "matrix": "786.4M multiply-adds",
        "knapsack": "402.7M table entries", "graph": "29.4M directed edges scanned"}
KEY = {"clang": "Clang -O2", "combined": "v1.2 combined", "o2": "LLVM -O2 only",
       "native": "v1.2 native IR", "clang-native": "Clang -O2 native",
       "duplicate": "Clang duplicate", "ic2": "v1.2 interleave 2", "ic4": "v1.2 interleave 4",
       "clang2": "Clang interleave 2", "clang4": "Clang interleave 4"}


def compare(rows, key, ref):
    ratios = [r[key]["ms"] / r[ref]["ms"] for r in rows]
    q1, mid, q3 = quantiles(ratios, method="inclusive")
    return dict(ms=median(r[key]["ms"] for r in rows),
                reference_ms=median(r[ref]["ms"] for r in rows),
                paired_pct=(mid - 1) * 100, q1=(q1 - 1) * 100, q3=(q3 - 1) * 100,
                cycles_pct=100 * (median(r[key]["cycles"] / r[ref]["cycles"] for r in rows) - 1),
                wins=sum(x < 1 for x in ratios), n=len(rows))


def inspect(root, name, key):
    path = root / name / (key + ".exe")
    asm = subprocess.check_output(["llvm-objdump", "-d", "--no-show-raw-insn",
                                   "--x86-asm-syntax=intel", "--disassemble-symbols=main", path],
                                  text=True).split("<main>:")[-1]
    (path.with_suffix(".asm")).write_text(asm, encoding="utf-8")
    ops = Counter(re.findall(r":\s+(\w+)", asm))
    result = dict(instructions=sum(ops.values()), opcodes=dict(ops))
    if name == "diffusion":
        lines = asm.splitlines()
        for i, line in enumerate(lines):
            if re.search(r"\bv?psrld\s.*0x8$", line):
                j = next(j for j in range(i, len(lines)) if re.search(r"\bj(ne|e|b)\b", lines[j]))
                target = lines[j].split()[2][2:] + ":"
                h = next(h for h in range(j) if lines[h].startswith(target))
                body = lines[h:j + 1]
                result.update(stencil=[x.split()[1] for x in body],
                              stack_refs=sum("rsp" in x or "rbp" in x for x in body))
                break
    return result


def check(sessions):
    for session in sessions:
        for name, case in session["cases"].items():
            rows, keys = case["rounds"], case["hashes"]
            assert len(rows) == session["blocks"] * len(keys)
            for key in keys:
                assert all(sum(list(r).index(key) == i for r in rows) == session["blocks"]
                           for i in range(len(keys)))
                assert all(r[key]["ms"] > 0 and r[key]["cycles"] > 0 for r in rows)
                if key in sessions[0]["cases"][name]["hashes"]:
                    assert keys[key] == sessions[0]["cases"][name]["hashes"][key]
            if "duplicate" in keys:
                assert keys["duplicate"] == keys["clang"]
    for name in NAMES:
        assert sessions[0]["cases"][name]["checks"] == sessions[2]["cases"][name]["checks"]
        for key in ("native", "clang-native"):
            assert sessions[1]["cases"][name]["hashes"][key] == sessions[2]["cases"][name]["hashes"][key]


STYLE = """
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,sans-serif;color:#17383e;background:#f4f7f6}
main,header div{max-width:1130px;margin:auto;padding:25px 4%}header{background:#102f34;color:white;border-top:5px solid #52d5af}
small{color:#8be5cb;letter-spacing:1px;font:bold 12px monospace}h1{font-size:clamp(25px,4vw,39px);letter-spacing:-1px;margin:10px 0}
h2{font-size:22px;margin:24px 0 8px;letter-spacing:-.5px}h3{font-size:16px;margin:14px 0 6px}
p{margin:8px 0 16px;max-width:96ch}header p{color:#d1e7e6;margin-bottom:0}a{color:#116556}
.box,details,article{background:white;border:1px solid #d4e2e0;border-radius:11px;overflow:auto}
details{margin:10px 0;padding:13px 18px}summary{font-weight:630;cursor:pointer}
table{border-collapse:collapse;text-align:right;width:100%;white-space:nowrap;font-variant-numeric:tabular-nums;font-size:14px}
th,td{padding:10px;border-bottom:1px solid #e0e9e8}th{background:#e7efef;font-size:12px}th:first-child,td:first-child{text-align:left}
tr:last-child td{border:0}tr:hover{background:#f4f9f8}.good{color:#00785c}.slow{color:#ab5621}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}article{padding:12px 18px}
article h3{margin:0}article p{font-size:13px;color:#527175;margin:2px 0 12px}.bar{display:grid;grid-template-columns:122px 1fr 70px;align-items:center;gap:7px;font-size:13px;margin:8px 0}
i{display:block;background:#6572aa;height:10px;border-radius:2px}b{text-align:right;font-variant-numeric:tabular-nums}footer{margin-top:25px}
@media(max-width:760px){.grid{grid-template-columns:1fr}main{padding:15px}}
"""


def fmt(v):
    return f'<strong class="{"good" if v < 0 else "slow"}">{v:+.1f}%</strong>'


def table(rows):
    text = ['<div class="box"><table><tr><th>Candidate</th><th>Reference</th>'
            '<th>Time Δ</th><th>Middle 50% of Δ</th><th>Cycle Δ</th><th>Wins</th></tr>']
    for label, ref, d in rows:
        text.append(f'<tr><td>{label}</td><td>{ref}</td><td>{fmt(d["paired_pct"])}</td>'
                    f'<td>{d["q1"]:+.1f} to {d["q3"]:+.1f}%</td><td>{d["cycles_pct"]:+.1f}%</td>'
                    f'<td>{d["wins"]} / {d["n"]}</td></tr>')
    return "".join(text) + "</table></div>"


def render(root, sessions, asm, diagnostics):
    pilot, native, control = sessions
    total = sum(len(c["rounds"]) * len(c["hashes"]) for s in sessions + diagnostics
                for c in s["cases"].values())
    parts = [f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>LLVM Optimizer · Four workloads</title><style>{STYLE}</style>
    <header><div><small>LLVM OPTIMIZER 1.2 &nbsp; / &nbsp; PERFORMANCE STUDY</small>
    <h1>Can v1.2 beat Clang -O2?</h1><p>Four C++ workloads · {total:,} checked executions ·
    {escape(control['version'])} · Windows x86-64</p></div></header><main>
    <h2>What the CPU target changes</h2>
    <p>Native compilation gives both builds access to the host's instruction set.
    Compare v1.2 and Clang at the same target to evaluate the optimizer itself.
    The portable builds use the default x86-64 target.</p>
    <p>These bars show median elapsed time in milliseconds for the final session.
    Compare the first two bars for the portable target and the last two for the host CPU.
    All builds used identical executable names in separate directories.</p><div class="grid">"""]
    for name, label in NAMES.items():
        rows = control["cases"][name]["rounds"]
        times = {k: median(r[k]["ms"] for r in rows) for k in ["clang", "combined", "clang-native", "native"]}
        parts.append(f"<article><h3>{label}</h3><p>{WORK[name]}</p>")
        for k, t in times.items():
            color = "#087f71" if k in ("combined", "native") else "#606ca5"
            parts.append(f'<div class="bar"><span>{KEY[k]}</span><i style="width:{100*t/max(times.values()):.1f}%;'
                         f'background:{color}"></i><b>{t:.2f}</b></div>')
        parts.append("</article>")
    parts.append("""</div><h2>Paired comparison</h2><p>Each percentage is the median of
    the within-round changes in elapsed time. Negative means faster. The chart above uses
    individual medians, which can rank close results differently. The duplicate is a
    byte-for-byte copy of Clang and shows timing noise. These spreads are quartiles.</p>""")
    summary = {}
    for title, key, ref in [("Portable v1.2 vs portable Clang", "combined", "clang"),
                            ("Native v1.2 vs native Clang", "native", "clang-native"),
                            ("Native v1.2 vs portable Clang · different targets", "native", "clang"),
                            ("Clang duplicate vs Clang", "duplicate", "clang")]:
        results = {n: compare(control["cases"][n]["rounds"], key, ref) for n in NAMES}
        summary[title] = results
        parts.append(f"<h3>{title}</h3>" + table([(NAMES[n], KEY[ref], v) for n, v in results.items()]))
    graph_rows = []
    for s in diagnostics:
        c = s["cases"]["graph"]
        assert c["hashes"]["clang"] == c["hashes"]["duplicate"]
        assert c["hashes"]["combined"] == control["cases"]["graph"]["hashes"]["combined"]
        assert len(c["rounds"]) == 16
        for key in c["hashes"]:
            assert all(sum(list(r).index(key) == i for r in c["rounds"]) == 4 for i in range(4))
        for ref in ("combined", "clang"):
            graph_rows.append((f"Skip final unroll · input {s['dataset']}", KEY[ref],
                               compare(c["rounds"], "skip", ref)))
    summary["Graph diagnostic"] = {k + " vs " + ref: v for k, ref, v in graph_rows}
    matched = (root / "graph/clang.asm").read_bytes() == (root / "graph/skip.asm").read_bytes()
    parts.append(f"""<h2>Does the extra unroll help graph traversal?</h2>
    <p>A separate build skips just v1.2's final unroll pass. LLVM -O2 still unrolls loops.
    The resulting <a href="graph/skip.asm">main function</a> has
    {"identical" if matched else "different"} disassembly compared with
    <a href="graph/clang.asm">direct Clang</a>. Each input has 16 fresh rounds.
    <a href="graph-3407.json">Input 7</a> · <a href="graph-3413.json">Input 13</a></p>""")
    parts.append(table(graph_rows))
    parts.append("""<h2>Generated code and individual sessions</h2>
    <p>Direct Clang uses C++20 and -O2. The native test uses -march=native for both frontends.
    v1.2 reads the native LLVM IR through its existing combined pipeline. The interleaving
    experiments change LLVM's vector interleave count in a separate runner and in Clang.
    Each session uses its own portable Clang reference.</p>""")
    for name, label in NAMES.items():
        a = asm[name]
        parts.append(f"<details><summary>{label} · timings and disassembly</summary>")
        if name == "diffusion":
            body = a["combined"]["stencil"]
            same = "the same" if body == a["clang"]["stencil"] else "a different"
            parts.append(f"<p>v1.2 has {len(body)} instructions in the main stencil loop and {same} "
                         f"opcode sequence as Clang. With interleaving set to four, the loop has "
                         f"{len(a['ic4']['stencil'])} instructions and {a['ic4']['stack_refs']} stack references. "
                         "It also processes more cells per iteration.</p>")
        parts.append("<p>" + " · ".join(f'<a href="{name}/{k}.asm">{KEY[k]} assembly</a>'
                                         for k in a) + "</p>")
        for s in sessions:
            case = s["cases"][name]
            args = " ".join(map(str, case["args"]))
            parts.append(f"<h3>Seed {s['seed']} · arguments {args}</h3><p>Clang -O2 median "
                         f"{median(r['clang']['ms'] for r in case['rounds']):.2f} ms · "
                         f"{escape(case['checks'][args])}</p>")
            pairs = [(k, "clang") for k in case["hashes"] if k != "clang"]
            pairs.extend((k, ref) for k, ref in [("native", "clang-native"), ("ic2", "clang2"),
                                                  ("ic4", "clang4")] if k in case["hashes"])
            parts.append(table([(KEY[k], KEY[ref], compare(case["rounds"], k, ref)) for k, ref in pairs]))
        parts.append("</details>")
    parts.append(f"""<h2>How to read the results</h2><p>Session 1507 tested interleaving with input 7.
    Session 1729 tested native compilation with input 13. Session 2213 used input 7 and the duplicate
    control. Every executable matched the prepared-IR output for two small tests, a full warm-up
    and every timed run, with empty stderr and exit code zero. Timing covers process launch and
    output capture. Windows process cycles are a secondary measure. Jobs ran sequentially on logical
    processor {control['logical_cpu']} with balanced positions. Background activity and CPU frequency
    can still affect the results. These are single-machine measurements.</p>
    <footer><a href="summary.json">Final comparisons</a> · <a href="assembly.json">Opcode counts</a> ·
    <a href="session-1507.json">Interleaving samples</a> · <a href="session-1729.json">Native samples</a>
    · <a href="session-2213.json">Control samples</a></footer></main></html>""")
    (root / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (root / "comparison.html").write_text("".join(parts), encoding="utf-8")


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    sessions = [json.loads((folder / f"session-{s}.json").read_text()) for s in (1507, 1729, 2213)]
    check(sessions)
    assembly = {n: {k: inspect(folder, n, k) for k in ("clang", "combined", "ic2", "ic4",
                                                      "native", "clang-native")} for n in NAMES}
    diagnostics = [json.loads((folder / f"graph-{s}.json").read_text()) for s in (3407, 3413)]
    assembly["graph"]["skip"] = inspect(folder, "graph", "skip")
    KEY["skip"] = "Skip final unroll"
    (folder / "assembly.json").write_text(json.dumps(assembly, indent=2) + "\n", encoding="utf-8")
    render(folder, sessions, assembly, diagnostics)

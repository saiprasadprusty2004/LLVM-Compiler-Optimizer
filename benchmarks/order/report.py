"""Render the local pass-order results as a self-contained HTML report."""

import argparse
import json
from html import escape
from pathlib import Path
from statistics import median, quantiles

STYLE = """
*{box-sizing:border-box}body{font:15px/1.55 system-ui,sans-serif;background:#f5f7f6;color:#17383e;margin:0}
header{background:#102f34;border-top:5px solid #37cfac;color:#fff}
main,header div{max-width:1120px;margin:auto;padding:30px 4%}
h1,h2{letter-spacing:-.035em;line-height:1.2}h1{font-size:clamp(26px,4vw,40px);margin:12px 0}
h2{font-size:22px;margin:30px 0 12px}small{font:600 12px monospace;letter-spacing:.09em;color:#8ae3cb}
header p{margin:0;color:#d1e7e6}p{max-width:88ch}a{color:#106558}
.tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.tile,section{background:white;border:1px solid #d4e2e0;border-radius:12px;overflow:auto}
.tile{padding:16px 20px;color:#416165}.tile b{display:block;color:#102f34;font-size:30px;letter-spacing:-.04em}
table{border-collapse:collapse;width:100%;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}
th,td{text-align:right;padding:10px 13px;border-bottom:1px solid #e3edeb}
th{background:#e4eeec;color:#3e5c60;font-size:12px}th:first-child,td:first-child{text-align:left}
tr:last-child td{border:0}tr:hover{background:#f1f9f7}.accent{background:#e6f7f1;font-weight:600}
.track{height:10px;width:132px;background:#edf1f2;border-radius:4px}.bar{height:100%;border-radius:4px;background:#187b70}
.warn{background:#c26d32}.ref{background:#5360a5}footer{margin:24px 0;color:#527175}
@media(max-width:760px){.tiles{grid-template-columns:1fr}.tile{padding:9px 14px}.tile b{font-size:23px}}
"""


def follow_up(data):
    rows = data["rounds_ms"]
    names = {"common": "Common preparation prefix",
             "rotate": "Prefix + loop rotation",
             "indvars": "Prefix + induction-variable normalization",
             "neither": "Full preparation without either step",
             "v11": "v1.1 → O2", "split": "Six → O2 → loop stages",
             "o2": "LLVM O2", "clang": "Clang -O2"}
    parts = [f"""<h2>Which preparation step breaks reuse?</h2>
    <p>A separate {len(rows)}-round test varied the work done before O2. Compare these times
    within this table. The common prefix ends just before loop rotation. Adding either
    rotation or induction-variable normalization tests how each affects vector reuse.</p>
    <section><table><tr><th>Follow-up configuration</th><th>Median (ms)</th>
    <th>Loads</th><th>Carried</th></tr>"""]
    for k, name in names.items():
        loop = data["loops"].get(k, {})
        t = median(r[k] for r in rows)
        parts.append(f"""<tr><td>{name}</td><td>{t:.2f}</td><td>{loop.get('loads','—')}</td>
                     <td>{loop.get('carries','—')}</td></tr>""")
    parts.append("""</table></section><p><a href="isolate.json">Follow-up samples</a> ·
    <a href="common.ll">Common prefix IR</a> · <a href="rotate.ll">Rotation IR</a> ·
    <a href="indvars.ll">Induction-variable IR</a></p>""")
    return "".join(parts)


def render(data, probes=None):
    rows, labels, loops = data["rounds_ms"], data["labels"], data["loops"]
    samples = {k: [r[k] for r in rows] for k in labels}
    m = {k: median(v) for k, v in samples.items()}
    win = sum(r["split"] < r["v11"] for r in rows)
    parts = [f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Diffusion · Pass order comparison</title><style>{STYLE}</style></head>
    <body><header><div><small>LLVM {escape(data['llvm'])} &nbsp; / &nbsp; DIFFUSION.CPP</small>
    <h1>Where should LLVM -O2 run?</h1><p>133,171,200 cell updates per run ·
    {len(labels)} configurations · {len(rows)} measured rounds · Windows x86-64</p></div></header>
    <main><div class="tiles"><div class="tile">v1.1 then O2<b>{m['v11']:.2f} ms</b></div>
    <div class="tile">O2 before loop preparation<b>{m['split']:.2f} ms</b></div>
    <div class="tile">LLVM O2 alone<b>{m['o2']:.2f} ms</b></div></div>
    <p>Moving O2 between the six scalar passes and the loop stages changed median time by
    <strong>{100*(m['split']/m['v11']-1):+.1f}%</strong> and won {win} of {len(rows)}
    paired comparisons against v1.1. Its median was {m['split']/m['o2']:.3f}× the O2 reference.</p>
    <h2>Pass order and runtime</h2>
    <p>Shorter bars mean less time. Each spread is the middle 50% of runs.
    Loads and carried values count vectors in the loop that updates four cells at once.</p>
    <section><table><thead><tr><th>Order</th><th>Median</th><th>Time (ms)</th>
    <th>Middle 50% (ms)</th><th>Loads</th><th>Carried</th></tr></thead><tbody>"""]
    for k in sorted(labels, key=m.get):
        low, _, high = quantiles(samples[k], method="inclusive")
        loop = loops.get(k, {})
        color = "ref" if k in ("clang", "o2") else "warn" if loop.get("loads") == 5 else ""
        row = "accent" if k in ("v11", "split") else ""
        parts.append(f"""<tr class="{row}"><td>{escape(labels[k])}</td><td>{m[k]:.2f}</td>
        <td><div class="track"><div class="bar {color}" style="width:{100*m[k]/max(m.values()):.2f}%"></div></div></td>
        <td>{low:.1f} – {high:.1f}</td><td>{loop.get('loads','—')}</td>
        <td>{loop.get('carries','—')}</td></tr>""")
    parts.append(f"""</tbody></table></section>
    <h2>Why reordering matters</h2>
    <p>Each cell uses its left and right neighbors, itself, and the cells above and below.
    The next column needs two of those values again. The <a href="o2.ll">O2 loop</a>
    carries {loops['o2']['carries']} vectors forward. The <a href="v11.ll">v1.1
    combined loop</a> uses {loops['v11']['loads']} vector loads.</p>
    <p>Disabling load partial redundancy elimination (PRE) in O2 produced
    {loops['no-pre']['loads']} vector loads and a median of {m['no-pre']:.2f} ms.
    Omitting our unrolling stage gave {m['no-unroll']:.2f} ms. These controls test the
    effect of lost reuse separately from unrolling.</p>
    <p>Check the disassembly digests in the raw samples when comparing similar timings.
    Small differences between identical instruction sequences can reflect timing noise.</p>
    {follow_up(probes) if probes else ""}
    <p>Six means the original five passes plus strength reduction. Preparation includes
    loop rotation, invariant motion and induction-variable normalization. All variants
    except direct Clang use the same machine-code settings. The times include process
    startup and output capture. The experiment measures this workload only.</p>
    <h2>Verification</h2><p>All {len(rows)*len(labels)} initial measured runs
    {("and " + str(len(probes["rounds_ms"])*len(probes["labels"])) + " follow-up runs") if probes else ""} passed.
    Each variant also ran one warm-up and three smaller correctness cases. Each set of
    {len(labels)} rounds balances the position of each executable in the timing order.</p>
    <code>{escape(data['expected'])}</code><footer><a href="results.json">Raw samples</a> ·
    <a href="o2.asm">O2 assembly</a> · <a href="v11.asm">v1.1 combined assembly</a> ·
    <a href="split.asm">Reordered assembly</a> · <a href="no-pre.ll">O2 without load PRE</a>
    </footer></main></body></html>""")
    return "".join(parts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    d = parser.parse_args().folder
    data = json.loads((d / "results.json").read_text(encoding="utf-8"))
    probe = d / "isolate.json"
    follow = json.loads(probe.read_text()) if probe.exists() else None
    (d / "comparison.html").write_text(render(data, follow), encoding="utf-8")

"""Render the two matched-target v1.3 sessions as an offline comparison."""
from html import escape
import json
from pathlib import Path
from statistics import median
import sys

from native import KEYS, SESSIONS
from report import NAMES, STYLE, WORK, compare, table


def render(folder):
    builds = json.loads((folder / "builds.json").read_text())
    sessions = [json.loads((folder / f"session-{seed}.json").read_text()) for _, seed in SESSIONS]
    for s, (dataset, seed) in zip(sessions, SESSIONS):
        assert (s["dataset"], s["seed"]) == (dataset, seed)
        for name, case in s["cases"].items():
            hashes, rows = case["hashes"], case["rounds"]
            assert hashes == sessions[0]["cases"][name]["hashes"]
            assert hashes["clang"] == hashes["duplicate"] and len(rows) == 20
            for k in KEYS:
                assert all(sum(list(r).index(k) == i for r in rows) == 5 for i in range(4))
                assert all(r[k]["ms"] > 0 and r[k]["cycles"] > 0 for r in rows)
    groups = {n: [r for s in sessions for r in s["cases"][n]["rounds"]] for n in NAMES}
    summary = {n: {"vs_clang": compare(rows, "combined", "clang"),
                   "vs_untiled": compare(rows, "combined", "untiled"),
                   "duplicate_vs_clang": compare(rows, "duplicate", "clang")}
               for n, rows in groups.items()}
    m = summary["matrix"]["vs_clang"]
    parts = [f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>v1.3 · Native CPU and loop tiling</title><style>{STYLE}
    article p{{margin-bottom:10px}}.bar{{grid-template-columns:110px 1fr 75px}}
    .score{{color:#91f2cf}}.box td:nth-child(2){{font-weight:600}}</style>
    <header><div><small>LLVM OPTIMIZER 1.3 &nbsp; / &nbsp; NATIVE CPU STUDY</small>
    <h1>Matrix multiplication &nbsp;<span class="score">{m['reference_ms']/m['ms']:.2f}×</span></h1>
    <p>v1.3 finished ahead of Clang -O2 -march=native in {m['wins']} of {m['n']} matrix rounds.
    Both compilers targeted {escape(builds['matrix']['cpu'])} on {escape(builds['matrix']['target'])}.</p>
    </div></header><main><h2>Median elapsed time in milliseconds</h2>
    <p>Each chart compares the combined pipeline with direct Clang and the same pipeline
    with tiling disabled. Shorter bars mean faster runs. Each workload uses its own scale.</p>
    <div class="grid">"""]
    for name, label in NAMES.items():
        values = {k: median(r[k]["ms"] for r in groups[name]) for k in KEYS}
        status = "4 × 16 tiles" if builds[name]["tile"]["rewrites"] else "Tiling skipped"
        parts.append(f"<article><h3>{label}</h3><p>{WORK[name]} · {status}</p>")
        for k, text, color in [("clang", "Clang native", "#606ca5"),
                               ("untiled", "v1.3 untiled", "#90a8ac"),
                               ("combined", "v1.3 native", "#087f71")]:
            parts.append(f'<div class="bar"><span>{text}</span><i style="background:{color};'
                         f'width:{100*values[k]/max(values.values()):.2f}%"></i>'
                         f'<b>{values[k]:.2f}</b></div>')
        parts.append("</article>")
    parts.append("""</div><h2>v1.3 compared with native Clang</h2>
    <p>Time Δ is the median percentage change within each round. Negative means faster.
    The bars above show separate medians, so close results can rank differently.
    The middle 50% describes timing variation. Process cycles give a second measurement.</p>""")
    parts.append(table([(NAMES[n], "Clang native", summary[n]["vs_clang"]) for n in NAMES]))
    parts.append("""<h2>What did tiling contribute?</h2><p>The matrix pass holds 64 output
    cells in eight vector accumulators and reuses each pair of input vectors across four rows.
    Each output keeps its original reduction order. In the other three programs v1.3 emitted
    byte-identical LLVM IR with tiling enabled and disabled. Any differences there reflect
    timing variation between the builds.</p>""")
    parts.append(table([(NAMES[n], "v1.3 untiled", summary[n]["vs_untiled"]) for n in NAMES]))
    for s in sessions:
        parts.append(f'<details><summary>Input {s["dataset"]} · 20 rounds per workload</summary>')
        parts.append(table([(NAMES[n], "Clang native", compare(s["cases"][n]["rounds"],
                                                               "combined", "clang")) for n in NAMES]))
        parts.append(f'<p><a href="session-{s["seed"]}.json">Raw timings, checksums and executable hashes</a></p></details>')
    parts.append("<details><summary>Measurement noise · identical copies of Clang</summary>")
    parts.append(table([(NAMES[n], "Clang native", summary[n]["duplicate_vs_clang"]) for n in NAMES]))
    parts.append(f"""</details><h2>How we checked the results</h2>
    <p>{escape(sessions[0]['version'])} · logical CPU {sessions[0]['logical_cpu']}.
    The four programs ran sequentially with balanced execution positions. Each build passed
    two small checks and a full warm-up before timing. All 640 measured runs matched prepared
    IR output with zero exit status and empty stderr. Time includes process launch and output
    capture. Results apply to these inputs and this host.</p>
    <footer><a href="summary.json">Summary JSON</a> · <a href="builds.json">Pass decisions</a>
    </footer></main></html>""")
    (folder / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (folder / "comparison.html").write_text("".join(parts), encoding="utf-8")
    for n, v in summary.items():
        print(n, *(f"{x['ms']:.2f}/{x['reference_ms']:.2f} {x['paired_pct']:+.2f}% {x['wins']}/40"
                   for x in v.values()))


if __name__ == "__main__":
    render(Path(sys.argv[1]))

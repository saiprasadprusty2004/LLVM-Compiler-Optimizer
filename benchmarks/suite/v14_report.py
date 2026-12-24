"""Render paired Windows benchmark sessions from v14.py, using only saved data."""
from html import escape
import json
from pathlib import Path
from statistics import median
import sys

from report import NAMES, STYLE, WORK, compare, table
from v14 import KEYS, PASSES, SESSIONS, SIZES

LABELS = {"share-shuffles": "shuffle pairs shared", "prefetch": "loops prefetched",
          "interleave": "interleave hints", "tile": "matrix nests tiled"}


def validate(builds, sessions):
    if builds.keys() != NAMES.keys():
        raise ValueError("Missing workload")
    first = sessions[0]
    for s, pair in zip(sessions, SESSIONS):
        if ((s["dataset"], s["seed"]) != pair or s["blocks"] != 5 or not s["control"]
                or s["cases"].keys() != NAMES.keys()
                or any(s[k] != first[k] for k in ("version", "clang", "logical_cpu"))):
            raise ValueError("Inconsistent benchmark sessions")
        for name, case in s["cases"].items():
            hashes, rows = case["hashes"], case["rounds"]
            if (case["args"] != [SIZES[name], s["dataset"]]
                    or len(case["checks"]) != 3
                    or " ".join(map(str, case["args"])) not in case["checks"]
                    or builds[name]["version"] != s["version"]
                    or hashes != first["cases"][name]["hashes"]
                    or set(hashes) != set(KEYS) or hashes["clang"] != hashes["duplicate"]
                    or len(rows) != 20 or any(row.keys() != hashes.keys() for row in rows)):
                raise ValueError("Unexpected builds or cases for " + name)
            for k in KEYS:
                if (any(sum(list(r).index(k) == i for r in rows) != 5 for i in range(4))
                        or any(r[k]["ms"] <= 0 or r[k]["cycles"] <= 0 for r in rows)):
                    raise ValueError("Invalid timings or unbalanced order for " + name)


def render(folder):
    def read(filename):
        return json.loads((folder / filename).read_text(encoding="utf-8"))

    builds = read("builds.json")
    sessions = [read(f"session-{seed}.json") for _, seed in SESSIONS]
    validate(builds, sessions)
    groups = {n: [r for s in sessions for r in s["cases"][n]["rounds"]] for n in NAMES}
    summary = {n: {"vs_clang": compare(rows, "combined", "clang"),
                   "vs_v13": compare(rows, "combined", "v13"),
                   "duplicate_vs_clang": compare(rows, "duplicate", "clang")}
               for n, rows in groups.items()}
    first = sessions[0]
    build = builds["diffusion"]
    parts = [f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>LLVM Optimizer v1.4 · Native benchmarks</title><style>{STYLE}
    .bar{{grid-template-columns:92px 1fr 65px}}
    article p{{margin-bottom:10px}}.bar:last-child{{font-weight:650}}
    </style><header><div><small>LLVM OPTIMIZER &nbsp; / &nbsp; v1.4</small>
    <h1>Native loops vs Clang -O2 -march=native</h1>
    <p>40 paired rounds per workload · 2 inputs · 640 timed executions
    <br>{escape(first['version'])} · {escape(build['cpu'])} · {escape(build['target'])}
    · logical CPU {first['logical_cpu']}</p></div></header><main>
    <h2>Median elapsed time in milliseconds</h2>
    <p>Shorter bars mean faster runs. Each workload has its own scale. Both optimizer
    versions use the combined pipeline with native targeting. Clang compiles the same C++20 source directly.</p>
    <div class="grid">"""]
    for n, label in NAMES.items():
        values = {k: median(r[k]["ms"] for r in groups[n]) for k in KEYS}
        counts = builds[n]["counts"]
        changes = [f"{LABELS[k]} × {v}" for k, v in counts.items() if v]
        status = " · ".join(changes) or f"No {LABELS[PASSES[n]]}"
        parts.append(f"<article><h3>{label}</h3><p>{WORK[n]} · {status}</p>")
        for k, text, color in [("clang", "Clang", "#606ca5"), ("v13", "v1.3", "#8da6ae"),
                               ("combined", "v1.4", "#087f71")]:
            parts.append(f'<div class="bar"><span>{text}</span><i style="background:{color};'
                         f'width:{100*values[k]/max(values.values()):.2f}%"></i>'
                         f'<b>{values[k]:.2f}</b></div>')
        parts.append("</article>")
    parts.append("""</div><h2>v1.4 against direct Clang</h2>
    <p>Negative means faster. Each delta is the median of the percentage changes
    within paired rounds. The charts use separate medians, so close rankings can differ.
    The middle 50% shows the spread of observations. Wins count faster elapsed times.</p>""")
    parts.append(table([(NAMES[n], "Clang native", summary[n]["vs_clang"]) for n in NAMES]))
    parts.append("""<h2>What changed since v1.3?</h2>
    <p>v1.4 can share a cross-lane permutation between adjacent shifts, prefetch indirect rows
    and request eight-way interleaving on long two-buffer updates. The hint leaves legality
    and tail handling to LLVM. Only the graph uses the single-thread promise.
    Matrix tiling already shipped in v1.3.</p>""")
    parts.append(table([(NAMES[n], "v1.3 native", summary[n]["vs_v13"]) for n in NAMES]))
    parts.append("""<h2>Check the variation</h2>
    <p>Two copies of the same Clang binary give a sense of timing noise. Small differences
    and inconsistent rankings across inputs warrant caution.</p>""")
    parts.append(table([(NAMES[n] + " · copy", "Clang native", summary[n]["duplicate_vs_clang"])
                        for n in NAMES]))
    for s in sessions:
        parts.append(f'<details><summary>Input {s["dataset"]} · 20 rounds per workload</summary>')
        for key, ref in (("clang", "Clang native"), ("v13", "v1.3 native")):
            parts.append(table([(NAMES[n], ref, compare(s["cases"][n]["rounds"],
                                                        "combined", key)) for n in NAMES]))
        parts.append(table([(NAMES[n] + " · copy", "Clang native",
                             compare(s["cases"][n]["rounds"], "duplicate", "clang"))
                            for n in NAMES]))
        parts.append(f'<p><a href="session-{s["seed"]}.json">Timings, checksums and binary hashes</a></p></details>')
    parts.append(f"""<h2>Verification</h2>
    <p>{escape(first['clang'])}. Before timing, the runner checked two small inputs and a full warm-up.
    Each timed invocation matched the prepared IR output, exited successfully and wrote nothing to stderr.
    Each binary occupied every position equally often. Time includes startup and output capture.
    Disabling all three passes reproduced the v1.3 optimized IR for these sources.
    Results apply to this host and these inputs.</p>
    <footer><a href="summary.json">Summary JSON</a> · <a href="builds.json">Pass counts</a>
    </footer></main></html>""")
    (folder / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (folder / "comparison.html").write_text("".join(parts), encoding="utf-8")
    for n, results in summary.items():
        print(n, *(f"{m['ms']:.2f}/{m['reference_ms']:.2f} {m['paired_pct']:+.2f}% {m['wins']}/40"
                   for m in results.values()))


if __name__ == "__main__":
    render(Path(sys.argv[1]))

"""Time the original and extended diffusion pipelines against direct Clang."""

import argparse
import json
import os
from pathlib import Path
import random
import statistics
import subprocess
import time


def render(folder, report):
    """Render paired results separately from the optimizer's four-way run."""
    labels = {
        "five/optimized": "Original five passes",
        "optimized": "Extended eight stages",
        "o2": "LLVM -O2",
        "combined": "Eight stages + LLVM -O2",
        "clang-direct": "Clang -O2",
    }
    times = report["medians_ms"]
    rounds = report["rounds_ms"]
    old, new, clang = times["five/optimized"], times["optimized"], times["clang-direct"]
    wins = sum(r["optimized"] < r["five/optimized"] for r in rounds)
    gap = f"{100 * (old - new) / (old - clang):.1f}%" if old > clang else "N/A"
    # Reuse the optimizer's offline stylesheet and content security policy.
    base = (folder / "report.html").read_text(encoding="utf-8")
    head = base.split("</style>")[0].replace("Run report", "Diffusion comparison")
    page = [head, f"""
    .bar {{font-size:15px;gap:16px}} .track {{height:13px;margin-bottom:18px}}
    .bar b {{font-variant-numeric:tabular-nums;white-space:nowrap}}
    .group {{display:grid;grid-template-columns:1fr 1fr;gap:24px}}
    @media(max-width:740px){{.group,dl{{grid-template-columns:1fr}}}}
    </style></head><body><header><div><small>LLVM optimizer &nbsp; / &nbsp; diffusion.cpp</small>
    <h1>How close did we get to Clang?</h1>
    <p>512 × 512 grid · 512 time steps · 133,171,200 interior cell updates per execution</p>
    </div></header><main><dl>
    <div><dt>Speedup vs five passes</dt><dd>{old/new:.2f}×</dd></div>
    <div><dt>Gap to Clang closed</dt><dd>{gap}</dd></div>
    <div><dt>Wins vs five passes</dt><dd>{wins} / {len(rounds)}</dd></div></dl>
    <h2>Median runtime</h2><div class="group"><section><h3>Shorter is faster</h3>"""]
    for name, label in labels.items():
        color = {"optimized": "#078160", "clang-direct": "#4059b2"}.get(name, "#607b82")
        page.append(f"""<div class="bar">{label}<b>{times[name]:.2f} ms</b></div>
        <div class="track"><div class="fill" style="background:{color};
        width:{100*times[name]/max(times.values()):.3f}%"></div></div>""")
    page.append(f"""</section><section><h3>Where the time went</h3>
    <p>The extended pipeline saved <strong>{old-new:.2f} ms</strong> against the original.
    Its median runtime was <strong>{new/clang:.2f}×</strong> the direct Clang build.</p>
    <p>Gap closed measures the time saved divided by the original difference between
    five passes and Clang. All comparisons use the same set of timed rounds.</p>
    <p>LLVM -O2 took {times['o2']:.2f} ms alone and {times['combined']:.2f} ms
    following the extended pipeline. Both use the same target cost model.</p>
    <strong>All {len(rounds)*len(times)} measured runs matched the reference output.</strong>
    </section></div><h2>Variation across rounds</h2><div class="scroll"><table>
    <tr><th>Pipeline</th><th>Middle 50% (ms)</th><th>Median (ms)</th><th>Time vs Clang</th></tr>""")
    for name, label in labels.items():
        low, mid, high = statistics.quantiles([r[name] for r in rounds], method="inclusive")
        page.append(f"""<tr><td>{label}</td><td>{low:.2f} – {high:.2f}</td>
                    <td>{mid:.2f}</td><td>{mid/clang:.2f}×</td></tr>""")
    page.append(f"""</table></div><h2>Measurement method</h2>
    <p>Each executable ran once to warm up and {len(rounds)} times for measurement.
    Order was randomized in balanced blocks of five. Times include process startup and
    output capture. The direct build uses clang++ -O2 -std=c++20. These results apply
    to this workload on this computer.</p>
    <footer><a href="comparison.json">Paired timings</a> ·
    <a href="report.html">Separate four-way run and IR comparison</a> ·
    <a href="five/report.html">Original optimizer report</a></footer></main></body></html>""")
    (folder / "comparison.html").write_text("".join(page), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Completed diffusion benchmark directory")
    parser.add_argument("--blocks", type=int, default=4, choices=range(1, 11))
    args = parser.parse_args()
    folder = args.directory.resolve()
    info = json.loads((folder / "report.json").read_text())
    if (info["input"] != "diffusion.cpp" or info["command"] != "benchmark"
            or info["error"] or info["arguments"] != ["512", "7"]
            or len(info["passes"]) != 8):
        parser.error("Expected the eight-stage diffusion benchmark with arguments 512 7")
    five = json.loads((folder / "five/report.json").read_text())
    if five["input"] != info["input"] or len(five["passes"]) != 5 or five["error"]:
        parser.error("Expected the five-pass build in the five subdirectory")
    variants = ["five/optimized", "optimized", "o2", "combined", "clang-direct"]
    samples = []
    reference = (folder / "baseline.stdout").read_bytes()
    if not reference.startswith(b"total="):
        parser.error("Missing reference checksum")

    def run(name):
        binary = folder / (name + (".exe" if os.name == "nt" else ""))
        start = time.perf_counter_ns()
        result = subprocess.run([binary, *info["arguments"]], timeout=60, check=True,
                                stdin=subprocess.DEVNULL, capture_output=True)
        elapsed = (time.perf_counter_ns() - start) / 1e6
        if result.stdout != reference or result.stderr:
            raise RuntimeError(f"Output mismatch in {name}")
        return elapsed

    for variant in variants:
        run(variant)
    rng = random.Random(723)
    for _ in range(args.blocks):
        order = rng.sample(variants, len(variants))
        for i in rng.sample(range(len(order)), len(order)):
            samples.append({v: run(v) for v in order[i:] + order[:i]})

    medians = {v: statistics.median(r[v] for r in samples) for v in variants}
    report = {
        "input": info["input"], "arguments": info["arguments"], "llvm": info["llvm"],
        "target": info["target"], "cpu": info["cpu"], "rounds_ms": samples,
        "warmups_per_binary": 1, "output": reference.decode().strip(), "medians_ms": medians,
    }
    (folder / "comparison.json").write_text(json.dumps(report, indent=2) + "\n")
    render(folder, report)
    for variant, ms in medians.items():
        print(f"{variant:18} {ms:8.2f} ms    {ms / medians['clang-direct']:.3f} x Clang time")


if __name__ == "__main__":
    main()

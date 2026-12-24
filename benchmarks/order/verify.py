"""Compare two CLI benchmark directories for the v1.1 to v1.2 diffusion change."""

import argparse
from html import escape
import json
from pathlib import Path
from statistics import median, quantiles

from measure import inspect_loop, measure
from report import STYLE

LABELS = {"v11": "v1.1 combined", "combined": "v1.2 combined", "o2": "LLVM -O2",
          "clang-direct": "Clang -O2", "optimized": "Custom eight stages"}


def compare(old, new):
    previous, current = [json.loads((d / "report.json").read_text(encoding="utf-8"))
                         for d in (old, new)]
    for info in (previous, current):
        if (info["error"] or info["input"] != "diffusion.cpp" or info["pipeline"] != "all"
                or info["arguments"] != ["512", "7"] or len(info["passes"]) != 8
                or len(info["variants"]) != 4 or any(v["status"] != "matched" for v in info["variants"])):
            raise ValueError("Expected successful four-way diffusion benchmarks with arguments 512 7")
    if previous.get("optimizer", "1.1") != "1.1" or current["optimizer"] != "1.2":
        raise ValueError("Expected v1.1 followed by v1.2")
    env = {k: current[k] for k in ("llvm", "target", "cpu")}
    if any(previous[k] != v for k, v in env.items()):
        raise ValueError("Mismatched benchmark environments")
    for name in ("prepared.ll", "baseline.ll", "optimized.ll", "o2.ll"):
        if (old / name).read_bytes() != (new / name).read_bytes():
            raise ValueError(f"Control changed: {name}")
    stages = [p["name"] for p in current["combined_passes"]]
    custom = [p["name"] for p in previous["passes"]]
    if stages != custom[:6] + ["llvm-o2"] + custom[6:]:
        raise ValueError("Unexpected combined pass order")
    loops = {"v11": inspect_loop(old, "combined"),
             "combined": inspect_loop(new, "combined"), "o2": inspect_loop(new, "o2")}
    series = [measure(new, 5, seed, LABELS, {"v11": old / "combined"}) for seed in (1207, 2127)]
    return summarize(series, env, loops, stages)


def summarize(series, env, loops, stages):
    data = {k: series[0][k] for k in ("arguments", "checks", "expected", "labels")}
    data["rounds_ms"] = [r for s in series for r in s["rounds_ms"]]
    data["series"] = [
        dict(seed=s["seed"], rounds=len(s["rounds_ms"]), warmups=s["warmups"],
             medians_ms={k: median(r[k] for r in s["rounds_ms"]) for k in LABELS})
        for s in series]
    rows = data["rounds_ms"]
    times = {k: median(r[k] for r in rows) for k in LABELS}
    data.update(env, loops=loops, medians_ms=times, stages=stages,
                reduction_pct=100 * (1 - times["combined"] / times["v11"]),
                speedup=times["v11"] / times["combined"],
                wins=sum(r["combined"] < r["v11"] for r in rows))
    return data


def render(data):
    rows, times = data["rounds_ms"], data["medians_ms"]
    old, new = times["v11"], times["combined"]
    diff = abs(data["reduction_pct"])
    direction = "lower" if new < old else "higher" if new > old else "different"
    parts = [f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>LLVM Optimizer · v1.2 benchmark</title><style>{STYLE}</style></head>
    <body><header><div><small>LLVM OPTIMIZER 1.2 &nbsp; / &nbsp; DIFFUSION.CPP</small>
    <h1>Moving LLVM -O2 ahead of loop preparation</h1>
    <p>LLVM {escape(data['llvm'])} · {escape(data['target'])} · {escape(data['cpu'])}
    · 133,171,200 cell updates per run</p></div></header>
    <main><div class="tiles"><div class="tile">v1.1 combined<b>{old:.2f} ms</b></div>
    <div class="tile">v1.2 combined<b>{new:.2f} ms</b></div>
    <div class="tile">Speedup over v1.1<b>{data['speedup']:.2f}×</b></div></div>
    <p>The new median runtime was <strong>{diff:.1f}% {direction}</strong>.
    v1.2 finished ahead of v1.1 in {data['wins']} of {len(rows)} paired rounds.
    The new median was {new/times['o2']:.3f}× the time of LLVM -O2 alone and
    {new/times['clang-direct']:.3f}× the time of a direct Clang -O2 build.</p>
    <h2>Runtime and vector loads</h2><p>Shorter bars indicate faster runs.
    The last two columns count vector loads and values carried between iterations
    in the inner loop of the optimized IR. Dashes indicate unexamined builds.</p>
    <section><table><tr><th>Pipeline</th><th>Median (ms)</th><th>Runtime</th>
    <th>Middle 50% (ms)</th><th>Loads</th><th>Carried</th></tr>"""]
    for key, label in data["labels"].items():
        low, _, high = quantiles([r[key] for r in rows], method="inclusive")
        loop = data["loops"].get(key, {})
        color = "warn" if key == "v11" else "" if key == "combined" else "ref"
        parts.append(f"""<tr class="{'accent' if key == 'combined' else ''}">
        <td>{escape(label)}</td><td>{times[key]:.2f}</td><td><div class="track">
        <div class="bar {color}" style="width:{100*times[key]/max(times.values()):.2f}%"></div>
        </div></td><td>{low:.2f} – {high:.2f}</td><td>{loop.get('loads','—')}</td>
        <td>{loop.get('carries','—')}</td></tr>""")
    parts.append("""</table></section><h2>Consistency across sessions</h2>
    <p>All rounds contribute to the pooled medians above. These separate session medians
    show how the same programs varied over time. All values are in milliseconds.</p>
    <section><table><tr><th>Seed</th>""" +
                 "".join(f"<th>{escape(label)}</th>" for label in data["labels"].values()) + "</tr>")
    for session in data["series"]:
        parts.append(f"<tr><td>{session['seed']}</td>" +
                     "".join(f"<td>{session['medians_ms'][k]:.2f}</td>" for k in data["labels"]) +
                     "</tr>")
    parts.append(f"""</table></section><h2>What changed</h2>
    <p>v1.1 ran all eight stages before LLVM -O2. v1.2 runs the six scalar passes,
    then LLVM -O2, then loop preparation, vectorization and unrolling.
    Neighboring cells share inputs. Carrying a vector into the next iteration
    lets the loop reuse those inputs. Static load counts describe the IR only.</p>
    <h2>Verification and timing</h2><p>Prepared, baseline, custom and LLVM -O2 IR
    matched byte for byte across versions. Each build passed three small cases and
    one warm-up per session. All {len(rows)*len(times)} measured runs produced the same checksum,
    empty stderr and zero exit status.</p><code>{escape(data['expected'])}</code>
    <p>The simulation ran 512 steps with tuning 7 on a 512 × 512 grid. The timing
    includes startup and output capture. Each executable ran equally often in each
    position. Small differences can vary between sessions. The four-way CLI report
    uses a separate timing series.</p><footer><a href="comparison.json">Paired samples</a>
    · <a href="report.html">Four-way CLI report</a> · <a href="report.json">Pass counts</a>
    </footer></main></body></html>""")
    return "".join(parts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("v11", type=Path)
    parser.add_argument("v12", type=Path)
    args = parser.parse_args()
    data = compare(args.v11.resolve(), args.v12.resolve())
    print(data["medians_ms"], data["wins"], data["reduction_pct"])
    (args.v12 / "comparison.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    (args.v12 / "comparison.html").write_text(render(data), encoding="utf-8")

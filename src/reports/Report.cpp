#include "Style.h"
#include "Toolchain.h"
#include "optimizer/Optimizer.h"
#include <algorithm>
#include <iomanip>
#include <llvm/Support/JSON.h>
#include <llvm/Support/raw_ostream.h>
#include <llvm/TargetParser/Host.h>
#include <sstream>

namespace opt {
namespace {
std::string html(const std::string &s) {
  std::string text;
  for (char c : s) {
    if (c == '&')
      text += "&amp;";
    else if (c == '<')
      text += "&lt;";
    else if (c == '>')
      text += "&gt;";
    else
      text += c;
  }
  return text;
}

double median(std::vector<double> values) {
  if (values.empty())
    return 0;
  std::sort(values.begin(), values.end());
  return (values[values.size() / 2] + values[(values.size() - 1) / 2]) / 2;
}

std::string number(double x) {
  std::ostringstream stream;
  stream << std::fixed << std::setprecision(3) << x;
  return stream.str();
}

template <class Metric>
void chart(std::ostream &out, const std::vector<Variant> &variants, const char *label,
           Metric metric, bool integer = false) {
  double maximum = 0;
  for (auto &v : variants)
    maximum = std::max(maximum, double(metric(v)));
  out << "<section><h3>" << label << "</h3>";
  for (auto &v : variants) {
    auto value = metric(v);
    out << "<div class=bar>" << v.label << "<b>"
        << (integer ? std::to_string(static_cast<unsigned>(value)) : number(value))
        << "</b></div><div class=track><div class=fill style='width:"
        << (maximum ? value * 100.0 / maximum : 0) << "%'></div></div>";
  }
  out << "</section>";
}

std::string data(const Options &o, const Report &r) {
  using namespace llvm;
  std::string text;
  raw_string_ostream stream(text);
  json::OStream js(stream, 2);
  js.object([&] {
    js.attribute("schema", 1);
    js.attribute("optimizer", OPTIMIZER_VERSION);
    js.attribute("command", o.action);
    js.attribute("pipeline", o.pass);
    js.attribute("input", json::fixUTF8(o.input.filename().string()));
    js.attribute("llvm", tools::version);
    js.attribute("cpu", sys::getHostCPUName());
    js.attribute("march", o.native ? "native" : "default");
    js.attribute("native_passes", o.native && o.nativePasses && o.pass != "five");
    js.attribute("single_thread", o.singleThread);
    js.attribute("target", r.target);
    js.attribute("error", json::fixUTF8(r.error));
    js.attribute("before", r.initialCount);
    js.attribute("after", r.finalCount);
    js.attributeArray("arguments", [&] {
      for (auto &a : o.args)
        js.value(json::fixUTF8(a));
    });
    auto stages = [&](const std::vector<Change> &changes) {
      for (auto &p : changes)
        js.object([&] {
          js.attribute("name", p.pass);
          js.attribute("before", p.before);
          js.attribute("after", p.after);
          js.attribute("interleave_hints", p.interleaveHints);
          if (p.pass == "llvm-o2")
            js.attribute("rewrites", nullptr);
          else
            js.attribute("rewrites", p.rewrites);
          js.attributeArray("remarks", [&] {
            for (const auto &msg : p.remarks)
              js.value(json::fixUTF8(msg));
          });
        });
    };
    js.attributeArray("passes", [&] { stages(r.changes); });
    if (!r.variants.empty())
      js.attributeArray("combined_passes", [&] { stages(r.combinedChanges); });
    js.attributeArray("variants", [&] {
      for (auto &v : r.variants)
        js.object([&] {
          js.attribute("id", v.id);
          js.attribute("label", v.label);
          js.attribute("status", v.status);
          js.attribute("instructions", v.instructions);
          js.attribute("optimization_ms", v.optimizationMs);
          if (v.status != "not run")
            js.attribute("exit_code", v.exitCode);
          js.attributeArray("samples_ms", [&] {
            for (auto x : v.samples)
              js.value(x);
          });
          if (!v.samples.empty() && r.error.empty()) {
            js.attribute("median_ms", median(v.samples));
            js.attribute("min_ms", *std::min_element(v.samples.begin(), v.samples.end()));
            js.attribute("max_ms", *std::max_element(v.samples.begin(), v.samples.end()));
          }
        });
    });
  });
  return text;
}
} // namespace

void writeReport(const Options &o, const Report &r) {
  save(o.out / "report.json", data(o, r));
  unsigned changes = 0;
  for (auto &p : r.changes)
    changes += p.rewrites;
  std::ostringstream s;
  s << pageHead << "<header><div><small>LLVM Optimizer " OPTIMIZER_VERSION " &nbsp; / &nbsp; "
    << o.action << "</small><h1>" << html(o.input.filename().string()) << "</h1><p>LLVM "
    << tools::version << " &nbsp; &middot; &nbsp; " << html(r.target)
    << " &nbsp; &middot; &nbsp; " << html(llvm::sys::getHostCPUName().str())
    << (o.native ? " (native target)" : " (host, default target settings)")
    << (o.singleThread ? " · single-thread assumption" : "") << "</p></div></header><main>";
  if (!r.error.empty())
    s << "<div class=error>Run incomplete. " << html(r.error) << "</div>";
  s << "<dl><div><dt>Prepared IR</dt><dd>" << r.initialCount << "</dd></div><div><dt>"
    << (o.pass == "combined" ? "Combined" : "Custom") << " IR</dt><dd>"
    << (r.after.empty() ? "—" : std::to_string(r.finalCount))
    << "</dd></div><div><dt>Custom rewrites</dt><dd>" << changes << "</dd></div></dl>";
  if (!r.variants.empty() && r.error.empty()) {
    s << "<h2>Four pipelines</h2><p><strong>Outputs and exit codes match.</strong> " << o.runs
      << " timed runs per pipeline after one warm-up. Lower bars represent smaller "
         "measurements.</p>"
      << "<div class=charts>";
    chart(s, r.variants, "Instructions", [](auto &v) { return v.instructions; }, true);
    chart(s, r.variants, "IR pipeline · ms", [](auto &v) { return v.optimizationMs; });
    chart(s, r.variants, "Median runtime · ms", [](auto &v) { return median(v.samples); });
    s << "</div><div class=scroll><table><tr><th>Pipeline</th><th>Min (ms)</th><th>Median "
         "(ms)</th><th>Max (ms)</th><th>Exit</th></tr>";
    for (auto &v : r.variants) {
      auto range = std::minmax_element(v.samples.begin(), v.samples.end());
      s << "<tr><td>" << v.label << "</td><td>" << number(*range.first) << "</td><td>"
        << number(median(v.samples)) << "</td><td>" << number(*range.second) << "</td><td>"
        << v.exitCode << "</td></tr>";
    }
    s << "</table></div><p>Runtime includes startup and output capture. IR pipeline time is a "
         "single measurement including pass instrumentation. Compare Custom with Prepared IR, "
         "then Combined with LLVM -O2.</p>";
  }
  auto stages = [&](const char *title, const std::vector<Change> &changes) {
    s << "<h2>" << title
      << "</h2><div "
         "class=scroll><table><tr><th>Pass</th><th>Before</th><th>After</th><th>Rewrites</th></"
         "tr>";
    for (auto &p : changes)
      s << "<tr><td>" << p.pass << "</td><td>" << p.before << "</td><td>" << p.after
        << "</td><td>" << (p.pass == "llvm-o2" ? "—" : std::to_string(p.rewrites))
        << "</td></tr>";
    s << "</table></div>";
    for (const auto &p : changes)
      if (!p.remarks.empty()) {
        s << "<details open><summary>" << html(p.pass) << " · remarks</summary><ul>";
        for (const auto &msg : p.remarks)
          s << "<li style='overflow-wrap:anywhere'>" << html(msg) << "</li>";
        s << "</ul></details>";
      }
  };
  stages(o.pass == "combined" ? "Combined stages" : "Custom stages", r.changes);
  if (!r.combinedChanges.empty())
    stages("Combined stages", r.combinedChanges);
  s << "<p>Counts refer to static IR instructions. Loop preparation and cleanup "
       "affect instruction counts. Vectorization and unrolling count successful LLVM loop "
       "transformations. LLVM -O2 is measured as one stage with no rewrite count.</p>";
  s << "<h2>LLVM IR comparison</h2><div class=pair><section><h3>Prepared</h3><pre>"
    << html(r.before) << "</pre></section><section><h3>"
    << (o.pass == "combined" ? "After combined pipeline" : "After custom passes")
    << "</h3><pre>" << html(r.after)
    << "</pre></section></div><footer><a href='report.json'>View JSON measurements</a> &nbsp; "
       "/ &nbsp; LLVM Optimizer</footer></main></body></html>";
  save(o.out / "report.html", s.str());
}
} // namespace opt

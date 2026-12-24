#include "optimizer/Optimizer.h"
#include <chrono>
#include <llvm/IR/Module.h>
#include <llvm/Transforms/Utils/Cloning.h>
#include <stdexcept>

namespace opt {
using Clock = std::chrono::steady_clock;
static double elapsed(Clock::time_point start) {
  return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}

void benchmark(const Options &o, const llvm::Module &base, Report &r) {
  r.variants = {{"baseline", "Prepared IR"},
                {"optimized", "Custom"},
                {"o2", "LLVM -O2"},
                {"combined", "Combined"}};
  std::vector<fs::path> binaries;
  for (auto &v : r.variants) {
    auto m = llvm::CloneModule(base);
    std::vector<Change> changes;
    auto start = Clock::now();
    if (v.id == "optimized")
      custom(*m, o.pass, changes, o);
    else if (v.id == "o2")
      standard(*m, o);
    else if (v.id == "combined")
      combined(*m, o.pass, r.combinedChanges, o);
    v.optimizationMs = v.id == "baseline" ? 0.0 : elapsed(start);
    verify(*m);
    v.instructions = instructions(*m);
    auto text = ir(*m);
    if (v.id == "optimized") {
      r.after = text;
      r.finalCount = v.instructions;
      r.changes = changes;
    }
    fs::path file = o.out / (v.id + ".ll");
    save(file, text);
    binaries.push_back(build(o, file));
  }

  std::string expectedOut, expectedErr;
  int expectedCode = 0;
  // Round zero checks the reference and warms each executable. Rotate the
  // starting variant to distribute first-run effects across the sample set.
  for (unsigned round = 0; round <= o.runs; ++round) {
    for (unsigned j = 0; j < r.variants.size(); ++j) {
      auto i = (j + round) % r.variants.size();
      auto &v = r.variants[i];
      auto log = o.out / v.id;
      auto start = Clock::now();
      v.exitCode = execute(binaries[i], o.args, log);
      auto ms = elapsed(start);
      auto output = read(log.string() + ".stdout");
      auto errors = read(log.string() + ".stderr");
      if (!round && !i) {
        expectedOut = output;
        expectedErr = errors;
        expectedCode = v.exitCode;
      }
      if (output != expectedOut || errors != expectedErr || v.exitCode != expectedCode) {
        v.status = "mismatch";
        throw std::runtime_error(v.label +
                                 " differs from the reference run. See captured output.");
      }
      v.status = "matched";
      if (round)
        v.samples.push_back(ms);
    }
  }
}
} // namespace opt

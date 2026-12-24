#include "Loops.h"
#include "optimizer/Native.h"
#include "optimizer/Optimizer.h"
#include "optimizer/Passes.h"
#include <llvm/IR/Module.h>
#include <llvm/IR/Verifier.h>
#include <llvm/Passes/PassBuilder.h>
#include <llvm/Transforms/Utils/Mem2Reg.h>
#include <stdexcept>

using namespace llvm;

namespace opt {
void verify(const Module &m) {
  std::string message;
  raw_string_ostream stream(message);
  if (verifyModule(m, &stream))
    throw std::runtime_error("Invalid LLVM IR: " + message);
}

std::string ir(const Module &m) {
  std::string text;
  raw_string_ostream out(text);
  m.print(out, nullptr);
  return text;
}

unsigned instructions(const Module &m) {
  unsigned count = 0;
  for (const auto &f : m)
    for (const auto &bb : f)
      count += bb.size();
  return count;
}

namespace {
struct Managers {
  LoopAnalysisManager loops;
  FunctionAnalysisManager functions;
  CGSCCAnalysisManager cgs;
  ModuleAnalysisManager modules;
  PassBuilder builder;
  explicit Managers(TargetMachine *tm = nullptr) : builder(tm) {
    builder.registerModuleAnalyses(modules);
    builder.registerCGSCCAnalyses(cgs);
    builder.registerFunctionAnalyses(functions);
    builder.registerLoopAnalyses(loops);
    builder.crossRegisterProxies(loops, functions, cgs, modules);
  }
};

struct CustomPass : PassInfoMixin<CustomPass> {
  Transform transform;
  unsigned *changes;
  CustomPass(Transform fn, unsigned &n) : transform(fn), changes(&n) {}
  PreservedAnalyses run(Function &f, FunctionAnalysisManager &am) {
    auto n = transform(f, am);
    *changes += n;
    return n ? PreservedAnalyses::none() : PreservedAnalyses::all();
  }
};

struct Stage {
  const char *id;
  Transform run;
};
const Stage stages[] = {{"fold", fold},     {"simplify", simplify},
                        {"sccp", sccp},     {"licm", licm},
                        {"dce", eliminate}, {"strength-reduction", reduceStrength},
                        {"tile", tile}};
} // namespace

void promote(Module &m) {
  Managers pm;
  FunctionPassManager fpm;
  fpm.addPass(PromotePass());
  for (auto &f : m)
    if (!f.isDeclaration())
      fpm.run(f, pm.functions);
  verify(m);
}

namespace {
void scalarStages(Module &m, Managers &pm, const std::string &pass, std::vector<Change> &stats,
                  bool tiling) {
  for (auto [id, fn] : stages) {
    if (fn == tile && !tiling)
      continue;
    const bool original = pass == "five" && fn != reduceStrength && fn != tile;
    if (pass != "all" && pass != id && !original)
      continue;
    Change change{id, instructions(m), 0, 0};
    FunctionPassManager fpm;
    fpm.addPass(CustomPass(fn, change.rewrites));
    for (auto &f : m)
      if (!f.isDeclaration() && !f.hasOptNone())
        fpm.run(f, pm.functions);
    verify(m);
    change.after = instructions(m);
    if (fn == tile)
      change.remarks.push_back(change.rewrites
                                   ? "Blocked independent matrix updates into 4 x 16 tiles."
                                   : "No eligible matrix loop nest.");
    stats.push_back(change);
  }
}

void loopStages(Module &m, Managers &pm, const std::string &pass, std::vector<Change> &stats,
                const Options &o, bool afterO2 = false) {
  bool tune = o.native && o.nativePasses;
  for (auto id : {"vectorize", "unroll"}) {
    if (pass != "all" && pass != id)
      continue;
    Change change{id, instructions(m), 0, 0};
    runLoopStage(m, pm.builder, pm.functions, change,
                 change.pass == "vectorize" || pass == "unroll",
                 tune && !afterO2 && pass == "all");
    stats.push_back(std::move(change));
  }
  if (tune && pass != "five")
    nativeStages(m, pm.functions, pass, o.singleThread, stats);
}
} // namespace

void custom(Module &m, const std::string &pass, std::vector<Change> &stats, const Options &o) {
  auto tm = targetFor(m, o.native);
  Managers pm(tm.get());
  auto start = stats.size();
  scalarStages(m, pm, pass, stats, o.tiling);
  loopStages(m, pm, pass, stats, o);
  if (stats.size() == start)
    throw std::runtime_error("Unknown pass: " + pass);
}

static void runO2(Module &m, const Options &o, Change *tuning) {
  auto tm = targetFor(m, o.native);
  Managers pm(tm.get());
  if (tuning)
    pm.builder.registerVectorizerStartEPCallback(
        [tuning](FunctionPassManager &passes, OptimizationLevel) {
          passes.addPass(InterleavePass(*tuning));
        });
  auto o2 = pm.builder.buildPerModuleDefaultPipeline(OptimizationLevel::O2);
  o2.run(m, pm.modules);
  verify(m);
}

void standard(Module &m, const Options &o) { runO2(m, o, nullptr); }

void combined(Module &m, const std::string &pass, std::vector<Change> &stats,
              const Options &o) {
  auto tm = targetFor(m, o.native);
  {
    Managers pm(tm.get());
    scalarStages(m, pm, pass, stats, o.tiling);
  }
  // Give O2's GVN a chance to reuse neighboring loads before loop rotation
  // and induction-variable normalization change the stencil's address expressions.
  Change o2{"llvm-o2", instructions(m), 0, 0};
  runO2(m, o, pass == "all" && o.native && o.nativePasses ? &o2 : nullptr);
  o2.after = instructions(m);
  stats.push_back(std::move(o2));
  if (pass == "all") {
    // The module pipeline can replace entire functions. Start with fresh analyses.
    Managers pm(tm.get());
    loopStages(m, pm, pass, stats, o, true);
  }
}
} // namespace opt

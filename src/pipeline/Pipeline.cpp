#include "Loops.h"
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
                        {"dce", eliminate}, {"strength-reduction", reduceStrength}};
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

void custom(Module &m, const std::string &pass, std::vector<Change> &stats) {
  auto tm = targetFor(m);
  Managers pm(tm.get());
  for (auto [id, fn] : stages) {
    const bool original = pass == "five" && fn != reduceStrength;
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
    stats.push_back(change);
  }
  for (auto id : {"vectorize", "unroll"}) {
    if (pass != "all" && pass != id)
      continue;
    Change change{id, instructions(m), 0, 0};
    runLoopStage(m, pm.builder, pm.functions, change,
                 change.pass == "vectorize" || pass == "unroll");
    stats.push_back(std::move(change));
  }
  if (stats.empty())
    throw std::runtime_error("Unknown pass: " + pass);
}

void standard(Module &m) {
  auto tm = targetFor(m);
  Managers pm(tm.get());
  auto o2 = pm.builder.buildPerModuleDefaultPipeline(OptimizationLevel::O2);
  o2.run(m, pm.modules);
  verify(m);
}
} // namespace opt

// Standalone experiment. Recreate the v1.1 order with the library entry points.
#include "optimizer/Optimizer.h"
#include "pipeline/Loops.h"
#include <iostream>
#include <llvm/Analysis/LoopInfo.h>
#include <llvm/Support/CommandLine.h>
#include <llvm/Transforms/Utils/Cloning.h>
#include <stdexcept>

using namespace llvm;
using namespace opt;

namespace {
// Isolate loop canonicalization from the vectorizer. The preparation string
// matches src/pipeline/Loops.cpp in the v1.1 tag.
void prepareOnly(Module &m) {
  auto machine = targetFor(m);
  LoopAnalysisManager loops;
  FunctionAnalysisManager functions;
  CGSCCAnalysisManager cgs;
  ModuleAnalysisManager modules;
  PassBuilder builder(machine.get());
  builder.registerModuleAnalyses(modules);
  builder.registerCGSCCAnalyses(cgs);
  builder.registerFunctionAnalyses(functions);
  builder.registerLoopAnalyses(loops);
  builder.crossRegisterProxies(loops, functions, cgs, modules);
  FunctionPassManager stages;
  if (auto e = builder.parsePassPipeline(
          stages, "simplifycfg,early-cse,instcombine,loop-simplify,lcssa,"
                  "loop(loop-rotate),loop-mssa(licm),loop(indvars),simplifycfg,instcombine"))
    throw std::runtime_error(toString(std::move(e)));
  for (auto &f : m)
    if (!f.isDeclaration() && !f.hasOptNone() && !functions.getResult<LoopAnalysis>(f).empty())
      stages.run(f, functions);
}

// Run V or U without implicitly repeating preparation when moving O2.
void oneLoopStage(Module &m, const char *id) {
  auto machine = targetFor(m);
  LoopAnalysisManager loops;
  FunctionAnalysisManager functions;
  CGSCCAnalysisManager cgs;
  ModuleAnalysisManager modules;
  PassBuilder builder(machine.get());
  builder.registerModuleAnalyses(modules);
  builder.registerCGSCCAnalyses(cgs);
  builder.registerFunctionAnalyses(functions);
  builder.registerLoopAnalyses(loops);
  builder.crossRegisterProxies(loops, functions, cgs, modules);
  Change change{id, instructions(m), 0, 0};
  runLoopStage(m, builder, functions, change, false);
}
} // namespace

int main(int argc, char **argv) try {
  if (argc != 3 && argc != 4)
    throw std::runtime_error("Usage: emit source.cpp directory [no-pre]");
  Options opts;
  opts.input = fs::absolute(argv[1]);
  opts.out = fs::absolute(argv[2]);
  opts.cxx = true;
  fs::create_directories(opts.out);
  if (argc == 4) {
    if (StringRef(argv[3]) != "no-pre")
      throw std::runtime_error("Unknown experiment");
    const char *flags[] = {"emit", "-enable-load-pre=false"};
    cl::ParseCommandLineOptions(2, flags);
  }
  LLVMContext ctx;
  auto source = prepare(opts, ctx);
  auto emit = [&](const char *name, StringRef order) {
    auto m = CloneModule(*source);
    std::vector<Change> stats;
    for (char step : order) {
      switch (step) {
      case 'O':
        standard(*m);
        break;
      case 'A':
        custom(*m, "all", stats);
        break;
      case 'S':
        custom(*m, "five", stats);
        custom(*m, "strength-reduction", stats);
        break;
      case 'P':
        prepareOnly(*m);
        break;
      case 'V':
        oneLoopStage(*m, "vectorize");
        break;
      case 'U':
        oneLoopStage(*m, "unroll");
        break;
      default:
        throw std::runtime_error("Unknown stage");
      }
      verify(*m);
    }
    auto file = opts.out / (std::string(name) + ".ll");
    save(file, ir(*m));
    build(opts, file);
    std::cout << name << " " << order.str() << " " << instructions(*m) << "\n";
  };
  if (argc == 4) {
    emit("no-pre", "O");
    return 0;
  }
  emit("o2", "O");
  emit("v11", "AO");
  emit("reverse", "OA");
  emit("scalar", "SO");
  emit("split", "SOPVU");
  emit("late-vector", "SPOVU");
  emit("late-unroll", "SPVOU");
  emit("unroll-first", "SPUVO");
  emit("prep-only", "SPO");
  emit("no-unroll", "SPVO");
  emit("no-vector", "SPUO");
  return 0;
} catch (const std::exception &e) {
  std::cerr << e.what() << '\n';
  return 1;
}

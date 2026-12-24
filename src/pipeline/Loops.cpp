#include "Loops.h"
#include "optimizer/Native.h"
#include <llvm/ADT/ScopeExit.h>
#include <llvm/Analysis/LoopInfo.h>
#include <llvm/IR/DiagnosticInfo.h>
#include <llvm/MC/TargetRegistry.h>
#include <llvm/Support/TargetSelect.h>
#include <llvm/TargetParser/Host.h>
#include <llvm/Transforms/Scalar/LoopUnrollPass.h>
#include <llvm/Transforms/Vectorize/LoopVectorize.h>
#include <stdexcept>

using namespace llvm;
namespace opt {
std::unique_ptr<TargetMachine> targetFor(const Module &m, bool native) {
  static const bool failed = InitializeNativeTarget();
  if (failed)
    throw std::runtime_error("Could not initialize native LLVM target");
  auto triple = m.getTargetTriple();
  if (triple.str().empty())
    triple = Triple(sys::getDefaultTargetTriple());
  std::string reason;
  auto *target = TargetRegistry::lookupTarget(triple, reason);
  // Keep foreign IR analyzable without applying host-specific cost assumptions.
  if (!target)
    return nullptr;
  return std::unique_ptr<TargetMachine>(
      target->createTargetMachine(triple, native ? sys::getHostCPUName() : StringRef("generic"),
                                  "", TargetOptions(), Reloc::PIC_));
}

namespace {
// Count successful transformations, not attempts, metadata changes, or cleanup.
class LoopRemarks final : public DiagnosticHandler {
  Change &change;

public:
  explicit LoopRemarks(Change &c) : change(c) {}
  bool isPassedOptRemarkEnabled(StringRef pass) const override {
    return pass == "loop-vectorize" || pass == "loop-unroll";
  }
  bool isAnyRemarkEnabled() const override { return true; }
  bool handleDiagnostics(const DiagnosticInfo &di) override {
    auto *remark = dyn_cast<OptimizationRemark>(&di);
    if (!remark || !isPassedOptRemarkEnabled(remark->getPassName()))
      return false;
    auto name = remark->getRemarkName();
    if (name == "Vectorized" || name == "FullyUnrolled" || name == "PartialUnrolled" ||
        name == "Unrolled" || name == "RuntimeUnrolled") {
      ++change.rewrites;
      change.remarks.push_back(remark->getFunction().getName().str() + ": " + remark->getMsg());
    }
    return true;
  }
};

void append(PassBuilder &builder, FunctionPassManager &passes, StringRef pipeline) {
  if (auto error = builder.parsePassPipeline(passes, pipeline))
    throw std::runtime_error(toString(std::move(error)));
}
} // namespace

void runLoopStage(Module &m, PassBuilder &builder, FunctionAnalysisManager &am, Change &change,
                  bool prepareLoops, bool tune) {
  FunctionPassManager stages;
  if (prepareLoops) {
    // Rotation and induction-variable normalization expose counted loops.
    // MemorySSA LICM also exposes invariant base addresses to alias analysis.
    // Newly tiled address expressions can need more than one combining iteration.
    append(builder, stages,
           "simplifycfg,early-cse,instcombine<max-iterations=4>,loop-simplify,lcssa,"
           "loop(loop-rotate),loop-mssa(licm),loop(indvars),"
           "simplifycfg,instcombine<max-iterations=4>");
  }
  if (change.pass == "vectorize") {
    if (tune)
      stages.addPass(InterleavePass(change));
    // Let LLVM prove dependence safety, select a width and emit tail handling.
    stages.addPass(LoopVectorizePass());
  } else {
    LoopUnrollOptions opts;
    opts.setOptLevel(2).setPartial(true).setRuntime(false).setFullUnrollMaxCount(32);
    stages.addPass(LoopUnrollPass(opts));
    append(builder, stages, "instcombine<max-iterations=4>,simplifycfg");
  }
  auto &ctx = m.getContext();
  auto saved = ctx.getDiagnosticHandler();
  scope_exit restore([&] { ctx.setDiagnosticHandler(std::move(saved)); });
  ctx.setDiagnosticHandler(std::make_unique<LoopRemarks>(change), true);
  for (auto &f : m)
    if (!f.isDeclaration() && !f.hasOptNone() && !am.getResult<LoopAnalysis>(f).empty())
      stages.run(f, am);
  verify(m);
  change.after = instructions(m);
}
} // namespace opt

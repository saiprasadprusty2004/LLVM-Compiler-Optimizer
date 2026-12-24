#pragma once
#include "optimizer/Optimizer.h"
#include <llvm/IR/PassManager.h>

namespace opt {
class InterleavePass : public llvm::PassInfoMixin<InterleavePass> {
  Change &change;

public:
  explicit InterleavePass(Change &c) : change(c) {}
  llvm::PreservedAnalyses run(llvm::Function &, llvm::FunctionAnalysisManager &);
};
void nativeStages(llvm::Module &, llvm::FunctionAnalysisManager &, const std::string &,
                  bool singleThread, std::vector<Change> &);
} // namespace opt

#pragma once
#include "optimizer/Optimizer.h"
#include <llvm/Passes/PassBuilder.h>
#include <llvm/Target/TargetMachine.h>

namespace opt {
std::unique_ptr<llvm::TargetMachine> targetFor(const llvm::Module &, bool native = false);
void runLoopStage(llvm::Module &, llvm::PassBuilder &, llvm::FunctionAnalysisManager &,
                  Change &, bool prepareLoops, bool tune = false);
} // namespace opt

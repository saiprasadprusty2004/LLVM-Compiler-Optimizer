#pragma once
#include <llvm/IR/PassManager.h>

namespace opt {
using Transform = unsigned (*)(llvm::Function &, llvm::FunctionAnalysisManager &);
unsigned fold(llvm::Function &, llvm::FunctionAnalysisManager &);
unsigned simplify(llvm::Function &, llvm::FunctionAnalysisManager &);
unsigned sccp(llvm::Function &, llvm::FunctionAnalysisManager &);
unsigned licm(llvm::Function &, llvm::FunctionAnalysisManager &);
unsigned eliminate(llvm::Function &, llvm::FunctionAnalysisManager &);
unsigned reduceStrength(llvm::Function &, llvm::FunctionAnalysisManager &);
unsigned tile(llvm::Function &, llvm::FunctionAnalysisManager &);
} // namespace opt

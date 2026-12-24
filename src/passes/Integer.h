#pragma once
#include <llvm/IR/Constants.h>
#include <llvm/IR/Instructions.h>

namespace opt {
// Keep flags such as nsw/nuw out of the wrapping arithmetic rules.
inline bool plain(const llvm::Instruction &i) {
  using I = llvm::Instruction;
  return i.getType()->isIntegerTy() &&
         (i.getOpcode() == I::Add || i.getOpcode() == I::Sub || i.getOpcode() == I::Mul) &&
         !i.hasNoSignedWrap() && !i.hasNoUnsignedWrap();
}

inline llvm::ConstantInt *evaluate(const llvm::Instruction &i, llvm::ConstantInt *a,
                                   llvm::ConstantInt *b) {
  if (!a || !b || !plain(i))
    return nullptr;
  auto &x = a->getValue();
  auto &y = b->getValue();
  using I = llvm::Instruction;
  return llvm::ConstantInt::get(i.getContext(), i.getOpcode() == I::Add   ? x + y
                                                : i.getOpcode() == I::Sub ? x - y
                                                                          : x * y);
}
} // namespace opt

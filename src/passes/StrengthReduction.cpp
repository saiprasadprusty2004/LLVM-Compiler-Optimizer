#include "Integer.h"
#include "optimizer/Passes.h"
#include <llvm/IR/IRBuilder.h>

using namespace llvm;

unsigned opt::reduceStrength(Function &f, FunctionAnalysisManager &) {
  unsigned count = 0;
  for (auto &block : f) {
    for (auto &i : make_early_inc_range(block)) {
      auto op = i.getOpcode();
      if (!i.getType()->isIntegerTy() ||
          (op != Instruction::Mul && op != Instruction::UDiv && op != Instruction::URem))
        continue;
      // Preserve overflow and exactness promises by leaving flagged operations alone.
      if ((op == Instruction::Mul && !plain(i)) || (op == Instruction::UDiv && i.isExact()))
        continue;
      Value *value = i.getOperand(0);
      auto *k = dyn_cast<ConstantInt>(i.getOperand(1));
      if (!k && op == Instruction::Mul) {
        k = dyn_cast<ConstantInt>(value);
        value = i.getOperand(1);
      }
      if (!k || k->isOne() || !k->getValue().isPowerOf2())
        continue;
      // The APInt width determines the shift bound even for nonstandard widths.
      IRBuilder<> b(&i);
      auto shift = k->getValue().logBase2();
      Value *result = op == Instruction::Mul    ? b.CreateShl(value, shift)
                      : op == Instruction::UDiv ? b.CreateLShr(value, shift)
                                                : b.CreateAnd(value, k->getValue() - 1);
      if (auto *inst = dyn_cast<Instruction>(result))
        inst->takeName(&i);
      i.replaceAllUsesWith(result);
      i.eraseFromParent();
      ++count;
    }
  }
  return count;
}

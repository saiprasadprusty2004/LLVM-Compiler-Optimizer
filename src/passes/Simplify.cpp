#include "Integer.h"
#include "optimizer/Passes.h"

using namespace llvm;
unsigned opt::simplify(Function &f, FunctionAnalysisManager &) {
  unsigned count = 0;
  for (auto &block : f) {
    for (auto &i : make_early_inc_range(block)) {
      if (!plain(i))
        continue;
      // Only identity operands. Do not discard an arbitrary operand of x * 0.
      auto identity = [&](Value *v) {
        auto *k = dyn_cast<ConstantInt>(v);
        return k && (i.getOpcode() == Instruction::Mul ? k->isOne() : k->isZero());
      };
      Value *replacement = nullptr;
      if (identity(i.getOperand(1)))
        replacement = i.getOperand(0);
      else if (i.isCommutative() && identity(i.getOperand(0)))
        replacement = i.getOperand(1);
      if (!replacement)
        continue;
      i.replaceAllUsesWith(replacement);
      i.eraseFromParent();
      ++count;
    }
  }
  return count;
}

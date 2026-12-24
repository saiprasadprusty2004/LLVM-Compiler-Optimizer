#include "Integer.h"
#include "optimizer/Passes.h"

using namespace llvm;
unsigned opt::fold(Function &f, FunctionAnalysisManager &) {
  unsigned count = 0;
  for (auto &block : f) {
    for (auto &i : make_early_inc_range(block)) {
      if (!plain(i))
        continue;
      if (auto *c = evaluate(i, dyn_cast<ConstantInt>(i.getOperand(0)),
                             dyn_cast<ConstantInt>(i.getOperand(1)))) {
        i.replaceAllUsesWith(c);
        i.eraseFromParent();
        ++count;
      }
    }
  }
  return count;
}

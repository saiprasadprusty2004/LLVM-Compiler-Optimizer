#include "optimizer/Passes.h"
#include <llvm/IR/InstIterator.h>
#include <llvm/IR/Instructions.h>
#include <llvm/Transforms/Utils/Local.h>

using namespace llvm;
unsigned opt::eliminate(Function &f, FunctionAnalysisManager &) {
  // Queue a producer once its last use disappears. Never remove a call or
  // memory access, even when LLVM can infer that its result isn't needed.
  SmallVector<Instruction *, 32> dead;
  auto enqueue = [&](Instruction *i) {
    if (i && i->getType()->isIntegerTy() && !isa<CallBase>(i) && !i->mayReadOrWriteMemory() &&
        isInstructionTriviallyDead(i))
      dead.push_back(i);
  };
  for (auto &i : instructions(f))
    enqueue(&i);
  unsigned count = 0;
  while (!dead.empty()) {
    auto *i = dead.pop_back_val();
    for (auto &u : i->operands()) {
      auto *producer = dyn_cast<Instruction>(u.get());
      u.set(nullptr);
      enqueue(producer);
    }
    i->eraseFromParent();
    ++count;
  }
  return count;
}

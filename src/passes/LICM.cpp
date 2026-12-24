#include "Integer.h"
#include "optimizer/Passes.h"
#include <llvm/Analysis/LoopInfo.h>
#include <llvm/IR/Dominators.h>

using namespace llvm;
unsigned opt::licm(Function &f, FunctionAnalysisManager &am) {
  auto &loops = am.getResult<LoopAnalysis>(f);
  auto &dom = am.getResult<DominatorTreeAnalysis>(f);
  unsigned count = 0;
  // Process inner loops first. Only wrapping add/sub/mul are speculated:
  // moving these cannot introduce a trap on a zero-trip path.
  auto visit = [&](auto &&self, Loop *loop) -> void {
    for (auto *inner : loop->getSubLoops())
      self(self, inner);
    auto *pre = loop->getLoopPreheader();
    if (!pre || !dom.isReachableFromEntry(pre))
      return;
    auto *end = pre->getTerminator();
    bool changed;
    do {
      changed = false;
      for (auto *block : loop->blocks()) {
        if (loops.getLoopFor(block) != loop)
          continue;
        for (auto &i : make_early_inc_range(*block)) {
          if (!plain(i) || !loop->hasLoopInvariantOperands(&i))
            continue;
          if (!dom.dominates(i.getOperand(0), end) || !dom.dominates(i.getOperand(1), end))
            continue;
          i.moveBefore(*pre, end->getIterator());
          changed = true;
          ++count;
        }
      }
    } while (changed);
  };
  for (auto *loop : loops)
    visit(visit, loop);
  return count;
}

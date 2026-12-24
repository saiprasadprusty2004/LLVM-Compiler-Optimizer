#include "Integer.h"
#include "optimizer/Passes.h"
#include <llvm/ADT/SmallPtrSet.h>
#include <llvm/IR/CFG.h>
#include <llvm/IR/InstIterator.h>
#include <llvm/Transforms/Utils/Local.h>
#include <set>

using namespace llvm;
namespace {
// Unknown means "waiting for a definition", not "any runtime value".
struct Fact {
  enum State { Unknown, Known, Varying } state = Unknown;
  ConstantInt *number = nullptr;
  bool merge(Fact other) {
    if (other.state == Unknown || state == Varying)
      return false;
    if (state == Known && other.number == number)
      return false;
    *this = state == Unknown ? other : Fact{Varying};
    return true;
  }
};

class Solver {
  DenseMap<Value *, Fact> facts;
  SmallPtrSet<BasicBlock *, 16> live;
  std::set<std::pair<BasicBlock *, BasicBlock *>> edges;
  SmallVector<Instruction *, 64> work;

  Fact get(Value *v) const {
    if (auto *c = dyn_cast<ConstantInt>(v))
      return {Fact::Known, c};
    if (isa<Instruction>(v))
      return facts.lookup(v);
    // Arguments, undef, poison and unfamiliar constants are never guessed.
    return {Fact::Varying};
  }

  void reach(BasicBlock *from, BasicBlock *to) {
    if (!edges.emplace(from, to).second)
      return;
    if (live.insert(to).second) {
      for (auto &i : *to)
        work.push_back(&i);
    } else {
      for (auto &phi : to->phis())
        work.push_back(&phi);
    }
  }

  Fact infer(Instruction *i) const {
    if (auto *phi = dyn_cast<PHINode>(i)) {
      Fact result;
      for (unsigned j = 0; j < phi->getNumIncomingValues(); ++j)
        if (edges.count({phi->getIncomingBlock(j), phi->getParent()}))
          result.merge(get(phi->getIncomingValue(j)));
      return result;
    }
    auto *cmp = dyn_cast<ICmpInst>(i);
    if (cmp && cmp->hasSameSign())
      return {Fact::Varying};
    if (!opt::plain(*i) && !cmp)
      return {Fact::Varying};
    if (!i->getOperand(0)->getType()->isIntegerTy())
      return {Fact::Varying};
    Fact a = get(i->getOperand(0)), b = get(i->getOperand(1));
    if (a.state == Fact::Varying || b.state == Fact::Varying)
      return {Fact::Varying};
    if (!a.number || !b.number)
      return {};
    if (cmp) {
      bool r =
          ICmpInst::compare(a.number->getValue(), b.number->getValue(), cmp->getPredicate());
      return {Fact::Known, ConstantInt::getBool(i->getContext(), r)};
    }
    return {Fact::Known, opt::evaluate(*i, a.number, b.number)};
  }

public:
  unsigned run(Function &f) {
    reach(nullptr, &f.getEntryBlock());
    while (!work.empty()) {
      auto *i = work.pop_back_val();
      if (i->isTerminator()) {
        if (auto *branch = dyn_cast<CondBrInst>(i)) {
          auto cond = get(branch->getCondition());
          if (cond.state == Fact::Unknown)
            continue;
          if (cond.number) {
            reach(i->getParent(), i->getSuccessor(cond.number->isZero() ? 1 : 0));
            continue;
          }
        }
        for (auto *next : successors(i->getParent()))
          reach(i->getParent(), next);
      }
      if (!i->getType()->isIntegerTy())
        continue;
      if (facts[i].merge(infer(i))) {
        for (auto *u : i->users())
          if (auto *user = dyn_cast<Instruction>(u); user && live.contains(user->getParent()))
            work.push_back(user);
      }
    }
    // Mutate only after convergence. A loop backedge can invalidate an
    // earlier constant by adding a second incoming value to a phi.
    unsigned count = 0;
    for (auto &block : f) {
      if (!live.contains(&block))
        continue;
      for (auto &i : make_early_inc_range(block)) {
        if (auto *c = facts.lookup(&i).number) {
          i.replaceAllUsesWith(c);
          i.eraseFromParent();
          ++count;
        }
      }
    }
    bool pruned = false;
    for (auto &block : f) {
      auto *term = block.getTerminator();
      if (auto *branch = dyn_cast<CondBrInst>(term); branch &&
                                                     isa<ConstantInt>(branch->getCondition()) &&
                                                     ConstantFoldTerminator(&block)) {
        ++count;
        pruned = true;
      }
    }
    if (pruned)
      removeUnreachableBlocks(f);
    return count;
  }
};
} // namespace

unsigned opt::sccp(Function &f, FunctionAnalysisManager &) { return Solver().run(f); }

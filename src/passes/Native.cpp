#include "optimizer/Native.h"
#include <llvm/ADT/SmallPtrSet.h>
#include <llvm/Analysis/LoopInfo.h>
#include <llvm/Analysis/ScalarEvolutionExpressions.h>
#include <llvm/Analysis/TargetTransformInfo.h>
#include <llvm/Analysis/ValueTracking.h>
#include <llvm/IR/IRBuilder.h>
#include <llvm/IR/IntrinsicInst.h>
#include <llvm/IR/Module.h>
#include <llvm/TargetParser/Host.h>

using namespace llvm;
namespace opt {
namespace {
bool eligible(Function &f, FunctionAnalysisManager &am) {
  if (f.isDeclaration() || f.hasOptNone() || f.hasOptSize() || f.hasMinSize() ||
      f.hasFnAttribute(Attribute::Cold) || f.hasFnAttribute(Attribute::SanitizeAddress) ||
      f.hasFnAttribute(Attribute::SanitizeMemory) ||
      f.hasFnAttribute(Attribute::SanitizeThread) ||
      f.getParent()->getTargetTriple().getArch() != Triple::x86_64 ||
      f.getDataLayout().getIndexSizeInBits(0) != 64)
    return false;
  static const bool avx2 = sys::getHostCPUFeatures().lookup("avx2");
  if (!avx2)
    return false;
  // Respect function-specific target restrictions, including a local -avx2.
  if (f.hasFnAttribute("target-features")) {
    auto features = f.getFnAttribute("target-features").getValueAsString();
    if (features.contains("-avx2") || features.contains("-avx,") || features.ends_with("-avx"))
      return false;
  }
  auto &tti = am.getResult<TargetIRAnalysis>(f);
  return tti.getRegisterBitWidth(TargetTransformInfo::RGK_FixedWidthVector)
             .getKnownMinValue() >= 256;
}

bool smallLoop(Loop *loop, ScalarEvolution &se, unsigned minimum) {
  unsigned bound = se.getSmallConstantMaxTripCount(loop);
  return (bound && bound < minimum) || findOptionMDForLoop(loop, "llvm.loop.disable_nonforced");
}

// The long, two-row map must use separate buffers at every iteration. Accept
// distinct local arrays or their simultaneous exchange on an outer backedge.
bool separateRows(Value *a, Value *b) {
  if (auto *p = dyn_cast<PHINode>(a)) {
    auto *q = dyn_cast<PHINode>(b);
    if (!q || p == q || p->getParent() != q->getParent() || p->getNumIncomingValues() != 2 ||
        q->getNumIncomingValues() != 2 || p->getIncomingBlock(0) == p->getIncomingBlock(1))
      return false;
    unsigned back = p->getIncomingValue(0) == q ? 0 : 1;
    if (p->getIncomingValue(back) != q ||
        q->getIncomingValueForBlock(p->getIncomingBlock(back)) != p)
      return false;
    a = p->getIncomingValue(1 - back);
    b = q->getIncomingValueForBlock(p->getIncomingBlock(1 - back));
  }
  auto *x = dyn_cast<GlobalVariable>(a), *y = dyn_cast<GlobalVariable>(b);
  if (!x || !y || x == y || !x->hasLocalLinkage() || !y->hasLocalLinkage() ||
      x->getValueType() != y->getValueType())
    return false;
  auto *ty = dyn_cast<ArrayType>(x->getValueType());
  return ty && ty->getElementType()->isIntegerTy(32) && ty->getNumElements() >= 1024;
}

bool streamingMax(Loop *loop, ScalarEvolution &se) {
  auto *bb = loop->getHeader();
  if (loop->getNumBlocks() != 1 || !loop->getLoopPreheader() || bb->size() > 24 ||
      !loop->getLoopLatch() || loop->isAnnotatedParallel())
    return false;
  // Preserve user loop directives and do not retune vector or residual loops.
  if (auto *id = loop->getLoopID())
    for (unsigned i = 1; i < id->getNumOperands(); ++i) {
      auto *md = dyn_cast_or_null<MDNode>(id->getOperand(i).get());
      auto *tag = md && md->getNumOperands()
                      ? dyn_cast_or_null<MDString>(md->getOperand(0).get())
                      : nullptr;
      if (!tag || tag->getString() != "llvm.loop.mustprogress")
        return false;
    }
  auto *count = se.getBackedgeTakenCount(loop);
  if (isa<SCEVCouldNotCompute>(count) || !count->getType()->isIntegerTy() ||
      se.getUnsignedRangeMin(count).getLimitedValue() < 1023)
    return false;
  auto consecutive = [&](Value *ptr) {
    if (ptr->getType()->getPointerAddressSpace() != 0)
      return false;
    auto *ar = dyn_cast<SCEVAddRecExpr>(se.getSCEV(ptr));
    if (!ar || ar->getLoop() != loop || !ar->isAffine())
      return false;
    auto *step = dyn_cast<SCEVConstant>(ar->getStepRecurrence(se));
    return step && step->getAPInt() == 4;
  };
  StoreInst *store = nullptr;
  unsigned loads = 0;
  for (auto &inst : *bb) {
    if (auto *ld = dyn_cast<LoadInst>(&inst)) {
      if (!ld->isSimple() || !ld->getType()->isIntegerTy(32) ||
          !consecutive(ld->getPointerOperand()))
        return false;
      ++loads;
    } else if (auto *st = dyn_cast<StoreInst>(&inst)) {
      if (store || !st->isSimple() || !consecutive(st->getPointerOperand()))
        return false;
      store = st;
    } else if (auto *call = dyn_cast<CallBase>(&inst)) {
      if (call->getIntrinsicID() != Intrinsic::smax || call->hasOperandBundles())
        return false;
    } else if (inst.mayReadOrWriteMemory() || inst.getType()->isVectorTy())
      return false;
  }
  if (!store || loads != 2)
    return false;
  auto *max = dyn_cast<IntrinsicInst>(store->getValueOperand());
  if (!max || max->getIntrinsicID() != Intrinsic::smax || !max->getType()->isIntegerTy(32))
    return false;
  for (unsigned side : {0u, 1u}) {
    auto *plain = dyn_cast<LoadInst>(max->getArgOperand(side));
    auto *add = dyn_cast<BinaryOperator>(max->getArgOperand(1 - side));
    if (!plain || !add || add->getOpcode() != Instruction::Add || !loop->contains(plain))
      continue;
    for (unsigned n : {0u, 1u}) {
      auto *other = dyn_cast<LoadInst>(add->getOperand(n));
      if (!other || other == plain || !loop->contains(other) ||
          !loop->isLoopInvariant(add->getOperand(1 - n)))
        continue;
      auto *src = getUnderlyingObject(plain->getPointerOperand());
      if (getUnderlyingObject(other->getPointerOperand()) == src &&
          separateRows(src, getUnderlyingObject(store->getPointerOperand())))
        return true;
    }
  }
  return false;
}

ShuffleVectorInst *shift(Value *v) {
  auto *s = dyn_cast<ShuffleVectorInst>(v);
  if (!s ||
      s->getOperand(0)->getType() !=
          FixedVectorType::get(Type::getInt32Ty(v->getContext()), 8) ||
      s->getShuffleMask().size() != 8)
    return nullptr;
  for (unsigned i = 0; i < 8; ++i)
    if (s->getMaskValue(i) != int(i + 7))
      return nullptr;
  return s;
}

bool simpleVector(Value *v) {
  auto *ld = dyn_cast<LoadInst>(v);
  return ld && ld->isSimple();
}

// A previous center shift ends in lane 6 of its right-hand operand. This
// identity supplies the missing lane for a two-element shift without a reload.
bool sameLane(Value *previousCenter, Value *previousRight) {
  auto *s = shift(previousCenter);
  return s && s->getOperand(1) == previousRight && simpleVector(previousRight);
}

struct Pair {
  ShuffleVectorInst *left, *center;
  PHINode *seed;
  BasicBlock *entry;
};

unsigned share(Function &f, FunctionAnalysisManager &am) {
  auto &li = am.getResult<LoopAnalysis>(f);
  auto &se = am.getResult<ScalarEvolutionAnalysis>(f);
  SmallVector<Pair> plans;
  SmallPtrSet<Instruction *, 16> taken;
  for (auto *loop : li.getLoopsInPreorder()) {
    if (!loop->isInnermost() || smallLoop(loop, se, 8))
      continue;
    for (auto *bb : loop->blocks())
      for (auto &inst : *bb) {
        auto *left = shift(&inst);
        auto *center = left ? shift(left->getOperand(1)) : nullptr;
        if (!center || center->getParent() != bb || !simpleVector(center->getOperand(1)) ||
            center->hasOneUse() || taken.contains(left) || taken.contains(center))
          continue;
        auto *prev = center->getOperand(0);
        auto *q = dyn_cast<PHINode>(left->getOperand(0));
        BasicBlock *entry = nullptr;
        if (q) {
          auto *p = dyn_cast<PHINode>(prev);
          entry = loop->getLoopPreheader();
          auto *latch = loop->getLoopLatch();
          if (!p || p == q || !entry || !latch || !isa<UncondBrInst>(entry->getTerminator()) ||
              p->getParent() != loop->getHeader() || q->getParent() != p->getParent() ||
              !p->hasOneUse() || !q->hasOneUse() || p->getNumIncomingValues() != 2 ||
              q->getNumIncomingValues() != 2 ||
              !sameLane(q->getIncomingValueForBlock(latch), p->getIncomingValueForBlock(latch)))
            continue;
        } else if (!sameLane(left->getOperand(0), prev))
          continue;
        taken.insert(center);
        taken.insert(left);
        plans.push_back({left, center, q, entry});
      }
  }
  // Collect all matches first. The unrolled half of a loop may still refer
  // to the first center when checking the recurrence.
  for (auto [left, center, q, entry] : plans) {
    auto *prev = center->getOperand(0);
    auto *cur = center->getOperand(1);
    if (q) {
      auto *p = cast<PHINode>(prev);
      IRBuilder<> init(entry->getTerminator());
      auto *v = init.CreateExtractElement(q->getIncomingValueForBlock(entry), init.getInt32(7));
      auto *packed =
          init.CreateInsertElement(p->getIncomingValueForBlock(entry), v, init.getInt32(6));
      p->setIncomingValueForBlock(entry, packed);
    }
    IRBuilder<> ir(center);
    auto *cross = ir.CreateShuffleVector(prev, cur, {4, 5, 6, 7, 8, 9, 10, 11}, "shared.lanes");
    auto *mid =
        ir.CreateShuffleVector(cross, cur, {3, 8, 9, 10, 7, 12, 13, 14}, "shared.center");
    auto *lo = ir.CreateShuffleVector(cross, cur, {2, 3, 8, 9, 6, 7, 12, 13}, "shared.left");
    left->replaceAllUsesWith(lo);
    center->replaceAllUsesWith(mid);
    left->eraseFromParent();
    center->eraseFromParent();
    if (q)
      q->eraseFromParent();
  }
  return plans.size();
}

// No casts, escaping addresses, lifetimes, or volatile/atomic accesses.
// A mutable, non-TLS global also requires the caller's single-thread contract.
bool localAccess(GlobalVariable &g, Function &f, bool singleThread) {
  if (!g.hasLocalLinkage() || g.getAddressSpace() != 0 || !g.hasInitializer() ||
      g.isExternallyInitialized() || g.hasSection() || g.hasComdat() ||
      (!singleThread && !g.isConstant() && !g.isThreadLocal()))
    return false;
  SmallVector<Value *> work{&g};
  SmallPtrSet<Value *, 32> seen;
  while (!work.empty()) {
    auto *p = work.pop_back_val();
    if (!seen.insert(p).second)
      continue;
    for (auto *user : p->users()) {
      auto *inst = dyn_cast<Instruction>(user);
      if (!inst || inst->getFunction() != &f)
        return false;
      if (auto *ld = dyn_cast<LoadInst>(inst)) {
        if (!ld->isSimple())
          return false;
      } else if (auto *st = dyn_cast<StoreInst>(inst)) {
        if (!st->isSimple() || st->getValueOperand() == p || g.isConstant())
          return false;
      } else if (isa<GetElementPtrInst>(inst))
        work.push_back(inst);
      else
        return false;
    }
  }
  return true;
}

bool prefetchLoop(Loop *loop, Function &f, unsigned line, bool singleThread, Change &change) {
  auto *head = loop->getHeader();
  auto *iv = loop->getCanonicalInductionVariable();
  if (!iv || !iv->getType()->isIntegerTy(64) || !loop->getLoopPreheader())
    return false;
  unsigned work = 0;
  for (auto *bb : loop->blocks()) {
    work += bb->size();
    for (auto &inst : *bb) {
      if (auto *call = dyn_cast<CallBase>(&inst)) {
        if (call->getIntrinsicID() != Intrinsic::assume)
          return false;
      }
      if (inst.isAtomic())
        return false;
    }
  }
  if (work < 12 || work > 256)
    return false;
  auto &dl = f.getDataLayout();
  for (auto &inst : *head) {
    auto *addr = dyn_cast<GetElementPtrInst>(&inst);
    if (!addr || addr->getNumIndices() != 1)
      continue;
    auto *table = dyn_cast<GlobalVariable>(addr->getPointerOperand());
    auto *ext = dyn_cast<ZExtInst>(addr->getOperand(1));
    if (!table || !ext || !ext->getType()->isIntegerTy(64))
      continue;
    auto *ld = dyn_cast<LoadInst>(ext->getOperand(0));
    if (!ld || !ld->isSimple() || ld->getParent() != head || !ld->getType()->isIntegerTy(32))
      continue;
    auto *source = dyn_cast<GetElementPtrInst>(ld->getPointerOperand());
    if (!source || source->getNumIndices() != 1 || source->getOperand(1) != iv)
      continue;
    auto *q = dyn_cast<GlobalVariable>(source->getPointerOperand());
    if (!q || q == table || !localAccess(*q, f, singleThread) ||
        !localAccess(*table, f, singleThread))
      continue;
    auto *queue = dyn_cast<ArrayType>(q->getValueType());
    auto *rows = dyn_cast<ArrayType>(table->getValueType());
    if (!queue || !rows || !queue->getElementType()->isIntegerTy(32) ||
        !isPowerOf2_64(queue->getNumElements()) || !isPowerOf2_64(rows->getNumElements()) ||
        queue->getNumElements() < 1024 || queue->getNumElements() > (1ULL << 32) ||
        rows->getNumElements() > (1ULL << 32) ||
        source->getSourceElementType()->isScalableTy() ||
        addr->getSourceElementType()->isScalableTy() ||
        dl.getTypeAllocSize(source->getSourceElementType()) != 4)
      continue;
    auto *row = dyn_cast<ArrayType>(rows->getElementType());
    if (!row || !row->getElementType()->isIntegerTy(32))
      continue;
    uint64_t stride = dl.getTypeAllocSize(row);
    if (stride < 8 || stride > line ||
        stride != dl.getTypeAllocSize(addr->getSourceElementType()) ||
        rows->getNumElements() * stride < 256 * 1024)
      continue;
    if (!llvm::any_of(addr->users(), [&](User *u) {
          auto *use = dyn_cast<LoadInst>(u);
          return use && use->getParent() == head && use->isSimple();
        }))
      continue;
    // Bound both speculative addresses even at the end of the queue. A
    // not-yet-written element can influence only a non-faulting hint.
    unsigned ahead = work < 48 ? 8 : work <= 160 ? 4 : 2;
    IRBuilder<> ir(addr);
    auto *next = ir.CreateAdd(iv, ir.getInt64(ahead));
    next = ir.CreateAnd(next, ir.getInt64(queue->getNumElements() - 1));
    auto *p = ir.CreateGEP(ir.getInt32Ty(), q, next);
    auto *future = ir.CreateFreeze(ir.CreateAlignedLoad(ir.getInt32Ty(), p, Align(1)));
    auto *index = ir.CreateAnd(ir.CreateZExt(future, ir.getInt64Ty()),
                               ir.getInt64(rows->getNumElements() - 1));
    auto *first = ir.CreateGEP(row, table, index);
    auto hint = [&](Value *ptr) {
      ir.CreateIntrinsic(Intrinsic::prefetch, {ptr->getType()},
                         {ptr, ir.getInt32(0), ir.getInt32(3), ir.getInt32(1)});
    };
    hint(first);
    bool crosses = line % stride || table->getAlign().valueOrOne().value() < stride;
    if (crosses)
      hint(ir.CreateGEP(ir.getInt8Ty(), first, ir.getInt64(stride - 1)));
    change.remarks.push_back(f.getName().str() + ": prefetch " + std::to_string(ahead) +
                             " queue entries ahead, " +
                             (crosses ? "both row ends" : "one cache line"));
    return true;
  }
  return false;
}

unsigned prefetch(Function &f, FunctionAnalysisManager &am, bool singleThread, Change &change) {
  auto line = am.getResult<TargetIRAnalysis>(f).getCacheLineSize();
  // Some x86 target machines leave this cost-model field unspecified.
  // This is only a profitability estimate; bounds never depend on line size.
  if (!line)
    line = 64;
  if (!isPowerOf2_32(line))
    return 0;
  auto &li = am.getResult<LoopAnalysis>(f);
  auto &se = am.getResult<ScalarEvolutionAnalysis>(f);
  SmallVector<Loop *> candidates;
  for (auto *loop : li.getLoopsInPreorder())
    if (loop->isInnermost() && !smallLoop(loop, se, 128))
      candidates.push_back(loop);
  unsigned n = 0;
  for (auto *loop : candidates)
    n += prefetchLoop(loop, f, line, singleThread, change);
  return n;
}
} // namespace

PreservedAnalyses InterleavePass::run(Function &f, FunctionAnalysisManager &am) {
  if (!eligible(f, am))
    return PreservedAnalyses::all();
  auto &tti = am.getResult<TargetIRAnalysis>(f);
  if (tti.getNumberOfRegisters(tti.getRegisterClassForType(true)) < 16)
    return PreservedAnalyses::all();
  auto &se = am.getResult<ScalarEvolutionAnalysis>(f);
  auto &li = am.getResult<LoopAnalysis>(f);
  unsigned n = 0;
  for (auto *loop : li.getLoopsInPreorder()) {
    if (!streamingMax(loop, se))
      continue;
    auto &ctx = f.getContext();
    auto *attr =
        MDNode::get(ctx, {MDString::get(ctx, "llvm.loop.interleave.count"),
                          ConstantAsMetadata::get(ConstantInt::get(Type::getInt32Ty(ctx), 8))});
    loop->setLoopID(makePostTransformationMetadata(ctx, loop->getLoopID(), {}, {attr}));
    ++n;
  }
  if (!n)
    return PreservedAnalyses::all();
  change.interleaveHints += n;
  change.remarks.push_back(f.getName().str() + ": requested interleave count 8 for " +
                           std::to_string(n) + " long unit-stride maximum loop(s)");
  return PreservedAnalyses::none();
}

void nativeStages(Module &m, FunctionAnalysisManager &am, const std::string &pass,
                  bool singleThread, std::vector<Change> &stats) {
  for (StringRef name : {"interleave", "share-shuffles", "prefetch"}) {
    if (pass != name && (pass != "all" || name == "interleave"))
      continue;
    Change change{name.str(), instructions(m), 0, 0};
    for (auto &f : m) {
      if (!eligible(f, am))
        continue;
      if (name == "interleave") {
        auto preserved = InterleavePass(change).run(f, am);
        am.invalidate(f, preserved);
        continue;
      }
      unsigned n = name == "prefetch" ? prefetch(f, am, singleThread, change) : share(f, am);
      if (n) {
        change.rewrites += n;
        am.invalidate(f, PreservedAnalyses::none());
      }
    }
    if (name == "share-shuffles" && change.rewrites)
      change.remarks.push_back(
          "Shared one cross-lane permutation between neighboring AVX2 vectors.");
    if (!change.rewrites && !change.interleaveHints)
      change.remarks.push_back(
          name == "prefetch" && !singleThread
              ? "No eligible loop. Mutable non-TLS queues require --single-thread."
              : "No eligible native loop passed the safety and cost checks.");
    verify(m);
    change.after = instructions(m);
    stats.push_back(std::move(change));
  }
}
} // namespace opt

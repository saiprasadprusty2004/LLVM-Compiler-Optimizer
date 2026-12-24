#include "optimizer/Passes.h"
#include <llvm/Analysis/LoopInfo.h>
#include <llvm/IR/Dominators.h>
#include <llvm/IR/IRBuilder.h>
#include <llvm/IR/IntrinsicInst.h>
#include <llvm/IR/PatternMatch.h>
#include <llvm/Transforms/Utils/BasicBlockUtils.h>

using namespace llvm;
using namespace llvm::PatternMatch;

namespace {
// Four output rows, two independent vectors per row. Keep the original
// reduction order for each output element and never speculate a partial tile.
constexpr unsigned Rows = 4, Lanes = 8, Cols = 2 * Lanes;
struct Axis {
  PHINode *iv;
  unsigned limit;
};

bool counted(Loop *loop, Axis &axis) {
  auto *head = loop->getHeader();
  auto *branch = dyn_cast<CondBrInst>(head->getTerminator());
  auto *iv = loop->getCanonicalInductionVariable();
  if (!loop->getLoopPreheader() || !loop->getLoopLatch() || loop->getExitingBlock() != head ||
      !iv || !iv->getType()->isIntegerTy(32) || !branch ||
      !loop->contains(branch->getSuccessor(0)) || loop->contains(branch->getSuccessor(1)))
    return false;
  auto *test = dyn_cast<ICmpInst>(branch->getCondition());
  if (!test || test->getPredicate() != ICmpInst::ICMP_ULT || test->getOperand(0) != iv)
    return false;
  auto *end = dyn_cast<ConstantInt>(test->getOperand(1));
  if (!end || end->isZero() || end->getZExtValue() > 65536)
    return false;
  axis = {iv, unsigned(end->getZExtValue())};
  return true;
}

struct Access {
  GlobalVariable *base = nullptr;
  Value *row = nullptr, *col = nullptr;
};

// Require exact two-dimensional, unit-stride addressing. Reject pointer
// parameters, flattened arrays, casts and partial views which may overlap.
bool address(Value *ptr, unsigned rows, unsigned cols, Access &a) {
  auto *elem = dyn_cast<GetElementPtrInst>(ptr);
  if (!elem || elem->getNumIndices() != 2 || !match(elem->getOperand(1), m_Zero()))
    return false;
  auto *line = dyn_cast<GetElementPtrInst>(elem->getPointerOperand());
  if (!line || line->getNumIndices() != 2 || !match(line->getOperand(1), m_Zero()))
    return false;
  a.base = dyn_cast<GlobalVariable>(line->getPointerOperand());
  auto *rowTy = ArrayType::get(Type::getFloatTy(ptr->getContext()), cols);
  auto *matrixTy = ArrayType::get(rowTy, rows);
  if (!a.base || !a.base->hasLocalLinkage() || a.base->isThreadLocal() ||
      a.base->getAddressSpace() != 0 || a.base->getValueType() != matrixTy ||
      line->getSourceElementType() != matrixTy || elem->getSourceElementType() != rowTy)
    return false;
  return match(line->getOperand(2), m_ZExt(m_Value(a.row))) &&
         match(elem->getOperand(2), m_ZExt(m_Value(a.col))) &&
         line->getOperand(2)->getType()->isIntegerTy(64) &&
         elem->getOperand(2)->getType()->isIntegerTy(64);
}

struct Kernel {
  Axis i, k, j;
  Access a, b, c;
  Value *offset = nullptr;
  Intrinsic::ID op;
  bool recognize(Loop *outer, DominatorTree &dt);
  void rewrite(Loop *outer);
};

bool Kernel::recognize(Loop *outer, DominatorTree &dt) {
  if (outer->getSubLoops().size() != 1)
    return false;
  auto *middle = outer->getSubLoops()[0];
  if (middle->getSubLoops().size() != 1)
    return false;
  auto *inner = middle->getSubLoops()[0];
  if (!inner->isInnermost() || !counted(outer, i) || !counted(middle, k) ||
      !counted(inner, j) || i.limit % Rows || j.limit % Cols ||
      !outer->getExitBlock()->phis().empty())
    return false;

  StoreInst *store = nullptr;
  IntrinsicInst *update = nullptr;
  unsigned loads = 0;
  for (auto *bb : outer->blocks()) {
    auto *branch = bb->getTerminator();
    if (bb->hasAddressTaken() || !isa<CondBrInst, UncondBrInst>(branch) ||
        (isa<CondBrInst>(branch) && bb != outer->getHeader() && bb != middle->getHeader() &&
         bb != inner->getHeader()))
      return false;
    for (auto &inst : *bb) {
      for (auto *user : inst.users())
        if (!isa<Instruction>(user) || !outer->contains(cast<Instruction>(user)))
          return false;
      if (auto *s = dyn_cast<StoreInst>(&inst)) {
        if (store || !s->isSimple() || !inner->contains(bb) || bb == inner->getHeader())
          return false;
        store = s;
      } else if (auto *load = dyn_cast<LoadInst>(&inst)) {
        if (!load->isSimple())
          return false;
        ++loads;
      } else if (auto *call = dyn_cast<IntrinsicInst>(&inst)) {
        op = call->getIntrinsicID();
        if (update || (op != Intrinsic::fmuladd && op != Intrinsic::fma) ||
            call->hasOperandBundles() || call->isConvergent())
          return false;
        update = call;
      } else if (isa<PHINode>(inst)) {
        if (&inst != i.iv && &inst != k.iv && &inst != j.iv)
          return false;
      } else if (!isa<CondBrInst, UncondBrInst, ICmpInst, ZExtInst, GetElementPtrInst>(inst) &&
                 inst.getOpcode() != Instruction::Add && inst.getOpcode() != Instruction::URem)
        return false;
    }
  }
  if (!store || !update || store->getValueOperand() != update || loads != 3)
    return false;
  auto *left = dyn_cast<LoadInst>(update->getArgOperand(0));
  auto *right = dyn_cast<LoadInst>(update->getArgOperand(1));
  auto *acc = dyn_cast<LoadInst>(update->getArgOperand(2));
  // Clang may emit separate address calculations for the accumulator and store.
  Access dest;
  if (!left || !right || !acc || !update->getType()->isFloatTy() ||
      !address(left->getPointerOperand(), i.limit, k.limit, a) ||
      !address(right->getPointerOperand(), k.limit, j.limit, b) ||
      !address(acc->getPointerOperand(), i.limit, j.limit, c) || !inner->contains(acc) ||
      !address(store->getPointerOperand(), i.limit, j.limit, dest) || dest.base != c.base ||
      dest.row != c.row || dest.col != c.col || a.base == b.base || a.base == c.base ||
      b.base == c.base || c.base->isConstant() || a.row != i.iv || b.row != k.iv ||
      b.col != j.iv || c.row != i.iv || c.col != j.iv)
    return false;
  if (a.col == k.iv)
    return true;
  // Also accept cyclic column offsets, preserving unsigned wrapping arithmetic.
  return match(a.col,
               m_URem(m_Add(m_Specific(k.iv), m_Value(offset)), m_SpecificInt(k.limit))) &&
         outer->isLoopInvariant(offset) &&
         dt.dominates(offset, outer->getLoopPreheader()->getTerminator());
}

void Kernel::rewrite(Loop *outer) {
  auto *pre = outer->getLoopPreheader();
  auto *exit = outer->getExitBlock();
  auto *f = pre->getParent();
  IRBuilder<> ir(f->getContext());
  auto block = [&](StringRef name) {
    return BasicBlock::Create(f->getContext(), name, f, exit);
  };
  auto *row = block("tile.rows"), *col = block("tile.cols"), *reduce = block("tile.reduce"),
       *write = block("tile.write"), *advance = block("tile.next");
  auto *vec = FixedVectorType::get(ir.getFloatTy(), Lanes);
  auto ptr = [&](const Access &m, Value *x, Value *y) {
    return ir.CreateInBoundsGEP(
        m.base->getValueType(), m.base,
        {ir.getInt64(0), ir.CreateZExt(x, ir.getInt64Ty()), ir.CreateZExt(y, ir.getInt64Ty())});
  };
  auto start = [&](BasicBlock *in, BasicBlock *from) {
    ir.SetInsertPoint(in);
    auto *iv = ir.CreatePHI(ir.getInt32Ty(), 2);
    iv->addIncoming(ir.getInt32(0), from);
    return iv;
  };
  auto step = [&](PHINode *iv, unsigned stride, unsigned limit, BasicBlock *done) {
    auto *next = ir.CreateAdd(iv, ir.getInt32(stride));
    iv->addIncoming(next, ir.GetInsertBlock());
    ir.CreateCondBr(ir.CreateICmpULT(next, ir.getInt32(limit)), iv->getParent(), done);
  };
  auto *x = start(row, pre);
  ir.CreateBr(col);
  auto *y = start(col, row);
  Value *addresses[Rows][2], *values[Rows][2],
      *ys[2] = {y, ir.CreateAdd(y, ir.getInt32(Lanes))};
  PHINode *sums[Rows][2];
  for (unsigned r = 0; r < Rows; ++r)
    for (unsigned v = 0; v < 2; ++v) {
      addresses[r][v] = ptr(c, ir.CreateAdd(x, ir.getInt32(r)), ys[v]);
      values[r][v] = ir.CreateAlignedLoad(vec, addresses[r][v], Align(1));
    }
  ir.CreateBr(reduce);
  auto *z = start(reduce, col);
  for (unsigned r = 0; r < Rows; ++r)
    for (unsigned v = 0; v < 2; ++v) {
      sums[r][v] = ir.CreatePHI(vec, 2, "tile.sum");
      sums[r][v]->addIncoming(values[r][v], col);
    }
  Value *index = offset ? ir.CreateURem(ir.CreateAdd(z, offset), ir.getInt32(k.limit)) : z;
  Value *right[2];
  for (unsigned v = 0; v < 2; ++v)
    right[v] = ir.CreateAlignedLoad(vec, ptr(b, z, ys[v]), Align(1));
  for (unsigned r = 0; r < Rows; ++r) {
    auto *left = ir.CreateAlignedLoad(ir.getFloatTy(),
                                      ptr(a, ir.CreateAdd(x, ir.getInt32(r)), index), Align(1));
    auto *scale = ir.CreateVectorSplat(Lanes, left);
    for (unsigned v = 0; v < 2; ++v) {
      values[r][v] = ir.CreateIntrinsic(op, {vec}, {scale, right[v], sums[r][v]});
      sums[r][v]->addIncoming(values[r][v], reduce);
    }
  }
  step(z, 1, k.limit, write);
  ir.SetInsertPoint(write);
  for (unsigned r = 0; r < Rows; ++r)
    for (unsigned v = 0; v < 2; ++v)
      ir.CreateAlignedStore(values[r][v], addresses[r][v], Align(1));
  step(y, Cols, j.limit, advance);
  ir.SetInsertPoint(advance);
  step(x, Rows, i.limit, exit);
  pre->getTerminator()->replaceSuccessorWith(outer->getHeader(), row);
  DeleteDeadBlocks(outer->getBlocks());
}
} // namespace

unsigned opt::tile(Function &f, FunctionAnalysisManager &) {
  if (f.hasFnAttribute(Attribute::StrictFP) || f.getDataLayout().getIndexSizeInBits(0) != 64)
    return 0;
  unsigned count = 0;
  // Rebuild loop information after each CFG replacement.
  while (true) {
    DominatorTree dt(f);
    LoopInfo loops(dt);
    bool changed = false;
    for (auto *outer : loops.getLoopsInPreorder()) {
      Kernel kernel;
      if (kernel.recognize(outer, dt)) {
        kernel.rewrite(outer);
        ++count;
        changed = true;
        break;
      }
    }
    if (!changed)
      return count;
  }
}

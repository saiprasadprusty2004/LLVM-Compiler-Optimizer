"""Produce bounded, deterministic source programs and exact expected output words."""
from dataclasses import dataclass
import operator
from random import Random


@dataclass
class Program:
    extension: str
    source: str
    expected: list
    flags: tuple = ()


NATIVE = ("--march=native",)
MASK = (1 << 32) - 1
# The C runtime's printf takes an unsigned int for %u on the supported targets.
PRINT = r"""@fmt = private constant [4 x i8] c"%u\0A\00"
declare i32 @printf(ptr, ...)
"""
OPS = {"add": ("+", operator.add), "sub": ("-", operator.sub),
       "mul": ("*", operator.mul), "xor": ("^", operator.xor),
       "shl": ("<<", operator.lshift), "lshr": (">>", operator.rshift),
       "udiv": ("/", operator.floordiv), "urem": ("%", operator.mod)}


def chain(rng, bits):
    result = []
    for _ in range(rng.randint(2, 7)):
        op = rng.choice(list(OPS))
        if op in ("shl", "lshr"):
            k = rng.randrange(bits)
        elif op in ("udiv", "urem", "mul") and rng.randrange(2):
            k = 1 << rng.randrange(1, bits)
        else:
            k = rng.randrange(1, 1 << bits)
        result.append((op, k))
    return result


def scalar(rng, ir):
    bits = rng.choice((8, 16, 32)) if ir else 32
    mask = (1 << bits) - 1
    bit = 1 << rng.randrange(bits)
    scale = 1 << rng.randrange(1, bits)
    a, b = rng.randrange(mask + 1), rng.randrange(mask + 1)
    yes, no = chain(rng, bits), chain(rng, bits)
    inputs = [0, 1, mask, mask >> 1, (mask >> 1) + 1, bit, mask ^ bit]
    inputs += [rng.getrandbits(bits) for _ in range(9)]
    cases = [(x, n) for x in inputs for n in (0, 1, 2, 7, 8, 9, 31, rng.randint(32, 80))]

    def evaluate(x, n):
        value = (x + a + b) & mask
        for _ in range(n):
            for op, k in yes if value & bit else no:
                value = OPS[op][1](value, k) & mask
            value = (value + x * scale) & mask
        return value

    expected = [evaluate(x, n) for x, n in cases]
    if not ir:
        def emit(ops):
            return "\n".join(f"      v = v {OPS[op][0]} {k}u;" for op, k in ops)

        pairs = ",\n".join(f"  {{{x}u, {n}u}}" for x, n in cases)
        return Program("c", f"""#include <stdio.h>
#include <limits.h>
_Static_assert(UINT_MAX == 4294967295u, "requires 32-bit unsigned");
static const unsigned inputs[][2] = {{
{pairs}
}};
unsigned compute(unsigned x, unsigned n) {{
  unsigned v = x + {a}u + {b}u;
  for (unsigned i = 0; i < n; ++i) {{
    if (v & {bit}u) {{
{emit(yes)}
    }} else {{
{emit(no)}
    }}
    v += x * {scale}u;
  }}
  return v;
}}
int main(void) {{
  for (unsigned i = 0; i < {len(cases)}; ++i)
    printf("%u\\n", compute(inputs[i][0], inputs[i][1]));
  return 0;
}}
""", expected)

    ty = f"i{bits}"

    def block(name, ops):
        lines = [name + ":"]
        value = "%v"
        for i, (op, k) in enumerate(ops):
            dest = f"%{name}{i}"
            lines.append(f"  {dest} = {op} {ty} {value}, {k}")
            value = dest
        lines.append("  br label %latch")
        return "\n".join(lines), value

    then, y = block("positive", yes)
    other, z = block("negative", no)
    calls = []
    for i, (x, n) in enumerate(cases):
        calls.append(f"  %r{i} = call i32 @compute({ty} {x}, i32 {n})")
        calls.append(f"  call i32 (ptr, ...) @printf(ptr @fmt, i32 %r{i})")
    extend = f"%result = zext {ty} %v to i32" if bits < 32 else "%result = add i32 %v, 0"
    return Program("ll", PRINT + f"""
define i32 @compute({ty} %x, i32 %n) noinline {{
entry:
  %k = add {ty} {a}, {b}
  %initial = add {ty} %x, %k
  %dead = sub {ty} %initial, %x
  %always = icmp eq {ty} %k, {(a+b) & mask}
  br i1 %always, label %pre, label %wrong
wrong:
  ret i32 0
pre:
  br label %loop
loop:
  %i = phi i32 [0, %pre], [%next, %latch]
  %v = phi {ty} [%initial, %pre], [%sum, %latch]
  %more = icmp ult i32 %i, %n
  br i1 %more, label %test, label %done
test:
  %factor = mul {ty} %x, {scale}
  %selected = and {ty} %v, {bit}
  %take = icmp ne {ty} %selected, 0
  br i1 %take, label %positive, label %negative
{then}
{other}
latch:
  %join = phi {ty} [{y}, %positive], [{z}, %negative]
  %sum = add {ty} %join, %factor
  %next = add i32 %i, 1
  br label %loop
done:
  {extend}
  ret i32 %result
}}
define i32 @main() {{
{chr(10).join(calls)}
  ret i32 0
}}
""", expected)


def matrix(rng):
    # All intermediate sums are exact integers below 2^24, even with fused FMA.
    m, k, n = rng.choice((4, 8, 12)), rng.randint(2, 31), rng.choice((16, 32, 48))
    a, b, c = [rng.randint(1, 23) for _ in range(3)]
    expected = [i + j + c + sum((i + t * a) * (t + j * b) for t in range(k))
                for i in range(m) for j in range(n)]
    return Program("cpp", f"""#include <cstdio>
static float A[{m}][{k}], B[{k}][{n}], C[{m}][{n}];
int main() {{
  for (unsigned i = 0; i < {m}; ++i) {{
    for (unsigned t = 0; t < {k}; ++t) A[i][t] = i + t * {a};
    for (unsigned j = 0; j < {n}; ++j) C[i][j] = i + j + {c};
  }}
  for (unsigned t = 0; t < {k}; ++t)
    for (unsigned j = 0; j < {n}; ++j) B[t][j] = t + j * {b};
  for (unsigned i = 0; i < {m}; ++i)
    for (unsigned t = 0; t < {k}; ++t)
      for (unsigned j = 0; j < {n}; ++j)
        C[i][j] = __builtin_fmaf(A[i][t], B[t][j], C[i][j]);
  for (unsigned i = 0; i < {m}; ++i)
    for (unsigned j = 0; j < {n}; ++j)
      std::printf("%.9g\\n", C[i][j]);
}}
""", expected)


def rows(rng):
    # The oracle updates one row backwards. The generated code swaps two rows.
    n, items = rng.choice((2048, 3072, 4096)), rng.randint(3, 12)
    weights = [rng.randint(1, 255) for _ in range(items)]
    bonuses = [rng.randint(1, 4095) for _ in range(items)]
    expected = [0] * n
    for w, bonus in zip(weights, bonuses):
        for j in range(n - 1, w - 1, -1):
            expected[j] = max(expected[j], expected[j - w] + bonus)
    return Program("cpp", f"""#include <algorithm>
#include <cstdio>
#include <utility>
alignas(64) static int a[{n}], b[{n}];
int main() {{
  const unsigned weights[] = {{{", ".join(map(str, weights))}}};
  const int bonuses[] = {{{", ".join(map(str, bonuses))}}};
  int *prev = a, *next = b;
  for (unsigned i = 0; i < {items}; ++i) {{
    unsigned w = weights[i] & 255u;
    std::copy_n(prev, w, next);
    for (unsigned j = w; j < {n}; ++j)
      next[j] = std::max(prev[j], prev[j-w] + bonuses[i]);
    std::swap(prev, next);
  }}
  for (unsigned j = 0; j < {n}; ++j) std::printf("%d\\n", prev[j]);
}}
""", expected, NATIVE)


def stencil(rng):
    # Model the result as a flat stream, independent of vector boundaries.
    n = rng.randint(9, 49)
    p, q = [[rng.getrandbits(32) for _ in range(8)] for _ in range(2)]
    data = [rng.getrandbits(32) for _ in range(8 * n)]
    stream = [q[-1], p[-1]] + data
    op = rng.choice(("add", "sub", "xor"))
    expected = [OPS[op][1](stream[i+1], stream[i]) & MASK for i in range(len(data))]

    def vector(values):
        return "<" + ", ".join(f"i32 {v}" for v in values) + ">"

    ty = "<8 x i32>"
    mask = vector(range(7, 15))
    init = ",\n".join(f"{ty} {vector(data[i:i+8])}" for i in range(0, len(data), 8))
    return Program("ll", PRINT + f"""
@src = internal global [{n} x {ty}] [
{init}
], align 32
@dst = internal global [{n} x {ty}] zeroinitializer, align 32
define i32 @main() {{
entry:
  br label %loop
loop:
  %i = phi i64 [0, %entry], [%next, %loop]
  %p = phi {ty} [{vector(p)}, %entry], [%cur, %loop]
  %q = phi {ty} [{vector(q)}, %entry], [%mid, %loop]
  %s = getelementptr {ty}, ptr @src, i64 %i
  %d = getelementptr {ty}, ptr @dst, i64 %i
  %cur = load {ty}, ptr %s, align 32
  %mid = shufflevector {ty} %p, {ty} %cur, {ty} {mask}
  %left = shufflevector {ty} %q, {ty} %mid, {ty} {mask}
  %out = {op} {ty} %mid, %left
  store {ty} %out, ptr %d, align 32
  %next = add i64 %i, 1
  %more = icmp ult i64 %next, {n}
  br i1 %more, label %loop, label %print, !llvm.loop !0
print:
  %j = phi i64 [0, %loop], [%inc, %print]
  %ptr = getelementptr i32, ptr @dst, i64 %j
  %word = load i32, ptr %ptr
  call i32 (ptr, ...) @printf(ptr @fmt, i32 %word)
  %inc = add i64 %j, 1
  %again = icmp ult i64 %inc, {len(data)}
  br i1 %again, label %print, label %done
done:
  ret i32 0
}}
!0 = distinct !{{!0, !1}}
!1 = !{{!"llvm.loop.unroll.disable"}}
""", expected, NATIVE)


def indirect(rng):
    # Fill a queue and traverse it all the way to the final physical slot.
    # The prefetch look-ahead must wrap at the end, regardless of the stride.
    n, rows = 1024, 32768
    width = rng.choice((2, 3, 4, 7, 8, 13, 16))
    step = rng.randrange(1, rows, 2)
    offset, multiplier = rng.randrange(rows), rng.getrandbits(32) | 1
    expected = [(((i * step + offset) % rows) * multiplier + i) & MASK for i in range(n)]
    row = f"[{width} x i32]"
    return Program("ll", PRINT + f"""
@q = internal global [{n} x i32] zeroinitializer
@table = internal global [{rows} x {row}] zeroinitializer, align 64
@result = internal global [{n} x i32] zeroinitializer
define i32 @main() {{
entry:
  br label %fill
fill:
  %k = phi i64 [0, %entry], [%kn, %fill]
  %tmp = mul i64 %k, {step}
  %base = add i64 %tmp, {offset}
  %idx = and i64 %base, {rows-1}
  %word = trunc i64 %idx to i32
  %value = mul i32 %word, {multiplier}
  %slot = getelementptr i32, ptr @q, i64 %k
  %dest = getelementptr {row}, ptr @table, i64 %idx
  store i32 %word, ptr %slot
  store i32 %value, ptr %dest
  %kn = add i64 %k, 1
  %init = icmp ult i64 %kn, {n}
  br i1 %init, label %fill, label %pre
pre:
  ; Emit the length so simplification keeps a dedicated lookup preheader.
  call i32 (ptr, ...) @printf(ptr @fmt, i32 {n})
  br label %lookup
lookup:
  %i = phi i64 [0, %pre], [%next, %lookup]
  %ptr = getelementptr i32, ptr @q, i64 %i
  %u = load i32, ptr %ptr
  %index = zext i32 %u to i64
  %address = getelementptr {row}, ptr @table, i64 %index
  %x = load i32, ptr %address
  %low = trunc i64 %i to i32
  %sum = add i32 %x, %low
  %output = getelementptr i32, ptr @result, i64 %i
  store i32 %sum, ptr %output
  %next = add i64 %i, 1
  %more = icmp ult i64 %next, {n}
  br i1 %more, label %lookup, label %print, !llvm.loop !0
print:
  %j = phi i64 [0, %lookup], [%inc, %print]
  %p = getelementptr i32, ptr @result, i64 %j
  %v = load i32, ptr %p
  call i32 (ptr, ...) @printf(ptr @fmt, i32 %v)
  %inc = add i64 %j, 1
  %again = icmp ult i64 %inc, {n}
  br i1 %again, label %print, label %done
done:
  ret i32 0
}}
!0 = distinct !{{!0, !1, !2}}
!1 = !{{!"llvm.loop.unroll.disable"}}
!2 = !{{!"llvm.loop.vectorize.enable", i1 false}}
""", [n] + expected, NATIVE + ("--single-thread",))


FAMILIES = {"scalar-c": lambda rng: scalar(rng, False),
            "scalar-ir": lambda rng: scalar(rng, True),
            "matrix": matrix, "rows": rows, "stencil": stencil, "indirect": indirect}


def generate(seed):
    family = list(FAMILIES)[seed % len(FAMILIES)]
    return family, FAMILIES[family](Random(seed))

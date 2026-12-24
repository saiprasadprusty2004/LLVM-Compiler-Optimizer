// 0/1 knapsack with two rows of the dynamic programming table.
// Each item changes both the lower bound and the offset of the second load.
#include "workload.h"
#include <algorithm>
#include <utility>

namespace {
constexpr unsigned capacity = 65535;
alignas(64) int a[capacity + 1], b[capacity + 1];
} // namespace

int main(int argc, char **argv) {
  if (argc != 3)
    return 2;
  const unsigned items = argument(argv[1], 50000);
  Random rng{argument(argv[2], 65535)};
  int *prev = a, *next = b;
  for (unsigned i = 0; i < items; ++i) {
    unsigned weight = 1 + (rng.next() >> 22);
    int value = 1 + static_cast<int>(rng.next() >> 20);
    std::copy_n(prev, weight, next);
    for (unsigned j = weight; j <= capacity; ++j)
      next[j] = std::max(prev[j], prev[j - weight] + value);
    std::swap(prev, next);
  }
  unsigned long long weighted = 0;
  for (unsigned j = 0; j <= capacity; ++j)
    weighted += (j + 1ull) * prev[j];
  std::printf("best=%d weighted=%llu\n", prev[capacity], weighted);
}

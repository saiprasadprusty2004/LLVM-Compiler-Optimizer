// Dense row-major matrix products. Each product accumulates into the same result
// with a different row offset. Inputs and all intermediate sums are exact floats.
#include "workload.h"

namespace {
constexpr unsigned n = 320;
alignas(64) float a[n][n], b[n][n], c[n][n];
} // namespace

int main(int argc, char **argv) {
  if (argc != 3)
    return 2;
  const unsigned rounds = argument(argv[1], 128);
  Random rng{argument(argv[2], 65535)};
  for (unsigned y = 0; y < n; ++y)
    for (unsigned x = 0; x < n; ++x) {
      a[y][x] = static_cast<float>(rng.next() >> 28);
      b[y][x] = static_cast<float>(rng.next() >> 28);
    }

  // Even the maximum entry is bounded by 128 * 320 * 15 * 15 < 2^24.
  for (unsigned step = 0; step < rounds; ++step)
    for (unsigned i = 0; i < n; ++i)
      for (unsigned k = 0; k < n; ++k) {
        const float scale = a[i][(k + step) % n];
        for (unsigned j = 0; j < n; ++j)
          c[i][j] += scale * b[k][j];
      }

  unsigned long long sum = 0, weighted = 0;
  for (unsigned i = 0; i < n; ++i)
    for (unsigned j = 0; j < n; ++j) {
      auto value = static_cast<unsigned>(c[i][j]);
      sum += value;
      weighted += value * (1ull + i * n + j);
    }
  std::printf("sum=%llu weighted=%llu\n", sum, weighted);
}

// Integer heat diffusion on a 512 x 512 plate with a fixed cold boundary.
// Arguments: time steps (default 512), horizontal tuning parameter (1..15).
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <utility>

namespace {
constexpr unsigned side = 512;
using Row = std::uint32_t[side];
alignas(64) Row plateA[side], plateB[side];

unsigned parse(const char *text, unsigned maximum) {
  char *end = nullptr;
  auto value = std::strtoul(text, &end, 10);
  if (end == text || *end || value == 0 || value > maximum)
    return 0;
  return static_cast<unsigned>(value);
}

Row *simulate(Row *current, Row *next, unsigned steps, unsigned tuning) {
  for (unsigned t = 0; t < steps; ++t) {
    for (unsigned y = 1; y < side - 1; ++y) {
      for (unsigned x = 1; x < side - 1; ++x) {
        // These coefficients depend on the input but are constant across the grid.
        const unsigned horizontal = tuning * (16u - tuning);
        const unsigned vertical = 16u + tuning * 2u;
        const unsigned center = 256u - 2u * (horizontal + vertical);
        const unsigned across = current[y][x - 1] + current[y][x + 1];
        const unsigned along = current[y - 1][x] + current[y + 1][x];
        // The nonnegative weights sum to 256. Each sample fits in 16 bits.
        next[y][x] = (center * current[y][x] + horizontal * across +
                      vertical * along + 128u) >> 8;
      }
    }
    std::swap(current, next);
  }
  return current;
}
} // namespace

int main(int argc, char **argv) {
  const unsigned steps = argc > 1 ? parse(argv[1], 10000) : 512;
  const unsigned tuning = argc > 2 ? parse(argv[2], 15) : 7;
  if (!steps || !tuning || argc > 3)
    return 2;

  Row *current = plateA, *next = plateB;
  for (unsigned y = 1; y < side - 1; ++y)
    for (unsigned x = 1; x < side - 1; ++x)
      current[y][x] = (x * 193u + y * 769u + (x ^ y) * 31u) & 65535u;

  current = simulate(current, next, steps, tuning);
  unsigned long long total = 0, weighted = 0;
  for (unsigned y = 0; y < side; ++y)
    for (unsigned x = 0; x < side; ++x) {
      total += current[y][x];
      weighted += current[y][x] * (1ull + y * side + x);
    }
  std::printf("total=%llu weighted=%llu center=%u\n", total, weighted,
              current[side / 2][side / 2]);
}

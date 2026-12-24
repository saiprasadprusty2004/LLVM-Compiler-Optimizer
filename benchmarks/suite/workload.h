#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdlib>

// The common inputs control the amount of work and the deterministic dataset.
inline unsigned argument(const char *s, unsigned limit) {
  char *end = nullptr;
  unsigned long value = std::strtoul(s, &end, 10);
  if (*end || value == 0 || value > limit)
    std::exit(2);
  return static_cast<unsigned>(value);
}

struct Random {
  std::uint32_t state;

  std::uint32_t next() {
    state = state * 1664525u + 1013904223u;
    return state;
  }
};

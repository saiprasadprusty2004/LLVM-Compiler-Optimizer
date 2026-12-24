// Deterministic unsigned arithmetic. The output depends on every iteration.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
  uint32_t steps = argc > 1 ? (uint32_t)strtoul(argv[1], NULL, 10) : 12000000u;
  uint32_t state = steps + 17u;
  const uint32_t factor = (uint32_t)argc + 4u;
  for (uint32_t i = 0; i < steps; ++i) {
    uint32_t term = factor * 37u;
    state = (state ^ (i + term)) * 33u + 1u;
    if ((state & 15u) == 0u)
      state += i;
  }
  printf("%u\n", (unsigned)state);
  return 0;
}

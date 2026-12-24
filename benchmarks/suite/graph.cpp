// Breadth-first search from multiple roots on a sparse directed graph.
// A ring edge guarantees connectivity. Other edges access unrelated cache lines.
#include "workload.h"
#include <algorithm>

namespace {
constexpr unsigned nodes = 1u << 17;
constexpr unsigned degree = 7;
unsigned edges[nodes][degree], queue[nodes], distanceTo[nodes];
} // namespace

int main(int argc, char **argv) {
  if (argc != 3)
    return 2;
  const unsigned searches = argument(argv[1], 2048);
  Random rng{argument(argv[2], 65535)};
  for (unsigned i = 0; i < nodes; ++i) {
    edges[i][0] = (i + 1) % nodes;
    for (unsigned j = 1; j < degree; ++j)
      edges[i][j] = rng.next() >> 15;
  }

  unsigned long long weighted = 0;
  for (unsigned s = 0; s < searches; ++s) {
    std::fill_n(distanceTo, nodes, nodes);
    const unsigned root = rng.next() >> 15;
    queue[0] = root;
    distanceTo[root] = 0;
    unsigned tail = 1;
    for (unsigned head = 0; head < tail; ++head) {
      unsigned u = queue[head];
      for (unsigned v : edges[u]) {
        if (distanceTo[v] == nodes) {
          distanceTo[v] = distanceTo[u] + 1;
          queue[tail++] = v;
        }
      }
    }
    if (tail != nodes)
      return 3;
    for (unsigned i = 0; i < nodes; ++i)
      weighted += (i + 1ull) * distanceTo[i];
  }
  std::printf("searches=%u weighted=%llu\n", searches, weighted);
}

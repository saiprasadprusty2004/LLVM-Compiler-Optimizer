#include <array>
#include <iostream>

int main(int argc, char **) {
  std::array<unsigned, 6> values{2, 5, 7, 11, 13, 17};
  const unsigned scale = argc + 1u;
  for (auto &value : values) {
    const unsigned factor = scale * 4u;
    value = value * factor + 0u;
  }
  for (auto value : values)
    std::cout << value << ' ';
  std::cout << '\n';
}

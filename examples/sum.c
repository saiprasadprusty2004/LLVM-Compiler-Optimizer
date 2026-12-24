#include <stdio.h>
int main(int argc, char **argv) {
  unsigned sum = 0;
  for (unsigned i = 0; i < 10; ++i)
    sum += i * ((unsigned)argc * 3u);
  printf("%u\n", sum);
  return 0;
}

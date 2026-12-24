// Experimental runner linked to the unmodified v1.2 library. A process per
// setting prevents LLVM's global test option leaking into the reference builds.
#include "optimizer/Optimizer.h"
#include <iostream>
#include <llvm/IR/LLVMContext.h>
#include <llvm/IR/Module.h>
#include <llvm/Support/CommandLine.h>

int main(int argc, char **argv) try {
  if (argc != 4)
    return 2;
  std::string count = argv[3];
  if (count != "0" && count != "2" && count != "4")
    return 2;
  std::string setting = "-force-vector-interleave=" + count;
  const char *args[] = {"experiment", setting.c_str()};
  llvm::cl::ParseCommandLineOptions(2, args);
  opt::Options o;
  o.input = opt::fs::absolute(argv[1]);
  o.out = opt::fs::absolute(argv[2]);
  o.cxx = true;
  llvm::LLVMContext context;
  auto m = opt::prepare(o, context);
  std::vector<opt::Change> stages;
  opt::combined(*m, "all", stages);
  auto file = o.out / ("ic" + count + ".ll");
  opt::save(file, opt::ir(*m));
  opt::build(o, file);
  return 0;
} catch (const std::exception &e) {
  std::cerr << e.what() << '\n';
  return 1;
}

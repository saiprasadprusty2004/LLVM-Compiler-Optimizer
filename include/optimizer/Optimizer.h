#pragma once
#include <filesystem>
#include <memory>
#include <string>
#include <vector>

namespace llvm {
class LLVMContext;
class Module;
} // namespace llvm
namespace opt {
namespace fs = std::filesystem;
struct Options {
  fs::path input, out;
  std::string action, pass = "all";
  bool cxx = false, native = false, tiling = true;
  bool nativePasses = true, singleThread = false;
  unsigned runs = 7;
  std::vector<std::string> args;
};
struct Change {
  std::string pass;
  unsigned before, after, rewrites;
  std::vector<std::string> remarks;
  unsigned interleaveHints = 0;
};
struct Variant {
  std::string id, label;
  unsigned instructions = 0;
  double optimizationMs = 0;
  std::vector<double> samples;
  std::string status = "not run";
  int exitCode = 0;
};
struct Report {
  std::string before, after, error, target;
  unsigned initialCount = 0, finalCount = 0;
  std::vector<Change> changes, combinedChanges;
  std::vector<Variant> variants;
};
std::unique_ptr<llvm::Module> prepare(const Options &, llvm::LLVMContext &);
void verify(const llvm::Module &);
unsigned instructions(const llvm::Module &);
std::string ir(const llvm::Module &);
void custom(llvm::Module &, const std::string &, std::vector<Change> &, const Options & = {});
void combined(llvm::Module &, const std::string &, std::vector<Change> &, const Options & = {});
void standard(llvm::Module &, const Options & = {});
void save(const fs::path &, const std::string &);
std::string read(const fs::path &);
fs::path build(const Options &, const fs::path &);
int execute(const fs::path &, const std::vector<std::string> &, const fs::path &);
void benchmark(const Options &, const llvm::Module &, Report &);
void writeReport(const Options &, const Report &);
} // namespace opt

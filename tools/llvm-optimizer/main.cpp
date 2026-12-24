#include "optimizer/Optimizer.h"
#include <charconv>
#include <iostream>
#include <llvm/Config/llvm-config.h>
#include <llvm/IR/LLVMContext.h>
#include <llvm/IR/Module.h>
#include <stdexcept>

using namespace opt;
namespace {
constexpr auto help = R"(llvm-optimizer  |  C, C++ and LLVM IR
Usage: llvm-optimizer <analyze|build|benchmark> FILE [options] [-- args...]

  analyze     Compare IR and write HTML and JSON reports
  build       Also link the optimized program without running it
  benchmark   Build and execute four variants of a trusted program

  -o DIR          New output directory (default out/<stem>-<action>)
  --pass NAME     analyze one pass: fold, simplify, sccp, licm, dce,
                  strength-reduction, tile, vectorize, unroll
                  With --march=native: interleave, share-shuffles, prefetch
  --march=native  Target this CPU for all variants (also accepts -march=native)
  --no-tiling     Skip matrix tiling for a matched comparison
  --no-native-passes  Keep CPU targeting but disable the three v1.4 passes
  --single-thread Declare single-threaded execution for mutable queue prefetch
  --pipeline five Use the original five passes
  --pipeline combined
                  Analyze or build with scalar passes, tiling, LLVM -O2, then loops
  --cxx           Link .ll with the C++ runtime
  --runs N        Measured runs per variant, 1 to 100 (default 7)
  -- args...      Arguments to the benchmark program
  --version       Print the linked LLVM version
)";

Options parse(int argc, char **argv) {
  if (argc < 3)
    throw std::runtime_error(help);
  Options o;
  o.action = argv[1];
  if (o.action != "analyze" && o.action != "build" && o.action != "benchmark")
    throw std::runtime_error(help);
  o.input = fs::absolute(argv[2]);
  auto ext = o.input.extension().string();
  o.cxx = ext == ".cpp" || ext == ".cc" || ext == ".cxx" || ext == ".C";
  if (!o.cxx && ext != ".c" && ext != ".ll")
    throw std::runtime_error("Expected one C, C++ or .ll file");
  if (!fs::is_regular_file(o.input))
    throw std::runtime_error("File not found: " + o.input.string());
  for (int i = 3; i < argc; ++i) {
    std::string a = argv[i];
    if (a == "--single-thread") {
      o.singleThread = true;
      continue;
    }
    if (a == "--no-native-passes") {
      o.nativePasses = false;
      continue;
    }
    if (a == "--march=native" || a == "-march=native") {
      o.native = true;
      continue;
    }
    if (a == "--no-tiling") {
      o.tiling = false;
      continue;
    }
    if (a == "--" && o.action == "benchmark") {
      o.args.assign(argv + i + 1, argv + argc);
      break;
    }
    if (a == "--cxx" && ext == ".ll") {
      o.cxx = true;
      continue;
    }
    if (i + 1 == argc)
      throw std::runtime_error("Invalid or incomplete option: " + a);
    std::string v = argv[++i];
    if (a == "-o" || a == "--output")
      o.out = fs::absolute(v);
    else if (a == "--pipeline" && o.pass == "all" &&
             (v == "five" || (v == "combined" && o.action != "benchmark")))
      o.pass = v;
    else if (a == "--pass" && o.action == "analyze" && o.pass == "all" && v != "five" &&
             v != "combined" && v != "all")
      o.pass = v;
    else if (a == "--runs" && o.action == "benchmark") {
      auto end = v.data() + v.size();
      auto r = std::from_chars(v.data(), end, o.runs);
      if (r.ec != std::errc{} || r.ptr != end || !o.runs || o.runs > 100)
        throw std::runtime_error("Expected --runs 1..100");
    } else
      throw std::runtime_error("Unknown option for " + o.action + ": " + a);
  }
  if ((o.pass == "interleave" || o.pass == "share-shuffles" || o.pass == "prefetch") &&
      (!o.native || !o.nativePasses))
    throw std::runtime_error("Native passes require --march=native without --no-native-passes");
  if (o.pass == "tile" && !o.tiling)
    throw std::runtime_error("--pass tile conflicts with --no-tiling");
  if (o.out.empty()) {
    auto base = fs::absolute("out") / (o.input.stem().string() + "-" + o.action);
    o.out = base;
    for (unsigned i = 2; fs::exists(o.out); ++i)
      o.out = base.string() + "-" + std::to_string(i);
  }
  if (!fs::create_directories(o.out))
    throw std::runtime_error("Choose a new output directory to avoid overwriting results: " +
                             o.out.string());
  return o;
}
} // namespace

int main(int argc, char **argv) try {
  if (argc == 1 || std::string(argv[1]) == "--help") {
    std::cout << help;
    return 0;
  }
  if (std::string(argv[1]) == "--version") {
    std::cout << "llvm-optimizer " OPTIMIZER_VERSION " / LLVM " LLVM_VERSION_STRING "\n";
    return 0;
  }
  auto o = parse(argc, argv);
  llvm::LLVMContext ctx;
  auto m = prepare(o, ctx);
  Report r;
  r.before = ir(*m);
  r.initialCount = instructions(*m);
  r.target = m->getTargetTriple().str();
  if (r.target.empty())
    r.target = "unspecified target";
  save(o.out / "prepared.ll", r.before);
  try {
    if (o.action == "benchmark")
      benchmark(o, *m, r);
    else {
      if (o.pass == "combined")
        combined(*m, "all", r.changes, o);
      else
        custom(*m, o.pass, r.changes, o);
      r.after = ir(*m);
      r.finalCount = instructions(*m);
      save(o.out / "optimized.ll", r.after);
      if (o.action == "build") {
        auto exe = build(o, o.out / "optimized.ll");
        std::cout << "Executable: " << exe.string() << '\n';
      }
    }
  } catch (const std::exception &e) {
    r.error = e.what();
  }
  writeReport(o, r);
  std::cout << "IR instructions: " << r.initialCount << " -> " << r.finalCount
            << "\nReport: " << (o.out / "report.html").string() << '\n';
  if (!r.error.empty())
    throw std::runtime_error(r.error);
  return 0;
} catch (const std::exception &e) {
  std::cerr << "error: " << e.what() << '\n';
  return 1;
}

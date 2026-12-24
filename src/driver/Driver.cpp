#include "Toolchain.h"
#include "optimizer/Optimizer.h"
#include <fstream>
#include <llvm/Config/llvm-config.h>
#include <llvm/IR/Module.h>
#include <llvm/IRReader/IRReader.h>
#include <llvm/Support/Program.h>
#include <llvm/Support/SourceMgr.h>
#include <llvm/Support/raw_ostream.h>
#include <llvm/TargetParser/Host.h>
#include <optional>
#include <stdexcept>

using namespace llvm;
namespace opt {
void promote(Module &);
void save(const fs::path &file, const std::string &text) {
  std::ofstream out(file, std::ios::binary);
  out << text;
  out.close();
  if (!out)
    throw std::runtime_error("Cannot write " + file.string());
}

std::string read(const fs::path &file) {
  std::ifstream in(file, std::ios::binary);
  if (!in)
    throw std::runtime_error("Cannot read " + file.string());
  return {std::istreambuf_iterator<char>(in), {}};
}

// Pass arguments directly to the child. No shell interpolation or quoting.
int execute(const fs::path &program, const std::vector<std::string> &args,
            const fs::path &capture) {
  auto exe = program.string();
  std::vector<StringRef> argv{exe};
  for (auto &arg : args)
    argv.push_back(arg);
  auto out = capture.string() + ".stdout";
  auto err = capture.string() + ".stderr";
  std::vector<std::optional<StringRef>> redirects;
  if (!capture.empty())
    redirects = {StringRef(""), StringRef(out), StringRef(err)};
  std::string message;
  int rc = sys::ExecuteAndWait(exe, argv, std::nullopt, redirects, 60, 0, &message);
  if (rc < 0 || (capture.empty() && rc))
    throw std::runtime_error(program.filename().string() + " failed (exit " +
                             std::to_string(rc) + ") " + message);
  return rc;
}

std::unique_ptr<Module> prepare(const Options &o, LLVMContext &ctx) {
  auto file = o.input;
  if (file.extension() != ".ll") {
    file = o.out / "frontend.ll";
    std::vector<std::string> args{"-S",
                                  "-emit-llvm",
                                  "-O2",
                                  "-Xclang",
                                  "-disable-llvm-passes",
                                  "-fno-discard-value-names",
                                  o.input.string(),
                                  "-o",
                                  file.string()};
    if (o.native)
      args.push_back("-march=native");
    execute(o.cxx ? tools::clangxx : tools::clang, args, {});
  }
  SMDiagnostic diag;
  auto module = parseIRFile(file.string(), diag, ctx);
  if (!module) {
    std::string reason;
    raw_string_ostream stream(reason);
    diag.print("llvm-optimizer", stream);
    throw std::runtime_error(reason);
  }
  verify(*module);
  module->setModuleIdentifier(o.input.filename().string());
  if (o.input.extension() != ".ll")
    promote(*module);
  else if (o.native) {
    Triple host(sys::getDefaultTargetTriple());
    if (module->getTargetTriple().str().empty())
      module->setTargetTriple(host);
    if (module->getTargetTriple().getArch() != host.getArch())
      throw std::runtime_error("--march=native requires host architecture IR");
    // Retain explicit per-function feature constraints on imported IR.
    for (auto &f : *module)
      if (!f.isDeclaration()) {
        f.addFnAttr("target-cpu", sys::getHostCPUName());
        f.addFnAttr("tune-cpu", sys::getHostCPUName());
      }
  }
  return module;
}

fs::path build(const Options &o, const fs::path &file) {
  auto obj = fs::path(file).replace_extension(".o");
  auto exe = fs::path(file).replace_extension(
#ifdef _WIN32
      ".exe"
#else
      ""
#endif
  );
  // llc applies the same machine-code settings to every IR variant.
  std::vector<std::string> args{"-O=2", "-filetype=obj", "-relocation-model=pic", file.string(),
                                "-o",   obj.string()};
  if (o.native)
    args.push_back("-mcpu=native");
  execute(tools::llc, args, {});
  execute(o.cxx ? tools::clangxx : tools::clang, {obj.string(), "-o", exe.string()}, {});
  return exe;
}
} // namespace opt

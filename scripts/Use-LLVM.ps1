# Dot-source this file to add CLANG64 to this PowerShell session only.
param([string] $Prefix = "$HOME\AppData\Local\msys64\clang64")
if (-not (Test-Path -LiteralPath "$Prefix\bin\llvm-config.exe")) {
    if (Test-Path -LiteralPath "C:\msys64\clang64\bin\llvm-config.exe") {
        $Prefix = "C:\msys64\clang64"
    } else {
        throw "Install MSYS2 CLANG64 with LLVM 23 or specify -Prefix. See README.md."
    }
}
$env:Path = "$Prefix\bin;$env:Path"
$env:LLVM_DIR = "$Prefix\lib\cmake\llvm"
$env:CC = 'clang'
$env:CXX = 'clang++'

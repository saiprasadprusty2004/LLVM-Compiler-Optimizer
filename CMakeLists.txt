cmake_minimum_required(VERSION 3.22)
project(LLVMCompilerOptimizer VERSION 1.5.0 LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

find_package(LLVM REQUIRED CONFIG)
message(STATUS "LLVM ${LLVM_PACKAGE_VERSION} from ${LLVM_DIR}")
if(NOT LLVM_VERSION_MAJOR EQUAL 23)
  message(FATAL_ERROR "LLVM 23 is required. Set LLVM_DIR to the LLVM CMake package.")
endif()
function(optimizer_tool var name)
  find_program(${var} NAMES ${name} ${name}-${LLVM_VERSION_MAJOR}
    HINTS "${LLVM_TOOLS_BINARY_DIR}" REQUIRED)
  execute_process(COMMAND "${${var}}" --version OUTPUT_VARIABLE version RESULT_VARIABLE status)
  if(status OR NOT version MATCHES "version ${LLVM_VERSION_MAJOR}\\.")
    message(FATAL_ERROR "Expected LLVM ${LLVM_VERSION_MAJOR} for ${${var}}. Check PATH and LLVM_DIR.")
  endif()
endfunction()
optimizer_tool(CLANG_BIN clang)
optimizer_tool(CLANGXX_BIN clang++)
optimizer_tool(LLC_BIN llc)
configure_file(cmake/Toolchain.h.in generated/Toolchain.h @ONLY)
add_library(optimizer STATIC
  src/passes/ConstantFolding.cpp
  src/passes/Simplify.cpp
  src/passes/DeadCode.cpp
  src/passes/SCCP.cpp
  src/passes/LICM.cpp
  src/passes/StrengthReduction.cpp
  src/passes/Tiling.cpp
  src/passes/Native.cpp
  src/pipeline/Loops.cpp
  src/pipeline/Pipeline.cpp
  src/driver/Driver.cpp
  src/reports/Report.cpp
  src/benchmarks/Benchmark.cpp)
target_include_directories(optimizer PUBLIC include PRIVATE ${CMAKE_CURRENT_BINARY_DIR}/generated)
target_include_directories(optimizer SYSTEM PUBLIC ${LLVM_INCLUDE_DIRS})
separate_arguments(LLVM_FLAGS NATIVE_COMMAND "${LLVM_DEFINITIONS}")
target_compile_options(optimizer PUBLIC ${LLVM_FLAGS})
if(TARGET LLVM AND LLVM_LINK_LLVM_DYLIB)
  target_link_libraries(optimizer PUBLIC LLVM)
else()
  llvm_map_components_to_libnames(libs Core Analysis Passes IRReader Support TransformUtils
    Vectorize ScalarOpts native)
  target_link_libraries(optimizer PUBLIC ${libs})
endif()
add_executable(llvm-optimizer tools/llvm-optimizer/main.cpp)
target_compile_definitions(optimizer PUBLIC OPTIMIZER_VERSION="${PROJECT_VERSION_MAJOR}.${PROJECT_VERSION_MINOR}")
target_link_libraries(llvm-optimizer PRIVATE optimizer)

include(CTest)
if(BUILD_TESTING)
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  optimizer_tool(FILECHECK_BIN FileCheck)
  add_test(NAME integration COMMAND "${Python3_EXECUTABLE}"
    "${CMAKE_CURRENT_SOURCE_DIR}/tests/integration/check.py"
    "$<TARGET_FILE:llvm-optimizer>" "${FILECHECK_BIN}")
  set_tests_properties(integration PROPERTIES TIMEOUT 180)
  add_test(NAME differential COMMAND "${Python3_EXECUTABLE}"
    "${CMAKE_CURRENT_SOURCE_DIR}/tests/differential/run.py"
    "$<TARGET_FILE:llvm-optimizer>" --seed 1500 --count 12
    --require-pass fold --require-pass sccp --require-pass tile --require-pass strength-reduction
    --out "${CMAKE_CURRENT_BINARY_DIR}/differential")
  set_tests_properties(differential PROPERTIES TIMEOUT 300)
  add_test(NAME differential_harness COMMAND "${Python3_EXECUTABLE}"
    "${CMAKE_CURRENT_SOURCE_DIR}/tests/differential/test_harness.py")
endif()

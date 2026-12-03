cmake_minimum_required(VERSION 3.22)
project(qfli_lua_toolchain C)

# Configure this standalone directory, never the product's runtime source graph.
# The caller supplies the final, same-ABI product runtime extracted on Actions.
set(QFLI_LUA_RUNTIME "" CACHE FILEPATH "Exact final product libqfli_lua.so")
option(QFLI_TOOLCHAIN_HOST_TEST "Allow a hosted Linux protocol-test build" OFF)
if(NOT ANDROID AND NOT (QFLI_TOOLCHAIN_HOST_TEST AND CMAKE_SYSTEM_NAME STREQUAL "Linux"))
  message(FATAL_ERROR "Use Android NDK, or explicitly select hosted Linux protocol tests")
endif()
if(ANDROID AND NOT ANDROID_ABI MATCHES "^(arm64-v8a|x86_64)$")
  message(FATAL_ERROR "The extension supports exactly arm64-v8a and x86_64")
endif()
if(NOT IS_ABSOLUTE "${QFLI_LUA_RUNTIME}" OR NOT EXISTS "${QFLI_LUA_RUNTIME}")
  message(FATAL_ERROR "QFLI_LUA_RUNTIME must name the exact final product runtime")
endif()
get_filename_component(QFLI_RUNTIME_NAME "${QFLI_LUA_RUNTIME}" NAME)
if(NOT QFLI_RUNTIME_NAME STREQUAL "libqfli_lua.so")
  message(FATAL_ERROR "Do not substitute a standalone Lua runtime")
endif()

add_library(qfli_product_lua SHARED IMPORTED)
set_target_properties(qfli_product_lua PROPERTIES
  IMPORTED_LOCATION "${QFLI_LUA_RUNTIME}"
  IMPORTED_NO_SONAME TRUE)
add_executable(qfli_toolchain driver.c strict_json.c sha256.c)
set_target_properties(qfli_toolchain PROPERTIES
  OUTPUT_NAME "libqfli_toolchain.so"
  C_STANDARD 11
  C_STANDARD_REQUIRED YES
  C_EXTENSIONS NO
  POSITION_INDEPENDENT_CODE YES
  SKIP_BUILD_RPATH YES)
target_include_directories(qfli_toolchain PRIVATE ../third_party/lua-5.4.8/src)
target_compile_definitions(qfli_toolchain PRIVATE _GNU_SOURCE _FILE_OFFSET_BITS=64)
target_compile_options(qfli_toolchain PRIVATE -fPIE -Wall -Wextra -Wpedantic)
target_link_options(qfli_toolchain PRIVATE -pie
  "-Wl,-z,max-page-size=16384" "-Wl,-z,common-page-size=16384"
  "-Wl,-z,relro,-z,now" "-Wl,--no-undefined")
target_link_libraries(qfli_toolchain PRIVATE qfli_product_lua m ${CMAKE_DL_LIBS})
# No install/copy/strip rule for the imported runtime. Packaging must reuse its bytes.
if(QFLI_TOOLCHAIN_HOST_TEST AND NOT ANDROID)
  enable_testing()
  add_executable(qfli_toolchain_protocol_test test_protocol.c test_driver_unit.c strict_json.c sha256.c)
  set_target_properties(qfli_toolchain_protocol_test PROPERTIES
    C_STANDARD 11 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_include_directories(qfli_toolchain_protocol_test PRIVATE ../third_party/lua-5.4.8/src)
  target_compile_definitions(qfli_toolchain_protocol_test PRIVATE _GNU_SOURCE _FILE_OFFSET_BITS=64)
  target_compile_options(qfli_toolchain_protocol_test PRIVATE -Wall -Wextra -Wpedantic)
  target_link_libraries(qfli_toolchain_protocol_test PRIVATE qfli_product_lua m ${CMAKE_DL_LIBS})
  add_test(NAME qfli_toolchain_protocol COMMAND qfli_toolchain_protocol_test)
endif()

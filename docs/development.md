# Development notes

This document retains developer commands, runtime boundaries, package evidence, and source-layout notes formerly kept in the root README. The root `AGENTS.md` cloud-only policy governs all validation: run builds, tests, analysis, lint, dependency installation, packaging, and artifact inspection only in GitHub Actions.

## Source and toolchain references

This repository is a standalone Git checkout. Operational workflows and manifests use the sibling `../qflistudio-core` checkout. The Dart package identifier remains `qfli_studio_core`, and the shared editor is maintained in `../qflistudio-core/vendor/re_editor`.

The detailed contracts are maintained in Trellis specifications rather than copied here:

- [Application CI and packaging contract](../.trellis/spec/backend/application-ci.md)
- [Lua runtime and debugger contract](../.trellis/spec/backend/lua-toolchain.md)
- [JavaScript, TypeScript, and Shell contract](../.trellis/spec/backend/script-toolchain.md)
- [Browser workspace contract](../.trellis/spec/frontend/browser-workspace.md)
- [Quality and cloud-only validation contract](../.trellis/spec/backend/quality-guidelines.md)

The native source notes are in [`native/README.md`](../native/README.md) and [`native/script/README.md`](../native/script/README.md). The application package history and cloud verification contract are in [`APP_CI.zh-CN.md`](APP_CI.zh-CN.md).

## Runtime and platform notes

The app bundles Lua. Lua source and bytecode run on the same VM version. The Lua bridge resolves relative paths inside each project and does not change the process working directory. `os.exit` returns a script exit status without terminating the app. Cancellation and time limits are cooperative and may not interrupt a blocking native call.

JavaScript and TypeScript use the bundled QuickJS runtime and TypeScript compiler. QuickJS has no Node.js, browser API, timer, network, or filesystem-module bindings. TypeScript checks syntax and compiler options, not project types. Shell uses a system shell and is not a bundled runtime. Lua and QuickJS runs default to 10 seconds and limit each output stream to 1 MiB. The linked toolchain contracts specify other limits and status codes.

Numeric limits retained from the original README are:

| Scope | Limit | Source |
| --- | --- | --- |
| QuickJS heap | 256 MiB per operation | [`qfli_script.c:313`](../native/script/qfli_script.c#L313) |
| QuickJS stack | 2 MiB per operation | [`qfli_script.c:314`](../native/script/qfli_script.c#L314) |
| QuickJS source | 512 KiB per file | [`qfli_script.c:20`](../native/script/qfli_script.c#L20), [`script_toolchain.dart:56`](../lib/script_toolchain.dart#L56) |
| Script project | 256 source files and 8 MiB | [`script_toolchain.dart:289-292`](../lib/script_toolchain.dart#L289-L292) |
| Each output stream | 1 MiB | [`qfli_script.c:19`](../native/script/qfli_script.c#L19), [Lua execution limits](../native/README.md#execution-limits) |
| Lua and QuickJS default run time | 10 seconds | [`lua_toolchain.dart:115`](../lib/lua_toolchain.dart#L115), [`script_toolchain.dart:62`](../lib/script_toolchain.dart#L62) |

Lua does not separately impose the QuickJS heap, stack, or source-file limits. Each Script operation uses a fresh QuickJS runtime. Runs can be cancelled with status 130. A missing backend returns status 127.

Shell discovery checks `/system/bin/sh` or `/bin/sh` on Android and HarmonyOS, and `sh` or `bash` on desktop. A mobile platform may have no usable shell. A Shell project's `input.txt` must be a regular file.

The terminal provides file commands and `lua`/`luac`. It does not support pipes, redirection, command chaining, or variable expansion. Unsupported commands report a reason rather than success. The debugger loads saved source files, pauses at breakpoints, and steps into, over, or out of calls. It reads primitive values without evaluating user expressions or expanding objects. The detailed debugger lifecycle remains in the linked Lua contract.

The Tools tab contains nine product tools: Lua source debugger, Lua syntax check, Lua bytecode inspection, Lua module resolver, Lua string literal conversion, Lua pattern matching, JavaScript syntax check, TypeScript transpile, and Shell syntax check. The module resolver displays `package.path` and `require` dependencies. The bytecode tool displays headers, function prototypes, and constants. The syntax tools do not run user code, the transpiler emits JavaScript, and the Shell checker reports syntax and portability problems. The sidebar remembers its expansion state, and a workspace can open several projects.

The native Lua bridge is bundled with Android, HarmonyOS, Windows, Linux, iOS, and macOS application builds. The iOS and macOS projects compile Lua and Script bridge sources directly. The default MSVC native build does not compile the Script bridge. Web supports browser editing and saving; native execution is unavailable. Browser persistence and its limits are defined in the Browser workspace contract.

## Cloud build and check commands

The following commands are historical runner operations. They are not local instructions. The cloud workflows provision the pinned Flutter SDK and restore dependencies before running the checks.

```text
flutter pub get
flutter analyze
flutter test
```

The Lua native bridge uses CMake and CTest in its host job:

```text
cmake -S native -B native/build/host -G Ninja
cmake --build native/build/host
ctest --test-dir native/build/host --output-on-failure
```

The JavaScript and TypeScript native engine requires GCC 9 or newer, or Clang. A Windows runner can use a separate build tree and compiler path:

```text
cmake -S native -B native/build/script-windows -G Ninja -DCMAKE_C_COMPILER=C:/path/to/gcc.exe
cmake --build native/build/script-windows --target qfli_script_engine
python native/script/test_native.py
```

The command-line tool uses the bundled Lua library. Its command interface is:

```text
dart run bin/qfli_lua.dart run <file>
dart run bin/qfli_lua.dart check <file>
dart run bin/qfli_lua.dart compile <file> [output.luac]
dart run bin/qfli_lua.dart version
```

`examples/hello.lua` is the small desktop example. It prints `sum` and `55`, separated by a tab. The content verifier runs each bundled example and compares its output:

```text
dart run tool/verify_lua_content.dart
```

The full audit has 1,282 locations: 682 Lua locations and 600 JavaScript, TypeScript, and Shell locations. Its Flutter entry points are:

```text
flutter run -t bin/script_acceptance.dart
flutter run -t bin/lua_catalog_audit.dart
```

The second entry point covers Lua only. Both entry points import Flutter material, so `dart run` cannot launch them. The OHOS package audit is a PowerShell script, not a Dart command. [`tools/build_ohos_audit.ps1`](../tools/build_ohos_audit.ps1) builds a HAP and retains a package hash report. Package inspection and device execution are separate acceptance gates.

The OHOS audit requires `GITHUB_ACTIONS=true` and
`RUNNER_ENVIRONMENT=github-hosted` before creating output. It invokes
`ci_app_build.py prepare-ohos-source --output-dir <receipt>/ohos-source` before
its source snapshot and HAP build. This synchronizes and checks the selected
Core receiver, retains its provenance, and generates the canonical capability
rawfile. EntryAbility imports the receiver index for real ArkTS compilation.
The audit retains its standalone HAP inspection; the Apps producer and
downloaded-app verifier additionally compare the standalone HAP and APP's
embedded HAP and require capability bytes from the exact Lua source checkout.
None of these component checks enables OHOS toolchain actions or establishes
the unresolved runtime, input-stage, grant/revoke or device acceptance gates.

## Source layout

```text
lib/          Product editor, toolchain adapters, debugger, and tool pages
native/       Lua and QuickJS native bridges
test/         Flutter tests
bin/          Command-line tool and acceptance entry points
tool/         Content generation and verification
tools/        Build and package audit helpers
assets/       App icon, bundled content, and TypeScript compiler
examples/     Sample programs
scripts/      Documentation checks
android/ ios/ linux/ macos/ ohos/ web/ windows/   Platform projects
```

## Historical verification record

These results retain the former README's historical verification statements. The October 26, 2026 host results and the separately recorded application run below are different records. Neither accepts later source revisions.

- On October 26, 2026, the Flutter host suite passed 373 tests, skipped 1 test, and reported no failed tests.
- The full 1,282-location audit passed its 20 defined host assertions.
- The audit retained 800 historical final-line-feed byte differences. Strict byte comparison did not pass for all 1,282 locations.
- The OHOS native probe reported `not_evaluated`. That run did not produce a new HAP or perform target-device acceptance. The former README recorded no reachable OHOS target device and left full target acceptance open for a fresh run slot.
- The verification processes exited naturally, but final terminal confirmation exceeded the 330-second coordination limit. The full handoff timing check did not pass.
- GitHub Actions run [43954515357](https://github.com/azurekiln2333/qflistudio-lua/actions/runs/43954515357) passed eight application jobs across seven platforms. Both macOS bundles passed deep signature verification with ad-hoc signatures.
- The iOS and OHOS packages in that run were unsigned, and device startup was not verified.
- A complete Windows app build requires Visual Studio. Apple app compilation requires Xcode. A Linux app build requires a Linux environment. The historical Windows host did not run those platform builds. Apple app compilation and runtime validation are recorded separately.
- Android packaging details are recorded in the [native-platform verification task](../.trellis/tasks/10-01-native-platforms/verification.md).

Every later production source change requires a new verification run for that exact source revision. Host checks, package inspection, and target-device execution remain separate evidence. Consult the linked application and toolchain contracts for the current gates.

## Third-party licenses

The application code uses GNU GPL v3.0. Content with a separate license retains that license. The third-party notices are:

- Lua 5.4.8 uses MIT. Its original source and license are under `native/third_party/lua-5.4.8/`.
- QuickJS uses MIT. Its license is `native/script/quickjs/LICENSE`.
- TypeScript 5.9.3 uses Apache-2.0. Its license is [`assets/runtime/TYPESCRIPT-LICENSE.txt`](../assets/runtime/TYPESCRIPT-LICENSE.txt).

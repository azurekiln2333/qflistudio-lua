# Lua Android Toolchain and Core Contract Preflight

## Scope and reviewed source revisions

This is read-only source research for section 4 of the queued `12-02-cross-app-toolchains` task. It records existing Android delivery and shared-core boundaries for Lua. It does not claim implementation, package acceptance, device execution, or CI success.

| Source | Revision reviewed | Notes |
| --- | --- | --- |
| `qflistudio-lua` | `9a92813` detached worktree for app/CMake sources; coordinator checkout was `eb9978e` when CI helper/workflow references were read | The coordinator checkout had in-flight packaging/workflow edits. Do not treat those edits as a published acceptance result. |
| `qflistudio-core` | selected immutable source `8e031313ffc8d531c5a6b4d131f721f35da04c86`; checkout HEAD `b3e5c3f` | Interop API findings below were checked against the selected immutable commit. |
| `qflistudio-next` | `acd233d` | PRD and existing Studio-side OHOS interop references. |
| `qflistudio-java` | `4fb91f8` | Existing Java OHOS receiver reference. |

## Existing Android delivery

The Lua Android project contains one Flutter application module. `android/settings.gradle.kts:26` includes only `:app`; `android/app/build.gradle.kts:1-5` applies the Flutter, Android application, and Kotlin plugins. Its application ID is `com.azurekiln.qfli.script` (`android/app/build.gradle.kts:40`), and `android/app/src/main/kotlin/com/example/qflistudio/c/MainActivity.kt:1-5` only extends `FlutterActivity`.

The current native CMake graph builds a shared Lua bridge, not a command-line executable. `native/CMakeLists.txt:13-17` removes upstream `lua.c` and `luac.c` from `LUA_SOURCES` and builds `qfli_lua_engine` as a library. The CMake test executable at `native/CMakeLists.txt:55-58` is a host test target and is excluded for Android. The vendored upstream source still contains CLI entry points (`native/third_party/lua-5.4.8/src/lua.c:670` and `luac.c:196`), but the current Android graph does not build either entry point as an executable.

The existing Dart CLI is not an Android native CLI. `bin/qfli_lua.dart:6-52` dispatches `run`, `check`, `compile`, and `version` through `LuaToolchain`. `lib/lua_toolchain.dart:137-193` invokes the native shared library through Dart FFI and `Isolate.run`. The terminal also handles `lua` and `luac` within Dart: `lib/lua_terminal_commands.dart:25-41` recognizes those command names and dispatches to the embedded toolchain. A shared library named `liblua.so` is not itself a shell command executable.

The application workflow currently builds Android APKs for `arm64-v8a`, `armeabi-v7a`, and `x86_64`, then an AAB. See `tools/ci_app_build.py:746-781` and the APK collection in `tools/ci_app_build.py:659-681`. These are the language application packages, not the separate toolchain APK required by the queued PRD.

## ABI and 16 KiB page-size inputs

The app pins NDK `27.0.12077973` and passes `ANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON` to its CMake build (`android/app/build.gradle.kts:21,48-51`). The native Android workflow builds the same three ABIs, uses Android API 24, and also sets that CMake option (`.github/workflows/native.yml:127-171`). Its helper inspects Android ELF `PT_LOAD` alignment and rejects a 64-bit native library below 16 KiB (`tools/ci_native_build.py:55-61`).

The Script shared library has an explicit `-Wl,-z,max-page-size=16384` linker option for Android and OHOS (`native/script/CMakeLists.txt:39`). The Lua shared-library target in `native/CMakeLists.txt:17` has no corresponding target-specific page-size option in the reviewed source. This is a source configuration observation, not a claim that a resulting Lua library fails or passes the queued extension gate.

The application package inspector checks every 64-bit Android `.so` `PT_LOAD` alignment (`tools/ci_app_build.py:490-523`) and runs `zipalign -c -P 16` on each APK (`tools/ci_app_build.py:659-681`). These are distinct checks: a new extension executable/library must satisfy the selected ELF requirement, and the APK must satisfy native-library ZIP alignment. The queued toolchain APK scope is exactly `arm64-v8a` and `x86_64` (`12-02-cross-app-toolchains/prd.md`, section 1.1); the existing app's additional ARMv7 ABI is not part of that extension ABI set.

## Existing shared-core interop boundary

The selected core revision already defines an OHOS-oriented interop protocol with `compile`, `run`, and `analyze` actions, error codes, payload limits, path validation, and session fields (`lib/interop/interop_protocol.dart:17-105,284-379`). In this protocol, `analyze` is used for the receiver capability probe; it should not be conflated with a language syntax-analysis action.

The current target catalogue contains Java, C/C++, and Python, not Lua (`lib/interop/interop_targets.dart:47-71,79-98`). The payload source-extension mapping likewise covers Java, C/C++, and Python only (`lib/interop/interop_payload.dart:145-158`). The `InteropProbe` model reports protocol and supported language names but has no supported-action, command-table, toolchain-version, or assets-version fields (`lib/interop/interop_transport.dart:30-63`). The existing method/event transport is OHOS-only (`lib/interop/interop_transport.dart:139-149`); the separate background transport currently accepts Java only (`lib/interop/interop_background_transport.dart:42-44`). Thus these APIs do not yet express the Android extension package catalogue and its `nativeLibraryDir` command dispatch.

The Java OHOS implementation is a reference, not a Lua Android implementation. Java exposes foreground and background `UIAbility` receivers in its `module.json5`, validates requests and copies a granted project archive in `ohos/entry/src/main/ets/interop/InteropReceiver.ets:235-299`, then launches JDK processes through its native adapter (`InteropReceiver.ets:449-534`). Java foreground delivery aggregates output into one final event. Its background receiver uses separate channels and session/cancellation state. Those are platform-specific lifecycle choices and do not establish Android process or stream semantics.

## Freeze decisions before implementation

The following are contract decisions for the designated coordinator to freeze. This report selects no implementation design.

1. **Extension package identity and metadata.** Freeze exact manifest keys and types for protocol, language, toolchain version, supported actions, command-name-to-`.so` mapping, and assets version. Define whether assets also carry a file inventory and integrity hashes. The PRD specifies the values conceptually but leaves field names to the design.
2. **Lua capability scope.** The PRD table says Lua supports `run`. Freeze whether the initial toolchain exposes only `lua`, or also `luac`, `check`, and `compile`. Do not infer cross-app JavaScript, TypeScript, or Shell support from `lib/app_native.dart:33-46`, which lists those extensions for the Lua product app.
3. **Lua source and bytecode compatibility.** Freeze whether `.luac` is accepted and how the extension identifies/validates the VM version. The embedded toolchain runs Lua source or bytecode, but the queued action table does not define a separate compile action.
4. **CLI behavior.** Freeze whether the packaged executable follows upstream Lua CLI semantics or the app's constrained terminal semantics. Specify arguments/`arg`, stdin, working directory, environment, `input.txt`, `os.exit`, stdout/stderr, exit codes, timeout, output limits, and cancellation. `LuaToolchain.cancel()` requests cancellation through a native token; the run future completes separately (`lib/lua_toolchain.dart:137-193`). Do not treat the cancel request itself as confirmed process termination.
5. **Timeout and cancellation results.** The embedded Lua bridge uses a cooperative instruction hook and cannot guarantee interruption of blocking native calls (Lua toolchain spec, cancellation contract). Freeze typed timeout and cancellation outcomes for the cross-app response. Do not derive outcome type from localized error text. The current embedded cancellation status is 130; do not assume Java's 124 timeout mapping is the Lua mapping.
6. **Output transport.** The embedded runner returns buffered result strings; `_embeddedResult` uses `LineSplitter` (`lib/lua_runner.dart:190-208`). Define whether Android forwards output live or after exit, preserve or normalize trailing newlines explicitly, and define chunk boundaries, per-stream limits, and truncation signaling.
7. **Command launch and path.** Freeze how logical commands such as `lua` and `luac` resolve to extracted native-library filenames such as `liblua.so`. Merely adding `nativeLibraryDir` to `PATH` does not make the `lib`-prefixed filename resolve to the logical command. Define executable permission and ensure executables never run from app data directories.
8. **ABI and package gate.** Freeze two-ABI build selection (`arm64-v8a`, `x86_64`), the linker configuration for every executable and dependent library, APK extraction mode, native-library executable path, ELF entry/type/dependency requirements, 16 KiB `PT_LOAD` checks, and APK `zipalign -P 16` checks. Existing shared-library gates cannot validate an executable as a library (`tools/ci_app_build.py:519-523`).
9. **Assets lifecycle.** Define asset layout, version change detection, safe extraction, file replacement policy, and integrity handling. The PRD requires extraction into the main app's private directory but Android 10+ executable restrictions mean that directory cannot host executable files; only assets/data belong there.
10. **Process ownership.** Define process-tree cancellation and the event that confirms termination before the main app reports a cancelled run. Keep actual output and exit status separate from a cancellation request.
11. **Core API boundary.** Decide whether Android gets a separate transport/API from the OHOS `Want` transport or a platform-neutral runner contract with platform-specific transports. Keep package discovery, signing identity verification, capability negotiation, assets preparation, and command invocation represented without weakening existing OHOS caller/session/path checks.
12. **Release identity and acceptance.** Freeze debug-package trust rules, release certificate equality checks, missing-package UX/link behavior, `androidToolchain` manifest fields, APK artifact glob, and central-signing integration. The initial product app APK remains a separate installable app with its own icon and editor.

## Status boundary

This note records source inspection only. No Android extension module or CLI target was implemented here. No local build, test, helper, lint, or analysis command ran. No Actions job or device/emulator acceptance is claimed.

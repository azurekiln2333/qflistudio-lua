# OHOS Lua adapter boundary

## Scope and evidence status

This note records the Lua-owned integration boundary introduced by Next amendment 1 at `a22773e89f6a04bfcb3006342c10da84fd1217cb` and retained by amendment 3 at `2ceb001003b4185b01544242116bb7fb0d07e1e4`. It is source-backed planning, not implementation or acceptance. Core subsequently delivered source candidate `009fbc3c23860780f9383a4c994fa95b3334b6b8`, but no accepted merged-green handoff. Core confirmed that preparation ports required typed deadline/stop notification; revised source receipt `b8c1de9dd40f3c1bf68f251aae3ace90e34f89f5` is delivered for Lua source review, with accepted green delivery pending. Unsettled preparation must retain session ownership. Artifact publication must follow the synchronous `startRuntime` ownership-handle return. Keep Lua's selected Core pin at `8e031313ffc8d531c5a6b4d131f721f35da04c86`; OHOS cross-app execution remains unavailable until the accepted shared handoff is integrated.

## Existing Lua runtime surface

The current owner runtime is the embedded Lua FFI, not a standalone ArkTS receiver runtime:

- `lib/lua_toolchain.dart:137-194` exposes `LuaToolchain.startRun(...)`. It validates the entry/project/argv strings, allocates a native cancellation token, runs `_invokeNative` in `Isolate.run`, frees the token when the result future completes, and returns `LuaExecution` with a result future and cancellation callback.
- `native/src/qfli_lua.h:14-20,34-75` defines `QfliLuaResult` with `status`, `output`, `error`, and explicit `size_t` byte lengths. Its existing exports include token creation/cancellation/free, `qfli_lua_run_with_token`, `qfli_lua_run_with_argv`, compile/check APIs, and result cleanup.
- `lib/lua_toolchain.dart:9-20,416-428` mirrors pointer-sized result lengths and decodes the exact output/error byte ranges as UTF-8 with malformed-byte replacement. This is not a raw-byte-to-callback API. The frozen contract permits bounded safe UTF-8 output, so an adapter may forward the resulting text with UTF-8-safe chunking. It must preserve newline characters and must not use `LineSplitter`, trimming, or newline normalization.
- The product runner currently uses `LineSplitter` in `lib/lua_runner.dart:185-217`. That path is unsuitable for the contract's newline-preserving callback text and should not be reused as the receiver adapter's output conversion.
- Native output capture is bounded (1 MiB per stream in `native/src/qfli_lua.c`, `MAX_OUTPUT` and the output append path). This limit is independent of the OHOS final-callback text cap. The adapter must report truncation when limiting callback text rather than silently implying the full captured output was delivered.

These facts describe the existing embedded API only. They do not prove that it is linked or callable from the shared OHOS receiver lifecycle.

## Input boundary and session-owned overlay

The native runtime has no request-stdin argument. `install_run_input` in `native/src/qfli_lua.c:471-521` resolves `input.txt` beneath the supplied project directory, requires an ordinary file when present, opens it for that Lua state, maps a missing file to an owned null-device stream, and leaves host stdin untouched. The repository contract states the same per-state input behavior in `.trellis/spec/backend/lua-toolchain.md:32-37`.

A receiver-owned overlay is a viable way to satisfy explicit `stdinPresent` without modifying the caller's project, subject to the Core handoff exposing a safe staged project root and session lifetime:

1. Core validates and materializes the authorized request payload into its receiver-owned session tree.
2. For `stdinPresent=true`, the owner adapter writes the supplied finite bytes to that session tree's root `input.txt` as a regular file, including a zero-byte file for explicit empty input, then invokes the existing FFI with that session project root.
3. For `stdinPresent=false`, the adapter supplies no request bytes and leaves the staged project's own `input.txt` in place. If it is absent, existing FFI behavior gives immediate EOF.
4. The original caller project and source payload are never edited. If the payload already contains `input.txt`, explicit request input must take precedence only in the private session copy; Core must define safe replacement/ownership semantics. Do not follow a link or overwrite a path outside the session tree.
5. Keep the session tree alive until the native result future completes and runtime-owned files are closed. A cancellation request alone is not a cleanup signal.

This design is conditional, not an agreed Core API or proven transport path. If Core cannot provide an owned project root and bounded request bytes to the owner adapter, the input contract is blocked; do not fall back to the caller's original project or inherited stdin.

## Output, timeout, and cancellation gaps

### Output

The C result exposes output/error lengths, and Dart decodes those bytes with replacement for malformed UTF-8. That allows a bounded, valid-UTF-8 final text representation but cannot preserve malformed original byte sequences exactly. The OHOS contract allows bounded safe UTF-8; it requires preserving newline content rather than converting output to lines. The owner adapter needs an explicit truncation result for the single bounded terminal callback and must preserve stdout/stderr distinction according to the shared result API. The existing line-splitting product terminal is not that API.

### Timeout

`native/src/qfli_lua.c:253-263` checks cancellation and elapsed time in a cooperative VM instruction hook. A timed-out VM raises a Lua error. The ordinary result path maps that failure to status 1 (`:667-677`); the public result does not distinguish timeout from an ordinary runtime error with a typed reason. The frozen OHOS contract requires a timeout outcome and exit code 124. Neither the adapter nor Core may infer timeout by matching diagnostic text. A typed timeout source is required, such as a reviewed native result reason or a Core-owned session deadline outcome tied to the request lifecycle.

### Cancellation and stop confirmation

`LuaExecution.cancel()` only sets the native token (`lib/lua_toolchain.dart:188-194`); its returned future does not await VM completion. Native code observes the token from the cooperative hook, then returns status 130 (`native/src/qfli_lua.c:253-257,606-609,674-677`). Blocking native I/O, external calls, or hook replacement can delay or prevent that observation; see `.trellis/spec/backend/lua-toolchain.md` cancellation contract. The actual completion observation is `LuaExecution.result`, not the cancellation callback.

The adapter must keep the session and input tree owned until `result` completes and cleanup has finished. It cannot report `confirmedStop=true` when only the token was set. If a request cannot be stopped and cleanup cannot be confirmed, report the contract's unconfirmed state. Core owns receiver generation/busy state, cancel-request correlation, readiness/mailbox behavior, callback delivery and the final confirmation policy. The Lua adapter owns only invoking Lua and reporting actual runtime completion; it must not add another receiver session table or duplicate the protocol.

## Required Core handoff before wiring

Obtain and review all of the following from the Core owner before changing Lua OHOS registration or declaring an OHOS action:

1. A fixed immutable Core implementation commit with its required hosted checks green, plus an owner receipt naming the actual exported Dart and ArkTS/receiver integration APIs. The contract commit is not the implementation pin.
2. The shared receiver source path, registration mechanism for a Flutter-based language app, and the exact callback/dispatch seam for a validated Lua request. It must cover cold start, warm `onNewWant`, readiness, one-entry mailbox, busy response, and one terminal callback without Lua reimplementing these mechanisms.
3. The owner-facing request shape after Core authentication and negotiation: selected Lua action/profile, validated entry, bounded payload/session root, `stdinPresent` and its bytes, request deadline, generation/session identity, and the lifetime/cleanup ownership of staged files and URI grants.
4. The session control/result API: how Lua receives cancellation, how the caller awaits actual runtime completion, how timeout is distinguished from user cancellation without parsing text, and what evidence permits `confirmedStop=true`.
5. The exact terminal mapping and output contract: bounded UTF-8 text, newline preservation, stdout/stderr semantics, truncation indicator, structured result fields, and artifact-grant path if an OHOS compile action is advertised.
6. The canonical capability codec/catalog integration and the Lua OHOS profile actually delivered by Core. Until that profile is validated and the owner adapter is accepted, the Lua OHOS action set remains unavailable. Do not treat the old `8e031313...` interop client or a local source declaration as the amended receiver API.

Core owns receiver authentication, system caller identity, session binding, URI grants and extraction validation, readiness/mailbox, generation/busy/cancel state, deadline delivery, and terminal callback integrity. Lua owns only the Lua runtime action adapter, the safe session-local `input.txt` overlay if the Core staging API supports it, and truthful runtime results.

## Integration questions for root/Core

- Which exact Core commit and exported APIs will language owners consume, and what is the hosted-green handoff receipt?
- Does the receiver expose the validated session project root and explicit stdin bytes to a Dart owner adapter, with a lifetime that extends until actual runtime completion?
- May the Lua adapter create or replace `input.txt` only inside that private staged project when `stdinPresent=true`, including explicit empty input? What collision policy applies when the payload already contains `input.txt`?
- Which typed result/control path distinguishes request timeout (124) from user cancellation (130), and what Core/runtime observation authorizes confirmed stop?
- Is Lua's initial OHOS profile expected to include both the frozen run and compile operations, or must it remain run-only until output-artifact grant integration is delivered?

No source, schema, capability, or pin changes are made by this note. No local build, test, analyzer, helper, Git mutation, Actions query, or artifact operation was performed. These findings are ready for root review and commit; they are not implementation or acceptance evidence.

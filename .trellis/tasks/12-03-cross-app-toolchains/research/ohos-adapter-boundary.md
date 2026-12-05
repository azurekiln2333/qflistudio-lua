# OHOS Lua adapter boundary

## Scope and evidence status

This note records the Lua-owned integration boundary introduced by Next amendment 1 at `a22773e89f6a04bfcb3006342c10da84fd1217cb` and retained by amendment 3 at `2ceb001003b4185b01544242116bb7fb0d07e1e4`. The current Next contract is amendment 5 at `67b384e0be946af43796852ceb920f15ee0b5c42`, design blob `40c81bc0e2da3c9339ecaab8c0069627d92c637a`. This note records source evidence and pending Lua integration obligations.

Reviewed immutable Core source objects retained as historical mapping provenance:

- `b8c1de9dd40f3c1bf68f251aae3ace90e34f89f5` is the implementation source candidate. It changes `interop/ohos/receiver/v1/{index,receiver_host,session_registry,types}.ets` and `tool/interop/tests/receiver/host.test.ts`.
- `080ba8b8494871396beab8b12f0721f74963bbea` contains the implementation and corrected guide. `docs/interop-toolchains.md` and `.trellis/spec/backend/toolchain-interop.md` document the same lifecycle. Read the guide for intent and the implementation for exact members.

Source review of these two commits is complete. Core subsequently accepted merge `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524` in receipt commit `0fff0893c8faee2d2a6f72d5c703d5d9acdbe74a`. Its `.trellis/tasks/12-03-cross-app-toolchains/research/accepted-merge-receipt.md` has blob `2adbaa469ba2178c3a903ff133572d4a7ddf1ad5`. The committed receipt records Core run `47254204593`, attempt 1, with 9/9 successful jobs and consumer run `47254204633`, attempt 1, with 2/2 successful jobs checking out the accepted merge. These are owner receipts read from the exact local Git object.

This resolves the missing accepted Core source handoff. The receipt does not authorize a consumer pin wave or prove OS identity injection, URI grants, runtime stop, preview lifetime, device execution, signing or release promotion. On December 4, the user continued the coordinator's concrete proposal to replace historical pin `8e031313ffc8d531c5a6b4d131f721f35da04c86` with `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`. This separately authorizes the consumer selection. New exact-head Lua CI for the pin wave remains pending. Unsettled preparation must retain session ownership. Artifact publication is accepted only after the synchronous `startRuntime` handle returns. Keep the OHOS action profile empty until the accepted handoff is integrated and validated.

## Current delivery status

- Source review: complete for `b8c1de9` (implementation) and `080ba8b` (guide).
- Accepted Core source handoff: received for merge `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`, with the committed hosted-green receipt above. The December 4 consumer selection has separate user authorization.
- Lua platform/runtime bridge: not implemented. No Dart owner adapter, no ArkTS registration, no Flutter<->receiver seam exists in this repository.
- OS stage/grant ports: not implemented. Nothing in this repository implements `ReceiverProjectStage`, grant read, finite-input preparation, or artifact grant publication.
- Core host typed effects: the host maps its latched deadline reason to exit code 124 and cancellation/disposal to 130. This does not establish a new native ABI requirement. The adapter must preserve that authoritative deadline and report real completion without parsing diagnostic text.
- Selected Core pin: `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`. New exact-head Lua CI remains pending.
- OHOS action profile: remains empty.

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

A receiver-owned overlay satisfies the reviewed source contract for Lua's `request-preferred-project-input-file-fallback` policy. Core supplies the stage/input interfaces; the Lua platform adapter must implement their actual storage and runtime connection:

1. Core validates the authorized request inventory and calls the adapter's stage ports to materialize it into the owned session tree.
2. For `stdinPresent=true`, the owner adapter writes the supplied finite bytes to that session tree's root `input.txt` as a regular file, including a zero-byte file for explicit empty input, then invokes the existing FFI with that session project root.
3. For `stdinPresent=false`, the adapter supplies no request bytes and leaves the staged project's own `input.txt` in place. If it is absent, existing FFI behavior gives immediate EOF.
4. The original caller project and source payload are never edited. If the payload already contains `input.txt`, explicit request input takes precedence only in the private session copy. The stage port must replace it safely without following links or writing outside that tree.
5. Keep the session tree alive until the native result future completes and runtime-owned files are closed. A cancellation request alone is not a cleanup signal.

The reviewed Core API exposes the owned project root, bounded request bytes and session lifetime. The Lua ArkTS-to-Dart/native bridge and stage implementation remain undelivered. Do not fall back to the caller's original project or inherited stdin while those integrations are absent.

## Output, timeout, and cancellation gaps

### Output

The C result exposes output/error lengths, and Dart decodes those bytes with replacement for malformed UTF-8. That allows a bounded, valid-UTF-8 final text representation but cannot preserve malformed original byte sequences exactly. The OHOS contract allows bounded safe UTF-8; it requires preserving newline content rather than converting output to lines. The owner adapter needs an explicit truncation result for the single bounded terminal callback and must preserve stdout/stderr distinction according to the shared result API. The existing line-splitting product terminal is not that API.

### Timeout

`native/src/qfli_lua.c:253-263` checks cancellation and elapsed time in a cooperative VM instruction hook. A timed-out VM raises a Lua error. The ordinary result path maps that failure to status 1 (`:667-677`); the public result does not distinguish timeout from an ordinary runtime error with a typed reason. The reviewed Core host now provides a typed, latched session deadline and maps it to exit code 124. Its `stop()` path also rechecks the deadline when completion arrives after a delayed timer. The adapter must make that host deadline authoritative and prevent an earlier untyped native timeout from winning as ordinary status 1. Neither the adapter nor Core may infer timeout by matching diagnostic text. This integration requirement does not by itself require a new native result ABI.

### Cancellation and stop confirmation

`LuaExecution.cancel()` only sets the native token (`lib/lua_toolchain.dart:188-194`); its returned future does not await VM completion. Native code observes the token from the cooperative hook, then returns status 130 (`native/src/qfli_lua.c:253-257,606-609,674-677`). Blocking native I/O, external calls, or hook replacement can delay or prevent that observation; see `.trellis/spec/backend/lua-toolchain.md` cancellation contract. The actual completion observation is `LuaExecution.result`, not the cancellation callback.

The adapter must keep the session and input tree owned until `result` completes and cleanup has finished. It cannot report `confirmedStop=true` when only the token was set. If a request cannot be stopped and cleanup cannot be confirmed, report the contract's unconfirmed state. Core owns receiver generation/busy state, cancel-request correlation, readiness/mailbox behavior, callback delivery and the final confirmation policy. The Lua adapter owns only invoking Lua and reporting actual runtime completion; it must not add another receiver session table or duplicate the protocol.

## Source-only mapping to `b8c1de9` / `080ba8b`

This section maps the reviewed source APIs to Lua adapter obligations. The interfaces are present in Core source; their Lua platform implementations and hosted Lua integration acceptance remain outstanding. Core-relative paths below refer to the historical implementation and guide objects listed above.

### Shared preparation control (required on every preparation port)

`ReceiverPreparationControl` is exported from the public `interop/ohos/receiver/v1/index.ets`. The host creates exactly one control per admitted session and shares it with identity lookup during preparation, `createStage`, `readArchive`, `materialize` and `prepareInput`. Shape, as implemented in `types.ets` and constructed in `session_registry.ets`:

- `deadlineMs` — the original absolute monotonic deadline `receivedAt + timeoutMs`. Readiness waiting and all preparation consume the same budget.
- `stopReason()` — returns the first latched reason or `null`, and rechecks the deadline even when the timer callback is late.
- `onStop(listener)` — first refreshes the deadline, then delivers the first latched reason once; a listener added after stop is called immediately; listener exceptions are isolated; the returned unsubscribe is idempotent.

Requirements for the Lua adapter implementation:

1. `createStage(binding, control)` — control is mandatory. On cancellation or failure before returning a stage, quiesce I/O and clean partial allocations before rejecting, or return the owned stage so the host can release it. Never abandon partial stage state.
2. `readArchive(uri, flags, control)` — control mandatory; the Promise settles only after copy I/O quiesces, including on stop.
3. `materialize(files, control)` — control mandatory; settles only after writes quiesce.
4. `prepareInput(input, control)` — control mandatory; settles only after I/O quiesces; never uses inherited or global stdin.
5. Never race a stop notification against live I/O. The host latches the reason and notifies first, then awaits preparation settlement before cleanup.

### Identity lookup with optional control

`ReceiverPorts.readOwnIdentity` is a required port. Its `control?: ReceiverPreparationControl` argument is optional because handshake, rejection and final-reply identity reads are not session preparation. Every identity lookup stays bounded even without a control. With a control supplied, the adapter honors stop and settles only after its lookup I/O quiesces.

### Owned finite input

`ReceiverFiniteInput` carries `stdinPresent`, `bytes`, optional `policy`, `fallback`, `overlay` and `eof`. The host always sets `eof: true` and never synthesizes an omitted stdin policy. The overlay, when requested, stays inside `projectRoot`. For Lua's declared request-preferred policy, the existing FFI input behavior described above maps to these requirements:

1. `prepareInput` writes the bounded request bytes into the session-owned stage, including a zero-byte file for explicit empty input.
2. `stdinPresent=false` supplies no request bytes and leaves the staged project's own `input.txt` in place; if absent, the existing FFI gives immediate EOF.
3. No inherited or global stdin, and no edit to the caller project outside the owned stage.

### Artifact publication after the synchronous handle

`startRuntime` returns `ReceiverRuntimeHandle` synchronously, before any native asynchronous start. Artifact publication is accepted only after that call returns the handle. `ReceiverExecutionContext.publishArtifacts` rejects when called inside `startRuntime`, and it also rejects when the session is not owned, not live, not bound, or not dispatched. Adapters publish from a later continuation, await the grant, then settle completion. Successful compile requires an accepted program artifact such as `lua-bytecode`.

The Next owner records the ordinary-app grant/revoke route as unsupported at `209aaa793e80914ac02382eb03479066d70074e8` in `.trellis/tasks/12-02-cross-app-toolchains/research/ohos-grant-revoke-owner-gate-review.md`, blob `91f69ac8bcb6b07105dda1caaefd26bdcbe92b3d`. Core's `payload_grants.ets` recovers and sweeps prior records before checking the epoch for a new grant. A matching epoch preserves the original 900000 ms deadline across restart. Epoch loss requires revocation before deleting owned data and removing the record. A rejected revoke retains the record for retry. Lua must reject new publication before creating a grant until the owner proves this route on the supported OS versions.

### Actual settled stop and release

- `ReceiverRuntimeHandle.stopAndRelease(reason)` returns `ReceiverStopOutcome { runtimeStopped, resourcesReleased }`. Both flags must be true.
- `ReceiverProjectStage.release()` takes no control, is idempotent, and settles only after actual cleanup of the input grant, finite input and complete owned stage.
- Confirmed stop requires runtime stopped, resources released and successful stage release together. In `receiver_host.ets`, stage release is attempted only when both runtime flags are true; otherwise the stage and its lease are retained.
- Runtime completion triggers the host's stop/cleanup path; it alone is not cleanup confirmation. `previewReady`, focus and pause are nonterminal and do not complete a session.
- A stop request or timeout alone never frees the busy slot. Uncooperative preparation retains it.
- For Lua, `LuaExecution.cancel()` setting the native token is not stop confirmation. The adapter returns true runtime/resource flags only after `LuaExecution.result` and its owned runtime cleanup complete. Core separately awaits stage release before declaring `confirmedStop` and releasing the busy slot.

At accepted Core `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`, `ReceiverProjectStage.release(): Promise<boolean>` owns cleanup of the input grant, finite input and stage. A false result or rejection leaves the session and busy slot owned for retry, including after partial cleanup. Lua must establish input release on the actual SDK route independently of artifact revocation. For unrestricted Lua runs, the frozen contract also requires the supervisor to acknowledge process-tree cleanup. The embedded VM's result joins that invocation only.

### Typed reason mapping, and what it does not establish

The host latches the first `ReceiverStopReason` from deadline, cancellation/disposal, runtime completion or error. `ReceiverRuntimeOutcome.reason` contains only `completed`, `program_exit`, `close` and `receiver_error`; it has no timeout/cancel member. Timeout-versus-cancellation therefore comes from the host's latched reason, not from that runtime enum or diagnostic text. The host maps timeout to 124 and cancellation/disposal to 130, then reports confirmed or unconfirmed stop according to actual cleanup. A reviewed Lua bridge must preserve this ordering while retaining the current FFI's cooperative cancellation limitations.

## Authorized consumer selection and remaining Lua integration

The source APIs above answer the preparation, input and lifecycle seam questions. The following delivery work remains:

1. Root applies the December 4 authorized consumer selection consistently and obtains new exact-head Lua Apps, Native and Quality evidence, including both downloaded-payload verifiers. The accepted Core source handoff supplies separate source evidence.
2. Lua integrates `createInteropReceiverHost` and its `onColdStart`, `onWarmWant`, `requestCancel`, `onReady` and `dispose` methods with the real OHOS ability lifecycle. Core supplies the receiver state machine; Lua must not duplicate its mailbox, session table or callback protocol.
3. Lua implements the platform-to-Dart/native runtime bridge and the actual OS identity, stage/input and grant ports. Core does not provide a Flutter bridge implementation. The ports must satisfy bounded I/O, safe session-local input replacement, publication and cleanup contracts above.
4. Hosted integration proves real Lua completion, deadline/cancel ordering, unconfirmed-stop ownership, newline-preserving bounded text and explicit truncation. Token-setting completion alone is insufficient.
5. Canonical capability integration advertises only accepted actions. Keep the OHOS profile empty until validated. Compile additionally requires the real artifact-grant path and its hosted proof.

Core owns authentication/identity validation, session binding, payload/grant policy, readiness/mailbox, generation/busy/cancel state, deadline delivery and terminal callback integrity. The Lua platform adapter supplies real OS identities, read grants, storage and runtime operations through those ports. It owns safe session-local `input.txt` preparation and truthful runtime results.

This note records reviewed source contracts, the accepted Core source receipt, the authorized consumer selection and remaining integration obligations. It establishes no Lua platform/runtime acceptance. PR #2 remains draft.

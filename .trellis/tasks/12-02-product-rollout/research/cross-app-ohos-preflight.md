# Lua OHOS cross-app receiver preflight

## Scope and status

This is completed read-only preflight research for Lua's OHOS receiver and
capabilities contribution to the sibling
`qflistudio-next/.trellis/tasks/12-02-cross-app-toolchains/prd.md`, sections 2–4.
Android executable delivery and the shared Dart/Studio bridge survey belong to
Pi p2. The findings were exchanged with p2 and the Lua coordinator through Herdr.

This record does not implement the queued feature, approve a protocol design,
or establish runtime, build, device, security or acceptance results. No contract
freeze from `w6D:p1` was received during this preflight. Implementation must wait
for that coordinator's frozen contract and shared-core receiver API.

## Source revisions

The following checkout HEADs identify the sources referenced below. Read-only
Git inspection at recording time reported no changes in the cited source paths.
This is scoped provenance, not a clean-workspace or execution-validation claim.

| Repository | Source revision |
| --- | --- |
| qflistudio-lua | `7733d3ed137c60e1f01325e36327f002248bd105` |
| qflistudio-java | `02d41a3215aa5ee79f3f49715a401d70532ce2c4` |
| qflistudio-core | `b3e5c3f35d985647e281d65bc3474e9ea4e084f7` |
| qflistudio-next | `acd233d91ccd0238a31875f78cf0733b54c39278` |

The core checkout HEAD is research provenance only. Lua's approved active core
pin remains `8e031313ffc8d531c5a6b4d131f721f35da04c86`. This report authorizes no
core-pin change, sibling edit or adoption of another checkout's unselected code.
All file/line anchors below refer to the repository revisions in this table.

## Current Lua receiver boundary

- `ohos/entry/src/main/module.json5:14–35` exports only `EntryAbility` with the
  home skill. It declares no interop request ability or action.
- `ohos/entry/src/main/ets/entryability/EntryAbility.ets:24–42` owns the window
  lifecycle and Flutter engine/plugin registration. Its handler at `:45–91`
  exposes local platform, picker, sharing and startup operations, not Want
  request dispatch or qfli-interop channels. It has no `onCreate`/`onNewWant`
  request handler.
- `ohos/entry/src/main/cpp/CMakeLists.txt:4–7` imports the common native project.
  The existing Lua runtime adapter is Dart FFI, not an ArkTS NAPI runner:
  `lib/lua_toolchain.dart:137–193` starts an isolate and owns a cancellation token.
- Preserve the existing Flutter registration, startup behavior and local
  picker/share calls. `EntryAbility.ets:21–22,53–66` explicitly rejects online
  agreement/URL operations with `OFFLINE_ONLY`. The current permission list at
  `module.json5:36–45` contains clipboard access, not Internet access. Copying
  Java's receiver must not copy its Internet permission or weaken this boundary.

A future integration needs the frozen shared receiver registration, exported
ability/action and request lifecycle. A cold request needs a defined dispatch
point after receiver/engine readiness. A warm request needs `onNewWant` handling
and explicit busy/session ownership. Java's plain `UIAbility` cannot directly
call the existing Lua Dart FFI adapter. The freeze must select a shared ArkTS
shim plus Dart runner/ready mailbox, or explicitly authorize another adapter.

## Lua-specific decisions required at contract freeze

### Capabilities and entry formats

The queued PRD lists Lua's reference action as `run`. Start from the agreed Lua
capability rather than advertising every product feature. The standalone profile
also supports `.luac`, `.js`, `.mjs`, `.ts` and `.sh`
(`lib/app_native.dart:30–46`), but those extensions do not automatically become
cross-app language/action declarations.

Freeze whether the initial receiver accepts only `.lua`, also accepts `.luac`
with a matching VM version, or exposes additional actions/languages. Lua already
has local check/compile APIs (`lib/lua_toolchain.dart:197–239`); their existence
alone does not select cross-app compile/check capabilities. Java uses `analyze`
as its capability probe (`InteropAbility.ets:108–110`), not as Lua syntax analysis.
Define capability language/action/version fields and keep their meaning aligned
with Android metadata without silently widening either platform's feature set.

### Stdin and session files

Lua reads the project's regular `input.txt` through both `io.stdin` and
`io.read`; a missing file supplies EOF
(`native/src/qfli_lua.c:471–521`, `.trellis/spec/backend/lua-toolchain.md:32–37`).
The request separately carries a bounded stdin string. Freeze precedence when
both request stdin and payload `input.txt` exist, empty-stdin versus missing-input
semantics, and exact UTF-8/newline handling. Any materialization belongs in the
receiver-owned session tree, not the caller's original project or global stdin.

### Output and event delivery

`LuaToolResult` exposes complete captured output/error strings
(`lib/lua_toolchain.dart:80–89`), and `startRun` returns them after native execution.
The current product runner emits lines only after that result and uses
`LineSplitter` (`lib/lua_runner.dart:190–208`). It is not a live-output interface
and does not preserve exact trailing-newline structure through those line streams.

Freeze buffered versus live delivery, stdout/stderr separation, ordering,
UTF-8-safe chunking and explicit truncation/overflow behavior. The native cap is
1 MiB per stream (`native/src/qfli_lua.c:31,169–176,193–212`). A small OHOS event
budget must not silently trim that result. Use the raw result strings where the
contract requires preserved output rather than inferring bytes from UI lines.

### Cancellation, deadlines and status mapping

`LuaExecution.cancel()` only requests cancellation
(`lib/lua_toolchain.dart:94–100`). The token remains owned until the native result
completes, then is freed (`:177–193`). Completing `cancel()` is not confirmation
that execution and cleanup ended. Define the terminal acknowledgement and retain
session files until the actual execution owner finishes.

Native timeout raises an error at `native/src/qfli_lua.c:253–262`; the normal run
maps that through `set_error_bytes` to status `1` (`:122–132,667–677`). An observed
cancellation maps to `130` (`:606–609,676`). Do not assume Lua already returns a
structured timeout status `124`. Freeze an explicit timeout-versus-run-failure
mapping instead of classifying localized error text.

The existing execution hook is cooperative. Blocking native I/O, external
commands and hook manipulation retain the limitations documented in
`.trellis/spec/backend/lua-toolchain.md:226–228`. Freeze foreground/background
scope, deadline ownership, cancellation confirmation and failure behavior
without promising a hard stop from the current token API. Lua is an embedded
interpreter, not an OS sandbox; payload containment does not confine arbitrary
executed Lua code to the copied project.

## Java reference findings, not a reusable Lua contract

Java anchors in this report use these files under the Java revision above:

- `ohos/entry/src/main/ets/interop/InteropAbility.ets`
- `ohos/entry/src/main/ets/interop/InteropReceiver.ets`
- `ohos/entry/src/main/ets/interop/InteropBackgroundAbility.ets`
- `ohos/entry/src/main/ets/interop/InteropBackgroundRunner.ets`

- **Lifecycle:** `InteropAbility.ets:27–45` parks a cold Want until window
  readiness and handles a reused singleton's new Want. Its comments explain the
  early-response lifecycle race. The shared receiver needs this cold/warm/busy
  behavior while selecting its own Lua/Flutter registration boundary.
- **Caller identity:** foreground `InteropReceiver.ets:167–169` validates the
  claimed `callerBundle`. Background `InteropBackgroundAbility.ets:211–214`
  additionally checks the platform's `ohos.aafwk.param.callerBundleName`. The
  shared contract must require actual caller authorization, fixed callback
  identity and session/token validation, not treat a claimed parameter as proof.
- **Payload restore:** `InteropReceiver.ets:235–303` copies a granted ZIP into
  receiver cache, decompresses at `:266`, then validates restored names and sizes
  at `:284–303`. These are the observed check positions, not proof of safe
  extraction. Freeze pre-write traversal/link/duplicate/size rules, canonical
  session containment and stale/active-session ownership before reusing that
  pattern. Do not clean or replace another active session's files.
- **Execution:** `InteropReceiver.ets:449–540` invokes the JDK-specific
  `startJava`/`pollJava`/`cancelJava` adapter. It is not a Lua backend.
- **Foreground output:** `InteropReceiver.ets:313–345,472–475` explains why the
  foreground route sends one final event. `formatAggregate` at `:544–554`
  trims, merges and tail-truncates output. It is not a byte-preserving template
  for Lua stdout/stderr.
- **Separate background path:** `InteropBackgroundAbility.ets:32–47,91–143`
  has distinct lifecycle gates. `InteropBackgroundRunner.ets:34–124` handles an
  early cancellation subscription; `:155–205` owns event sequencing/chunking.
  Choosing the foreground receiver does not select background streaming or prove
  confirmed Lua cancellation. The freeze must name the intended transport scope.

## Follow-up boundary

Core owns the shared receiver and capability model; next owns the frozen
protocol, routing and caller behavior. Lua owns its eventual product registration
and runtime adapter. Pi p2 separately reported the missing Lua target/entry
mapping and Studio probe/allowlist assumptions. This report does not duplicate
Android packaging or choose core/next changes.

After the freeze, plan hosted protocol/path fixtures for the actual shared
receiver and Lua adapter, including cold/warm/busy requests, caller rejection,
stdin precedence, output limits and real terminal acknowledgement. OHOS device
lifecycle/Want grants and blocking-call behavior remain separate user-device
verification items. These are proposed coverage needs, not authored or passing
tests.

Only this research record was written. No source edit, new task, implementation,
build/test/lint/helper execution, dependency installation, Actions polling,
artifact download or Git mutation was performed for this recording step.

# Lua-owned implementation boundary

## Normative inputs

Read Next Git object `67b384e0be946af43796852ceb920f15ee0b5c42` directly.
Its design blob is `40c81bc0e2da3c9339ecaab8c0069627d92c637a`.
Amendment 5 defines decoded Android lease package names and A46 stages.
Amendment 4 at `bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd` retains
decoded opaque engine/archive/artifact IDs. Its predecessor,
amendment 3 at `2ceb001003b4185b01544242116bb7fb0d07e1e4`, specifies
capability canonical bytes and queryModes, compiled-driver
ABI admission and semantic escaped NUL. Its predecessor amendment 2,
`9e74ae678acf87573700161c38bc83e4aa09334f`, retains the Android parser and
snapshot boundaries. Amendment 1 at
`a22773e89f6a04bfcb3006342c10da84fd1217cb` retains OHOS and release records.
The normative files are `design.md`, `implement.md`,
`research/capability-matrix.md` and the five `release-gate/` files beneath
`.trellis/tasks/12-02-cross-app-toolchains/`. Their schema is not copied or
changed independently here. Release record provenance originates at
`21805d9fdb77d5c4eabfe4e928a6cbb41c768399` in qflistudio-release.
The canonical primitive vectors are copied unchanged from the exact Next object
`research/capability-canonical-vectors.json` to
`toolchain/capability-canonical-vectors.json` for both hosted serializers.

## Behavior gap and owners

The current native graph builds an embedded FFI library. It supplies neither
a standalone Android executable nor a cross-app OHOS receiver. Renaming that
library cannot satisfy the executable gate. Next/Core own discovery, supervision,
shared codecs, capability generation, receiver lifecycle and hosted integration.
Lua owns its native action/command adapter, extension module, action integration
and producer packaging. Existing vendored Lua 5.4.8 and the app's FFI stay intact.

| Boundary | Owner and intended files | Reason |
| --- | --- | --- |
| Native driver | p2, new `native/toolchain/` | Real PIE entry point, request decoder, bounded events and Lua actions |
| Android package | p3, isolated `android/toolchain/` and capability input | Separate universal extension without evaluating the parent Flutter build |
| OHOS adapter | p4, agreed owner adapter after Core handoff | Connect real Lua execution to the shared authenticated receiver |
| CI and package inspection | p5, additive tools/tests and workflow job changes | Verify executables separately from existing app shared libraries |
| Task/specs, pins, publication | root | Consistent immutable inputs, PR/main evidence and preservation |

New build targets must not change the existing shared-library target or its
platform behavior. Native outputs and Android/CI paths are agreed before edits.
No sibling repository is edited by this task.

The isolated Gradle project exports through `exportToolchainRelease` to
`android/toolchain/build/outputs/qfli-toolchain/`. Its native input is
`build/toolchain-inputs/jniLibs/<abi>/`: one genuine `libqfli_toolchain.so`
plus the exact final same-attempt product APK's `libqfli_lua.so`. Import the
shared runtime when linking the new driver; do not rebuild or strip it again.
Final extension/runtime bytes must match the corresponding product APK.
This chunk has no command wrappers: `commands={}` and `nestedPath=false`.

## Data and trust boundaries

Android uses a Next-owned request and closed lease, then `accepted` followed by
correlated JSONL. Invalid pre-correlation input produces no stdout, one fixed
UTF-8 stderr diagnostic of at most 4096 bytes including LF, exit 2 and no action
effects. `sessionId` is 32 lowercase hex characters from 16 CSPRNG bytes.
`stdinPresent` is a required native boolean. True preserves explicit empty input;
false supplies zero request bytes and applies the declared Lua input-file policy.
Only proven source/compatible bytecode run and nonexecuting compile are selected.

The closed lease version is a positive canonical decimal string bounded to
9223372036854775807. Valid fractional/exponent JSON syntax survives parsing;
integer-only semantic fields reject it after `accepted`, without coercion.
Duplicate decoded keys and unknown envelope/lease keys reject before correlation.
Lease ABI must equal the running driver's compiled ABI before acceptance.
Valid escaped NUL in semantic entry/argv survives syntax parsing and receives
`accepted` then `bad_request`. Capability strings retain their independent NUL ban.
Entry paths are at most 240 UTF-8 bytes with the frozen forbidden characters
and segments. Next supplies a complete private input snapshot bounded to 32 MiB,
4096 regular files and 64 components per relative path. Separately inventoried
SDK/assets do not count toward that input budget. Keep outputs, HOME and TMPDIR
in separate writable session locations. Traversal must support search-only
ancestors while retaining no-follow and final file checks. These leases prevent
cooperating component races, not hostile same-UID writes.

Capability JSON sorts decoded object keys by Unicode scalar value recursively.
Use the frozen string escape spelling, literal permitted Unicode, array order,
no normalization, BOM or trailing LF. Execute all four normative byte/digest
vectors on hosted runners. Only query actions may contain queryModes, which must
be a nonempty unique statement/script list. Lua's selected run/compile actions
therefore reject that field.

OHOS authenticates system caller identity and trusted session/callback binding
before any state or callback side effects. Core owns the single pending envelope,
deadline/readiness, busy and cancel state. Lua reports actual runtime completion,
not merely token-setting completion. Output grants expire after 900000 ms without
renew/release purposes. Their independent retention does not delay runtime stop.
Legacy Java fields and Lua's offline permissions remain unchanged.

Action engines, asset archive IDs and delivered artifact IDs require decoded
fullmatch `[\x21-\x7e]{1,64}`. These are opaque, case-sensitive identities:
punctuation is allowed, but never used to derive a path, URI or shell command.
Archive references use exact decoded equality. Named paths, native basenames,
commands, versions, type tokens and release-record IDs retain their separate
grammars. The fixed Lua producer still advertises `lua-5.4.8`; lexical validity
does not authorize an additional engine or action. Hosted A45 covers each
implemented parser boundary, including decoded escapes and unchanged paths.

The request and echoed Android lease `packageName` must fully match decoded
`[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+`, with 3..223 UTF-8
bytes. Require two or more letter-leading segments. Preserve case and decoded
escape identity. Invalid syntax rejects before `accepted`, with no stdout,
the fixed bounded stderr diagnostic, exit 2 and no action effects. The driver
echoes a valid request lease exactly; it has no independent installed identity.
Next owns catalog/host exclusion and installed/snapshot checks before launch;
host/Core own first-event correlation. Later semantic errors stay correlated.
This does not change OHOS Want fields or release-record application-ID limits.

## Packaging and evidence

The producer is `apps.yml`. The final artifact is
`qfli-toolchain-script-android` with one matching APK at
`packages/qfli-toolchain-script-*-android-arm64-x64.apk`. The manifest entry has
exactly `workflow`, `artifact`, `files`, `applicationId`. The package contains
exactly ARM64 and x86_64, with actual executable and dependency inspection and
16 KiB alignment. Existing application-library checks and 23 app roots remain.

Candidate, gate and promotion use the closed frozen records and direct job
outputs in one run/attempt. Promotion preserves the three original candidate
members. Test signing is not official signing. Final publication remains gated
on the real Next reusable harness and both hosted execution profiles.

PR jobs provide non-promotable validation. The frozen provenance permits only
main push/workflow_dispatch producer identity; PR validation must not impersonate
that identity. Add no candidate/final promotion or final release selector until
the actual reviewed harness and attestation inputs exist.

## External dependencies

The selected app Core pin is `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`.
The user's December 4 continuation authorizes the coordinator's proposal for
that exact SHA, replacing the historical November 28 selection
`8e031313ffc8d531c5a6b4d131f721f35da04c86`. New exact-head Lua CI for the
pin wave remains pending. Review the actual Core codec/catalog/receiver APIs
and immutable Next harness/generator/verifier pins before wiring. Do not invent
APIs, floating refs or pass receipts. Independent native and packaging work can
proceed while the remaining Next inputs are delivered.

Core subsequently supplied source candidate
`009fbc3c23860780f9383a4c994fa95b3334b6b8` for its codec/catalog/dispatch and
injected-port receiver. That initial source receipt was not merged-green acceptance.
Core acknowledged the preparation deadline/cancellation port gap and delivered
revised source `b8c1de9dd40f3c1bf68f251aae3ace90e34f89f5`. Lua reviewed that
source and the coherent source/guide receipt
`080ba8b8494871396beab8b12f0721f74963bbea`. The required preparation control,
owned finite input, typed host deadline and post-handle artifact publication
seams are present in source. Core later accepted merge
`97cad7ed134f6f9f3f1dae00a1a4a51586b4a524` in committed receipt
`0fff0893c8faee2d2a6f72d5c703d5d9acdbe74a`, with Core and consumer hosted
runs successful. That receipt is separate from the consumer selection above and
does not establish OS/device integration. Lua's platform/runtime bridge and owned
stage/grant ports remain open. Keep OHOS actions empty until the integration is
implemented and validated. Exact receipt evidence and outstanding Next
UID/harness delivery are recorded in `implement.md`. PR #2 remains draft.

Review dispositions: research describes in-app Lua analyze, but the selected v1
action boundary is run and proven compile. Add no analyze from that research.
Hosted regressions must explicitly cover the entire pre-accept rejection tuple.
Amendment 2 adds A37-A41 for rejection, semantic numeric tokens, lease/path
validation, complete snapshot ownership and non-root search-only traversal.
Amendment 3 adds A42-A44 for canonical strings, queryModes, compiled ABI and
semantic NUL. Amendment 4 adds A45 for the three opaque ID fields and their exact
references. Amendment 5 adds A46 for decoded package syntax and separated
identity/correlation stages. Neither adds schema fields or versions. The signature-member classifier
was separately accepted at `3ae0f5b7648df0f3585cbdbb6fb2243b135383d2`;
HTTP, preserved acquisition and canonical ZIP inventory proposals remain separate.

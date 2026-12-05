# Implementation and evidence plan

## Current state

Implementation authorized December 3. Amendment 1 source review and ACK are
complete. Amendment 5 `67b384e0be946af43796852ceb920f15ee0b5c42` owns the
decoded Android lease package grammar and A46 syntax/identity/correlation stages.
Amendment 4 `bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd` retains the
decoded opaque engine/archive/artifact token rule and A45. Amendment 3
`2ceb001003b4185b01544242116bb7fb0d07e1e4` retains canonical
string/queryModes and ABI/NUL boundaries. Amendment 2's Android parser
and project-snapshot rules remain. Baseline is main
`b708c83949ab552039a06a1335d512c4b2249162`.
Cross-app runtime acceptance remains pending.

## December 3 source checkpoint

- `ec3e153057a1094ea487a6761e486e9c601894b6` adds the bounded native driver
  and hosted protocol/lifecycle regression sources.
- `de54427e02b1d1d5a7c4359d89e03ea43c70f92d` fixes canonical Unicode
  serialization and attaches the shared vectors to the Android export task.
- `7e2055fc62fe6852abd0960fbb6dd7bdf40bd407` adds separate ELF/APK package
  verification and negative fixtures, including dynamic memory extent checks.
- `1c21b4e` wires host and Android validation after their actual product builds.
  These outputs remain non-promotable; existing app download roots stay intact.

Source implementation is present; cross-app acceptance remains pending.
Next's owner reconfirmed that green harness/generator/upload/verifier pins are
undelivered. Core S3 has no accepted green API receipt. Keep the existing Core
pin and empty OHOS actions until those owner handoffs.

During this checkpoint, p5 executed a local Python `ast.parse` syntax check on
the two build-helper sources despite the cloud-only policy. Root observed the
command in its pane, stopped local validation, and reassigned the remaining
source corrections to p2. This check is not acceptance evidence. All required
compilation, tests and package verification still require Actions results.

## Hosted checkpoint at f0b82ea

Source `f0b82ea82ab8fcece6adbc67e8791038623b9399` has the following
attempt-1 evidence. These results do not validate a later fix commit.

- Native run `47050970129` succeeded: nine producers and downloaded-payload
  verifier `144071715794`. This is the existing Native workflow boundary.
- Quality run `47050970489` succeeded: source `144064065582`, Linux
  `144064065962`, Windows `144064066153` and acceptance `144076145915`.
  The raw malformed ZIP-name fixture now passes the hosted helper suites.
- Apps run `47050970122` exposed two Linux driver fixture failures in job
  `144062730176` after successful product build, driver compilation and CTest.
  The Python suite ran 24 tests. Lua's second `require` return reached stdout,
  and standard-stream close refusal raised before the intended timeout loop.
- The same Apps attempt exposed an Android export gate failure in job
  `144062730361`: `verify_exports` reported all 24 required Lua functions
  missing at `2026-12-03T07:23:43.0157098Z`. The product APK build completed;
  extension validation did not pass. The SDK helper resolved the llvm-readelf
  alias to llvm-readobj and invoked its structured output mode. The parser
  expected readelf columns. The fix preserves the validated invocation alias;
  it does not relax export checks or change product runtime bytes.

Fixes require new exact-head hosted runs. Neither successful Native/Quality
results nor host protocol tests establish Next-UID, OHOS or release acceptance.

## Follow-up corrections

- `2194cff2166a7cdaf1186dde00ae2e9d198609c9` preserves SDK invocation aliases.
  Quality `47076578794`, attempt 1, succeeded with acceptance `144154256040`.
  Apps `47076578769` reached Gradle export in Android job `144149287684` and
  failed after 46 executed tasks. The retained job-log tail omitted the actual
  Gradle cause. That cause requires full failed-command output on a new run.
- `b5e0f887c1f90edb8aba547a2f03538c6e26f0fd` corrects the Lua fixtures and
  covers real EOF on stdout, stderr and result pipes while a worker remains
  live. Hosted fixtures own bounded child cleanup. Production semantics stay
  unchanged. Its host execution passed in the checkpoints below.

## Hosted checkpoint at 4bae0e4

Source `4bae0e427d3748bc4b6b3b3413d94f4b24bc09ab` has three successful
PR workflows, each at attempt 1. These receipts validate this source only.

- Apps `47133439307`: all eight producers and downloaded-application verifier
  `144388477217` succeeded. The verifier retained the existing 23 app roots.
- Linux job `144349036736` passed the real-product-runtime driver step.
  CTest reported 1/1 protocol tests passed; the Python driver suite reported
  `OK`. This is hosted protocol execution, not installed Next-UID execution.
- Android job `144349036892` passed `minifyReleaseWithR8`, `packageRelease`
  and `exportToolchainRelease`; Gradle reported `BUILD SUCCESSFUL in 29s`.
  The independent inspector reported `static_package_checks_passed`, including
  the strict no-DEX/native/data/runtime-equality checks. The output is unsigned
  and non-promotable. Installation, Next UID and official signing are untested.
- Native `47133439624`: nine producers and the downloaded-native verifier
  succeeded. The watcher's supplied verifier job ID was withdrawn because its
  final confirmation did not capture that ID; it is not recorded as evidence.
- Quality `47133439325`: source `144349034004`, Linux `144349033860`,
  Windows `144349033749` and acceptance `144366129901` all succeeded.

The preceding `33335dca8c16f30298a734db70551fa528917953` checkpoint exposed
the precise Android failure in Apps `47091199984`, job `144200310435`:
`This extension must not contain application Dex code`. Complete failed-command
logging made the cause visible. The fix in `4bae0e4` enables R8 for unused
AGP-generated classes and preserves both no-DEX checks and exact runtime bytes.
That earlier run's Linux job `144200310555` passed CTest 1/1 and 24 Python
driver tests; Quality `47091199908` succeeded at that earlier source.

## Remaining integration and independent record checks

PR #2 remains draft while the delivery work below is unfinished. Component CI
success does not satisfy Next-UID, OHOS, authenticated promotion or final-main
acceptance. No candidate/gate/promotion workflow or release selector is enabled.

Core delivered source candidate `009fbc3c23860780f9383a4c994fa95b3334b6b8`
for codec/catalog/dispatch and the injected-port receiver. It is not an accepted
merged-green pin. Revised source receipt
`b8c1de9dd40f3c1bf68f251aae3ace90e34f89f5` adds typed preparation control.
Lua source review is complete, including the corrected guide at
`080ba8b8494871396beab8b12f0721f74963bbea`; accepted green delivery remains
pending. Actual Lua platform/runtime binding and owned stage/grant ports still
require implementation after acceptance. Artifact publication must follow the
synchronous runtime ownership-handle return. Lua retains Core pin
`8e031313ffc8d531c5a6b4d131f721f35da04c86` and empty OHOS actions.
Next's actual UID harness, uploader and verifier remain undelivered. The source
receipts above describe the earlier checkpoint. Later A45/A46 implementation
and the accepted Core merge are recorded below; consumer pin adoption remains
a separate authorization boundary.

Root authorized p2 to add only `tools/ci_toolchain_records.py` and its test
module. p3 reviewed this limited same-producer design against exact amendment 3.
The pure checks cover closed canonical provenance, explicitly supplied expected
producer/pins, candidate descriptors and the original three member bytes.
Every non-null runtime producer is rejected as unsupported. Such checks cannot
authenticate API/job/attempt truth, direct upload outputs, runtime recipe/source
closure, actual APK contents or OIDC identities. These remain external gates.
Commit `74bb0421344ec18ad91585407f0d7185b24bd5e6` adds the reviewed helper
and synthetic regression suite. Independent source review found no blocking
issue. Quality run `47191610356`, attempt 1, passed the normal and `-S` helper
steps in source job `144558341735`, Linux `144558342338` and Windows
`144558342590`. Overall Quality and Apps/Native acceptance remain pending.
Synthetic fixtures are not real receipts or release eligibility.

## Amendment 4 hosted checkpoint and amendment 5 scope

Source `a3fbed487e1ff4ab9877b70a0b73f38287d4e560` includes the reviewed
A45 package checks (`f867e53`) and corrected Core source-obligation notes.
Quality `47198082964`, attempt 1, succeeded with Linux `144585190533`, Windows
`144585191071`, source `144585191408` and acceptance `144605668758` all green.
The three ordinary/`-S` helper gates passed, including pure record and A45 tests.
Apps `47198083013`, attempt 1, failed Android product build `144582044314`
after three Maven Central HTTP 429 failures resolving Kotlin 2.0.21. The extension
step did not run. Windows, OHOS, Linux and Web succeeded; Apple jobs and overall
workflow remained unfinished at the checkpoint. Native `47198083198`, attempt 1,
had eight successful producers and iOS still queued; no overall pass is recorded.

Root exact-read amendment 5 design blob
`40c81bc0e2da3c9339ecaab8c0069627d92c637a`, implementation-plan blob
`cc147c9026accc8ce5632305d81b9c73c28178cc` and review receipt blob
`2a0be7a9317f6caf8ad8f40047a21e12ffec86a0`. The assigned source change is
limited to the existing native request package validator and real-driver A46
fixtures: 223 decoded bytes and ASCII letter-leading segments. The preceding source
permits a segment-leading underscore and 255 bytes. Keep the exact request lease
echo and separate Next identity/host correlation boundaries. Hosted evidence for
this correction was pending at that checkpoint. Pure release records then
retained their amendment-4 pin; the separately reviewed adoption is recorded below.

During A46 fixture preparation, p3 invoked local Python AST/oracle probes despite
the cloud-only rule. The observed invocation ended with a syntax error. Root
stopped that worker, froze its two source files and reassigned source-only review
and correction. No local probe is validation evidence. The abandoned temporary
probe directory is preserved; all executable acceptance remains on Actions.

## December 4 fixture and record follow-up

- `534e400693912d329b381237662381cf4c331e85` separates A46 fixture stages:
  accepted success and later semantic cases emit `ran` without modifying the
  sealed input. Preaccept rejection cases retain the file-writing execution
  probe. Apps `47235608774`, attempt 1, succeeded, including downloaded verifier
  `144749750705`. Quality `47235608719` succeeded. Native `47235608642`
  had eight successful producers, one cancelled producer and a skipped verifier;
  it is not a complete Native pass.
- `c5d7052477aa9754cfafddbe1870acfc70a2f506` adopts the frozen amendment-5
  contract pin in the pure record helper and fixtures. Stale amendment-4 and
  amendment-3 pins reject. Schema fields and authentication limits are unchanged.
- `6bea71853e11f69a7f235ea337fe903d245b2494` subsequently removed the
  preaccept file-writing probe. Source review identified that coverage regression.
  `a11527807cb778052f50b2d2e3623b09d9c78b42` restores only that probe and
  documents the fixture-stage boundary. Independent source review found the
  complete test file identical to the reviewed `534e400` source. Accepted and
  later-semantic fixtures stay snapshot-stable. Hosted checks remain pending.
  Hosted success at `6bea718` does not establish the restored probe's execution.

At `6bea718`, Quality `47266469943`, attempt 1, completed successfully with
all four jobs successful. Attempt-scoped Apps `47266469975` returned all eight
producers and downloaded verifier `144839304614` successful. Android extension
step 17 and Linux protocol step 16 explicitly succeeded. Native `47266469956`
returned all nine producers and downloaded verifier `144842121623` successful.
Both initial exact-attempt metadata requests returned EOF. A later bounded Apps
metadata request confirmed completed/success at the same source and attempt.
Native metadata still returned EOF; its workflow-level conclusion is unverified.
No later source inherits these execution results. Full cross-app and release
acceptance remains pending.

## December 4 accepted Core source handoff

Exact local Core receipt commit `0fff0893c8faee2d2a6f72d5c703d5d9acdbe74a`
contains `research/accepted-merge-receipt.md` beneath its matching task directory,
blob `2adbaa469ba2178c3a903ff133572d4a7ddf1ad5`. It accepts implementation
merge `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524` from Core PR #5,
whose source head was `552f57d416fb63e03f598b2da5f467275d46752f`.

The committed receipt records Core run `47254204593`, attempt 1, with nine
successful jobs, including receiver/generation `144777261819` and genuine ArkTS
`144777261962`. Consumer run `47254204633`, attempt 1, has two successful
jobs, `144777261710` and `144777262098`, checking out the accepted merge.
Receiver source-manifest digest is
`075d71ab737c731414a804c094583484210efeb0ddd045df2e9f045a68c497de`.
These are exact committed owner receipts read locally, not newly queried runs.

This resolves the missing accepted Core source handoff. The receipt explicitly
does not authorize a dependency pin wave or prove OS identity, grants, runtime
cleanup, device execution, signing or promotion. At this handoff checkpoint,
the selected Core pin remained `8e031313ffc8d531c5a6b4d131f721f35da04c86`
while coordinated replacement awaited authorization. Lua's real runtime bridge
and owned stage/grant ports remain open.

Next local committed tip `5fd42d5127c22d735603470436127cfd6da31e37` still
leaves actual UID execution and green harness/uploader/verifier delivery open.
Its release-gate draft blob `63d5e5dc721ffe712c5d24d4488fe153bf89f51d` is
unchanged from frozen amendment 5. Its newer public-classifier transport receipt
explicitly excludes UID/process proof and release eligibility. Keep PR #2 draft.

## December 4 consumer pin selection

The user continued the coordinator's concrete proposal to replace Core
`8e031313ffc8d531c5a6b4d131f721f35da04c86` with accepted merge
`97cad7ed134f6f9f3f1dae00a1a4a51586b4a524` and continue the OHOS adapter.
This is the consumer authorization for the coordinated pin wave; the owner
receipt above supplies the accepted source evidence, not that authorization.
Every active checkout, helper, hook, regression assertion and current selection
record adopts this exact SHA together. Historical checkpoints retain their
original pins and runs.

New exact-head Lua Apps, Native and Quality runs remain pending for this change,
including both downloaded-payload verifiers. The pin wave does not implement
the Lua runtime bridge, owned stage/input or artifact-grant ports. OHOS actions
remain empty until the integration passes its hosted gates. Actual Next UID,
harness, uploader and verifier pins remain undelivered. Keep PR #2 draft.

## Hosted OHOS receiver source preparation

The next source chunk adds OHOS-only shared-receiver synchronization in
`tools/ci_app_build.py` with regressions in `tools/test_ci_app_build.py`.
After exact Core and Flutter head checks, it requires a GitHub-hosted Actions
environment and matching Lua/Core/run/attempt manifest context. It invokes the
selected Core script with `--sync` and then `--check` against
`ohos/entry/src/main/ets`, before profile preparation and the HAP build.
Failures stop before source-pass evidence or HAP compilation.

Successful source checking retains the complete `interop/shared/core` tree in
`reports/ohos-receiver/core`, including the original `CORE-SOURCE-MANIFEST.json`
and `CORE-SOURCE.sha256` bytes. The source revision and manifest digest must
match the selected Core binding. Logs and `binding.json` retain the explicit
Lua SHA, Core SHA, run and attempt alongside the application manifest record.

This is source consistency, not proof of a traversed or compiled receiver graph.
The chunk adds no receiver import or runtime bridge. Runtime, device, identity,
stage and grant acceptance remain open. Both runtime integration and device
tests remain `not_run`; OHOS actions stay empty. The synthetic helper fixtures
and real synchronization still require hosted execution at the next published
Lua SHA. Earlier pin-wave runs do not validate this source change. PR #2 stays
draft while the declared integration and release work remains incomplete.

Root read Next commit `209aaa793e80914ac02382eb03479066d70074e8`,
`.trellis/tasks/12-02-cross-app-toolchains/research/ohos-grant-revoke-owner-gate-review.md`,
blob `91f69ac8bcb6b07105dda1caaefd26bdcbe92b3d`. The owner review finds the
ordinary-app grant/revoke route unsupported; it adopts no weaker semantics or
new contract. Independent revocation at the original 900000 ms deadline,
same-epoch restart handling and epoch-loss revoke-before-delete remain required.
Reject unavailable publication before side effects. A no-op, FD close or file
deletion cannot replace grant revocation. Core selection
`97cad7ed134f6f9f3f1dae00a1a4a51586b4a524` remains unchanged and OHOS actions
remain empty.

Next's root also reconfirmed that accepted UID harness, uploader, attestation and
verifier implementations remain undelivered, as does the runtime receipt for
both required emulator profiles with both APKs. The source-check preparation
above satisfies none of these grant, runtime or publication gates.

## December 4 native allocation ownership

Commit `acf94233eb0e68461164974f680e99e2e9328d9e` closes the two reviewed
FFI ownership gaps in `lib/lua_toolchain.dart`. Cleanup is established before
token allocation and worker dispatch. Synchronous dispatch failure releases
the untransferred token; an established worker retains its token until its
original result settles. A separate isolate function captures only sendable
arguments. An Arena owns path and argv allocations before the first encoding,
and native result cleanup remains a separate inner `finally`. Cancellation
still only signals the token. Public ABI and ordinary timeout defaults stay
unchanged.

The exact source passed Full applications `47344483854`, attempt 1, Native
libraries `47344483859`, attempt 1, and Source quality `47344484021`, attempt 2.
The first Quality attempt failed while downloading MSYS2 database metadata in
Windows job `145080497702`. The failed-job rerun's returned jobs all succeeded:
Windows `145107317092`, Linux `145107319863`, source `145107320499`, and
acceptance `145113031500`. This is hosted execution evidence for that source,
not a dedicated synchronous allocation/dispatch failure-injection test.

Commit `a533e67` records the accepted grant and stage-release obligations in
`research/ohos-adapter-boundary.md`. Unrestricted Lua still needs an independent
supervisor process-tree acknowledgement. A VM result, token cancellation,
transport failure or successful source compilation cannot supply that receipt.

## December 4 OHOS graph and capability resource

Commit `b88163148ad61743b9df7ae9ece3bddce0e0f220` connects EntryAbility to
`../interop/shared/core/index` for actual ArkTS compilation. Hosted preparation
also writes the canonical current-source capability document to the OHOS
rawfile path and records its digest in the receiver binding. Generated receiver
and rawfile paths remain ignored. The hosted audit reuses preparation through
`prepare-ohos-source` before its source snapshot and HAP build.

`inspect_ohos_app` now requires the standalone HAP capability member to match
the inspector checkout's canonical document exactly. Its existing full-member
comparison binds the embedded APP HAP to the standalone HAP. Collection and
the downloaded-app verifier use this gate; synthetic negative cases include
recomputed outer checksums and receipts. A matching pair of altered capability
members is insufficient.

Exact-head runs are Apps `47356743138`, Native `47356742791`, and Quality
`47356743153`, all attempt 1. Quality completed successfully at
2026-12-04T15:02:57Z. Windows `145123176700`, Linux `145123177088`, source
`145123177385` and aggregate `145135762412` all succeeded. All three helper
gates and both full VM suites succeeded. Linux Chrome and authored-content
execution succeeded; the corresponding Windows steps were skipped.

Apps OHOS job `145123176613` succeeded. Its raw log records exact Core
sync/check, the release HAP, completed CompileArkTS and successful assembleApp.
The source import connects that build to the selected receiver graph. Linux
job `145123176806` succeeded, including protocol CTest 1/1 and driver tests
25/25 against the product runtime. Neither compilation nor these host tests
establishes OHOS runtime or device acceptance.

Android job `145123175951` failed before extension construction: its real APK
build exhausted three attempts to obtain Kotlin 2.0.21 dependencies from Maven
Central, each rejected with HTTP 429. The extension step was skipped. That
dependency-download failure remains a failed job and supplies no Android
acceptance for this source.
Apps finished with conclusion `failure` at 2026-12-04T15:48:09Z. The other
seven producers succeeded. Downloaded verifier `145165061238` failed on
`Application package identity/status mismatch: app-android-universal`,
correctly rejecting the failed producer's payload. Native's final workflow
and downloaded-verifier receipts remain pending at this checkpoint.

Core selection `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524` and frozen Next
amendment 5 `67b384e0be946af43796852ceb920f15ee0b5c42` are unchanged.
There is no registered receiver runtime host, actual owned stage/input-release
route, accepted ordinary-app grant/revoke route, or unrestricted Lua supervisor
receipt. OHOS actions remain empty. Accepted Next UID harness, uploader,
attestation/verifier pins and both required emulator receipts remain missing.
These owner gates keep the task in progress and PR #2 draft.

A bounded source review rejected adding a private compile-only bridge as an
independent product increment. Core's `ReceiverProjectStage` still requires
actual input and stage release, and successful compile requires a published
program artifact through the real grant port. The selected Core
`receiver_host.ets` checks those artifacts at lines 335-345 and retains
ownership on unconfirmed cleanup at lines 278-307. The Next unsupported
grant/revoke receipt above remains the platform-owner dependency. Reopen
runtime implementation when real stage/input release, supervisor acknowledgement
and artifact-grant operations have an executable route and hosted evidence.

## Ordered work

1. Root records the exact contract and assigns disjoint file ownership. Review
   the native, Android, OHOS and CI plans before starting their edits.
2. p2 adds a real executable and bounded protocol/runtime adapter. Preserve the
   app FFI and unmodified vendor inputs. Add hosted action and rejection tests.
3. p3 adds the pure Android extension module, agreed native integration and
   capability/metadata inputs. Produce one universal ARM64+x86_64 package.
4. p5 adds separate executable/package inspection and hosted regressions. Keep
   current app/native inspection and download verification unchanged.
5. Apply the December 4 authorized Core selection to every active pin and run
   exact-head Lua CI. Then wire the accepted shared OHOS receiver/API to the Lua
   runtime and actual owned stage/grant ports. Record source provenance and
   hosted integration evidence before enabling OHOS actions.
6. Wire the actual pinned Next reusable harness, same-attempt candidate/gate/
   promotion outputs and final four-field release entry. No synthetic pins.
7. Review each completed change, commit separately and push the feature branch.
   Keep a draft PR while work remains. Run all checks only in Actions.
8. Fix exact-head failures, review the final candidate, merge only after every
   PR workflow succeeds, and verify all final main workflows and both verifiers.
9. Record durable source/run/job/attempt/hash/signing evidence. Preserve unrelated
   tasks and local private state. Remove merged feature refs and recycle approved
   temporary worktrees. Do not describe preserved `icon/` as a clean checkout.

## Required hosted coverage

- Strict request types, duplicate/unknown keys, malformed Unicode, missing fields,
  closed lease/session validation and no effects before full validation.
- A45 decoded visible-ASCII engine/archive/artifact identity grammar, fullmatch,
  exact lookup and unchanged path/canonical/schema rules at implemented boundaries.
- A46 decoded package syntax at 3..223 bytes, exact echoed identities, complete
  preaccept rejection and correlated later semantic errors at the driver boundary.
- Compiled ABI mismatch before acceptance, semantic escaped NUL after acceptance,
  and both serializers against the four shared canonical byte/digest vectors.
- No stdout and fixed bounded stderr/exit 2 before correlation; accepted lease
  and correlated semantic errors afterward; exact sequence and terminal rules.
- Finite absent/empty/nonempty stdin, project input fallback and EOF; argv and
  raw output/newline preservation; bounded output and truncation signaling.
- Source and compatible bytecode run; incompatible bytecode rejection; compile
  without execution and usable typed output; unsupported-language rejection.
- Actual ELF PIE/entry/interpreter/dependencies/ABI/mode and every PT_LOAD
  alignment, package inventory and signer identity, universal APK cardinality.
- Real Next-UID installed execution in both mandated emulator profiles, including
  tree cancellation, cleanup, nested command dispatch and leased resources.
- OHOS authenticated cold/warm ingress, readiness and busy behavior, typed timeout,
  actual cancellation acknowledgement, per-session extraction and grant expiry.
- Frozen source/run/attempt links, direct outputs, tamper/rerun rejection and
  byte-identical candidate/final members. Existing app and native tests still pass.

No local commands execute these checks. Cloud evidence remains pending until the
exact published candidate runs finish. Root owns the only final acceptance claim.

## December 6 exact-head hosted checkpoint at 21c1d9e

Queried 2026-12-06T03:05:01+08:00 through the job and step API. Local and remote
branch heads both read
`21c1d9e5af6e1d51cdb0a546978dc4a03c1fab61`. `main` still reads
`b708c83949ab552039a06a1335d512c4b2249162`. PR #2 is open and draft, head
equals this SHA, base equals `main`. Working tree retains one untracked path,
`icon/`, which is preserved as untracked and not listed in `.gitignore`. This
checkout is not clean.

All three PR workflows are attempt 1 on the exact head. No rerun is recorded.

- Source quality `47510095057`, attempt 1, success, completed
  2026-12-05T10:48:02Z. Source job `145643156641`, Linux
  `145643156400`, Windows `145643156615` and acceptance `145646554141`
  all succeeded. Both helper modes, the Trellis closure, controlled Chinese
  and workflow lint passed. Linux ran CTest-backed runtime steps 9 and 15-18.
  Windows skipped Chrome and authored-content steps 17 and 18.
- Native libraries `47510095069`, attempt 1, success, completed
  2026-12-05T11:12:46Z. Nine producers succeeded: iOS
  `145643156003`, windows `145643156185`, linux `145643156213`,
  Android x86_64 `145643156231`, Android arm64-v8a `145643156239`,
  macos/x86_64 `145643156285`, OHOS `145643156300`, Android
  armeabi-v7a `145643156317` and macos/arm64 `145643156344`. Downloaded-native
  verifier `145653138198` step 5 passed against the real bytes.
- Full applications `47510095102`, attempt 1, success, completed
  2026-12-05T11:19:15Z. All eight producers succeeded: App linux
  `145643156084`, macos/x86_64 `145643156224`, ios/arm64 `145643156264`,
  ohos/arm64-v8a `145643156268`, macos/arm64 `145643156270`,
  windows/x86_64 `145643156297`, web/browser `145643156307` and android/universal
  `145643156342`. Downloaded-application verifier `145654665897` step 5 passed.

Cross-app producer and verifier facts for this SHA:

- Linux driver job `145643156084` step 16, `Test the hosted Lua protocol driver
  against this Linux product runtime`, succeeded. This is hosted protocol
  execution against the Linux product runtime.
- Android extension job `145643156342` step 15 package build succeeded and step
  17, `Build and inspect the universal Lua extension from this Android product`,
  succeeded. Steps 19-22 uploaded objects, intermediates and packages, then
  finalized checksums. Step 16 was skipped; step 18 retained the non-promotable
  validation record. The result is unsigned and non-promotable.
- OHOS job `145643156268` steps 9-11 provisioned Java, the profile parser and the
  API26 command-line SDK, and step 15 completed the release HAP/APP build. That
  same step 15 runs `sync_ohos_receiver` first (`tools/ci_app_build.py:891`), so
  receiver source sync/check ran at the selected Core pin under copy-only
  consistency. Step 21 finalized checksums. No OHOS runtime host, device run or
  grant was exercised.

Scope of this checkpoint: it supersedes the Android failure recorded at
`b881631` and is current PR-head success only. The two intervening commits are
`72ec755`, a documentation checkpoint, and `21c1d9e`, the pinned iOS precache
DNS retry. Neither changes package or acceptance gates.

Still pending, unchanged by this checkpoint:

- Next UID harness, uploader, attestation and verifier pins. Real installed
  Next-UID execution in both emulator profiles is absent.
- OHOS authenticated ingress, readiness, typed timeout, cancellation
  acknowledgement, grant expiry and every device test. OHOS actions remain
  empty.
- Promotion and final-main acceptance. No candidate/gate/promotion workflow or
  release selector is enabled, and the SHA is verified only on the PR branch.
  `main` retains its 2026-12-02 receipts and is not revalidated here.
- Lua runtime binding to the shared receiver plus the owned stage, input-release
  and artifact-grant ports.

Task status stays in progress. PR #2 stays draft. Every earlier receipt keeps
its original source, run and job identifiers.

## December 6 addendum: corrections to the 21c1d9e checkpoint

The claims above were corrected in place. These three points substantiate the
corresponding claims there.

1. The `icon/` ignore claim is wrong. `.gitignore` has no `icon` pattern in
   either the committed blob or the worktree; `git grep -F icon HEAD -- .gitignore`
   exits 1, and worktree line 138 is empty (0 bytes). This host emits the same
   `.gitignore:138` line for the nonexistent control path `zzz_nothing/`, so the
   `git check-ignore -v` output is not usable here as evidence. `git status
   --porcelain --ignored=matching` prints `?? icon/`, not `!! icon/`, which proves
   no ignore rule matches. `icon/QFLIScript.png` is untracked and unignored, and
   `git ls-files --others --exclude-from=.git/info/exclude --directory` lists it.
   It stays preserved and must not be committed or deleted.
2. The receiver sync/check wording is now direct log evidence, not inference.
   Bounded job log `145643156268` shows `--sync` followed by `--check` against
   `--core-ref 97cad7ed…` before `flutter pub get`. The `--sync` call printed
   `receiver source synchronized` and the `--check` call printed
   `receiver source matches`.
3. The OHOS compilation claim is direct log evidence. The same job log shows
   `hvigorw assembleApp --mode project` with `product=default` and
   `buildMode=release`, `Finished :entry:default@CompileArkTS`, and
   `BUILD SUCCESSFUL in 1 min 52 s 609 ms`. This is hosted ArkTS compilation of
   the imported receiver graph. It is not runtime, device or grant evidence.

Unchanged by this addendum: all three workflow and job identifiers, both
verifier step results, the Linux driver and Android extension outcomes, and
every pending item. The remaining acceptance boundaries stay pending.

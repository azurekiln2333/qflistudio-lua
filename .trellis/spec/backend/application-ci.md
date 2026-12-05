# Application cloud build contract

## Scope and commands

Read when changing .github/workflows/apps.yml, tools/ci_app_build.py, application
packaging or the pinned Flutter/core inputs. Native library CI remains separate.
All validation, dependency installation, compilation, packaging and payload downloads
run only in GitHub Actions. Local source inspection/editing is not CI evidence.

The helper accepts init, setup-flutter, setup-ohos, prepare-ohos-source, build
and finalize commands.
QFLI_PLATFORM and QFLI_ARCH identify the job. Every build uses lib/main.dart.
Eight matrix entries cover Windows/Linux x64, macOS ARM64/x64, Android three ABIs,
iOS device ARM64, OHOS ARM64 and Web.

Before any application or core checkout, Windows jobs enable runner-global
`core.longpaths` from `${{ github.workspace }}` using `pwsh`. This also covers
Git dependency checkouts performed by `pub`; it is not a local configuration
change or permission to replace the core pin. Linux app jobs install
`libsecret-1-dev` and require `pkg-config --atleast-version=0.18.4 libsecret-1`
before building the secure-storage plugin.

## CLI and environment signatures

`python tools/ci_app_build.py {init,setup-flutter,setup-ohos,build}` and
`python tools/ci_app_build.py finalize --job-status <success|failure|cancelled>`
operate on `build/app-artifacts/app-$QFLI_PLATFORM-$QFLI_ARCH`.
The workflow provides QFLI_PLATFORM, QFLI_ARCH, GITHUB_SHA, GITHUB_RUN_ID and
RUNNER_TEMP. Finalize receives the job result, including setup/test failures.

`python -B tools/ci_app_build.py prepare-ohos-source --output-dir <directory>`
prepares the shared receiver and capability resource for the hosted OHOS audit.
It requires an explicit output directory and exact Core checkout, and uses the
same hosted guard and preparation function as the application build. It does
not initialize an application manifest or establish a package pass.

## Source and toolchain identity

Checkout the app and `qflistudio-core` as sibling directories. Keep the Dart package
identifier `qfli_studio_core`. Pin core to
`97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`, selected by the user's December 4
continuation of the coordinator's exact-SHA proposal. The November 28 CORE_REF
wave selected `8e031313ffc8d531c5a6b4d131f721f35da04c86`; keep that pin as
historical evidence. The previous coordinator selection under core-last section 3 was
`573d1b6eecf1c2b392ad753264a5a09f62f8335e`. Baseline Full applications run
`44010859843` succeeded at Lua `2edc9b0417775374af2b60d3f22bc34c08bc5c47`
with that historical pin. Attempted
core `476a30acee21dc486ee2849dd8064a7be665e4d5` is historical: app run
`45990274059` at Lua `a9e7b89f2974fed3502baae4eecbe21079b7a196` exposed core
`UnicodeV11`, num-to-int and xterm `TargetPlatform.ohos` compatibility failures
on Android, both macOS architectures and OHOS. That previous selection addressed
those core failures; independent runner and iOS failures belonged to that
historical candidate. Enforce the
selected full SHA in every checkout, hook, helper and regression assertion.
Update all active pins together, publish through the gate, and rerun full app,
native and quality acceptance on the new Lua SHA, including runner-side package
and intermediate verification. The baseline run is historical evidence, not a
new acceptance pass. Never use runtime, per-job, silent or floating fallback,
a branch, tag or unapproved revision. Record exact-head Lua CI in the active
task's implementation receipt. Core's accepted source receipt does not establish
Lua OHOS runtime acceptance. Do not use unrelated local core changes.
Use Flutter-OH tag 3.41.9+ohos-1.0.2 at
62357a93d653bf844f730bb1f4b7cc9e2139d14e, Dart 3.11.5. Verify framework/engine
identity and retain tool/app lockfiles. Pin the tool's two Git overrides to
9d2eaf45940e5042637b3387b18292ed39223a4a.

Fetch the release with an explicit refs/tags/TAG:refs/tags/TAG refspec. Fetching
only FETCH_HEAD loses Flutter's version discovery even at the correct commit.
Verify both the peeled commit and the reported full OHOS framework version.
Explicitly disable enable-ohos for every non-OHOS job before pub get. The fork
otherwise regenerates OHOS tooling for any app with an ohos directory and fails
without a Harmony SDK, even after ordinary Dart dependencies resolve.

Normal engine storage uses storage.googleapis.com. Dart, Web and OHOS engine
artifacts use the distinct FLUTTER_OHOS_STORAGE_BASE_URL. Do not point ordinary
FLUTTER_STORAGE_BASE_URL at the OHOS bucket. Precache only the selected target.

Full OHOS HAP builds require API26 command-line tools for the pinned HAR's public
autofill APIs. The native-only public API18 SDK cannot build this app. API24 tools
also lack those API26 declarations. Mirror release 26.0.0.821 has
fixed part and combined hashes in the helper. Record its third-party provenance.
Sanitize signing only inside a clean GitHub Actions checkout. Preserve target24
and compatible18. Omit compileSdkVersion so the verified API26 bundle supplies
the compilation SDK: Hvigor rejects an explicit 26.0.0(26) value in this setup.
Never change local user signing configuration or upload it.

## Hosted OHOS receiver source synchronization

The OHOS application build and hosted audit share receiver preparation. The
application build first requires the exact Core and Flutter checkout heads.
The audit invokes `prepare-ohos-source` before its source snapshot and HAP
build; the command checks the exact Core checkout. Require
`GITHUB_ACTIONS=true` and `RUNNER_ENVIRONMENT=github-hosted` before running the
synchronizer or writing receiver output. The audit script also checks this
guard before creating its receipt directory. Bind the actual Lua checkout SHA,
selected Core SHA, current run ID and attempt to `binding.json`, and to the
application manifest when one is supplied. Missing, malformed or differing
context stops preparation without a fallback.

Run the selected Core checkout's `tool/interop/sync_ohos_receiver.py` with
`--sync`, followed by `--check`, using the same explicit `--core-root`,
`--core-ref` and `--consumer-root ohos/entry/src/main/ets`. This happens before
OHOS signing-profile preparation, dependency resolution and the HAP build.
The Core tool writes `interop/shared/core` beneath that consumer root and checks
the complete source closure against the selected Git object. Sync or check
failure stops before HAP compilation and before recording successful source
evidence. Non-OHOS builds do not invoke either operation.

After both operations succeed, require the source manifest's `sourceRevision`
to equal the selected Core SHA and `CORE-SOURCE.sha256` to match the exact raw
`CORE-SOURCE-MANIFEST.json` bytes. Retain the complete checked receiver tree,
including both unchanged provenance files, in `reports/ohos-receiver/core`.
Keep `sync.log`, `check.log` and `binding.json` in `reports/ohos-receiver`.
The binding and application manifest's `ohos_receiver` record contain the exact
Lua/Core/run/attempt context, provenance paths and manifest hash.
After the source check, canonicalize the current checkout's
`toolchain/capabilities.json` with `capability_document` and `canonical_json`.
Write those exact bytes to
`ohos/entry/src/main/resources/rawfile/qfli-toolchain/capabilities.json` and
record `capabilities_sha256` in the binding. Both that resource and the generated
`interop/shared/core` directory are ignored source-preparation outputs. Do not
commit them or require them in ordinary source-only checkouts.

`shared_source_synced_and_checked` establishes source consistency only. Retain
`runtime_integration=not_run` and `device_tests=not_run`. EntryAbility imports
`../interop/shared/core/index`, connecting the shared source graph to the real
ArkTS compilation. That source import still requires successful hosted
compilation at the published Lua SHA. It registers no runtime host or ports.
Runtime, device, OS identity and grant acceptance require their own evidence.
OHOS actions remain empty.

Required hosted cases: exact sync/check arguments and ordering before HAP/APP;
matching retained source, manifest, digest and capability bytes; sync/check
failure before compilation; and no output writes on a non-hosted invocation.
Non-OHOS builds must never synchronize. Compilation failure must retain the
checked tree and logs under the existing checksums. A copied but unreachable
receiver tree is not compiled evidence; the real import plus successful ArkTS
compilation is the required component case. Neither case proves device use.

## Package and failure contracts

### OHOS release HAP and APP

The OHOS application job builds the release HAP from `lib/main.dart`, then
runs the verified command-line SDK's `hvigorw assembleApp --mode project` in
`ohos/`, with `product=default`, `buildMode=release`, and the same ARM64 Flutter
target properties. Do not replace this with a renamed HAP or an unverified
`flutter build app` wrapper. Accept exactly one non-empty unsigned APP at either
`ohos/build/outputs/default/ohos-default-unsigned.app` or
`build/ohos/app/ohos-default-unsigned.app`; fail on no output, empty output, or
ambiguous outputs. Keep `ohos/build-profile.json5` signingConfigs empty and keep
the established bundle/application IDs unchanged.

`inspect_ohos_app` reads the APP and both HAPs without extraction. It requires
valid CRCs, safe unique regular ZIP members, no signing entries, the approved
bundleName in each module.json and published pack.info, exactly one inner HAP,
and no HSP. The OpenHarmony packing-tool contract at commit
`b2aa3f6abcdb0f2d3a63f5220019465e412fe22a`,
`adapter/ohos/Compressor.java:1586-1625, 1676-1678, 2289-2322`, explains the
comparison exception: APP assembly uses one pack.info source for both outer
APP metadata and the embedded HAP, while replacing exactly the HAP's root
pack.info entry. Require byte-identical SHA-256 for the APP-root and embedded
HAP pack.info members. Compare every other regular embedded-HAP member to the
standalone HAP by name and SHA-256. A mismatch in module inventory/version
metadata must fail even when both bundle names remain correct. Record both
pack.info hashes and the full-member comparison result. Package and downstream
verifier tests cover changed bundle identity, changed pack.info content,
tampered HAP payload, malformed/missing APP, and complete APP/HAP round trips.

The standalone HAP must contain
`resources/rawfile/qfli-toolchain/capabilities.json` with the exact length and
bytes of the canonical capability document from the inspector's own checkout.
Record the actual member's `capabilities_sha256`. The full-member comparison
then binds the embedded HAP to it. Missing, empty, BOM-prefixed, newline-suffixed,
reformatted, invalid or different-revision resources fail even when both HAPs
agree. Producer collection and the downloaded-app verifier use this gate.
Hosted negative fixtures must recompute outer checksums and receipts so they
exercise the semantic resource check. Matching two altered packages is wrong;
matching each to the exact source document is the required successful case.

`.github/release-artifacts.json` is schema 1 on branch `main`. Its Android
selector is workflow `apps.yml`, artifact `app-android-universal`, APK glob
`*.apk`, and application ID `com.azurekiln.qfli.script`. Its OHOS selector is
workflow `apps.yml`, artifact `app-ohos-arm64-v8a`, HAP/APP globs `*.hap` and
`*.app`, and bundleName `com.azurekiln.qfli.script`. Workflow artifact uploads
retain the `packages/` directory root; consumers apply the globs to discovered
package files.

Windows first builds Script with modern MinGW, then builds Flutter with MSVC.
The forced Windows UTF-8 Lua header must include io.h before remove/rename macro
aliases. Otherwise later MSVC CRT declarations are rewritten to wrapper names
and fail with C2375 linkage errors. Do not edit vendored Lua for this defect.
Apple app targets compile Script directly and retain FFI process exports.
For iOS, pass `FLUTTER_XCODE_OBJROOT` as the absolute project-local
`build/ios/Intermediates.noindex` path. Do not scan runner-wide DerivedData.
Read-only source evidence at pinned Flutter commit
`62357a93d653bf844f730bb1f4b7cc9e2139d14e` establishes the forwarding contract:
`packages/flutter_tools/lib/src/ios/xcodeproj.dart:347-365` strips the
`FLUTTER_XCODE_` prefix into `KEY=value` build settings, and
`packages/flutter_tools/lib/src/ios/mac.dart:524` appends them to the actual
xcodebuild command before execution. Objects still require both bridge units
and the requested Mach-O architecture; changing their location is not acceptance.
Keep iOS `--no-codesign` and enable `--verbose` so the retained build log exposes
the underlying Xcode failure rather than only Flutter's provisioning guidance.
A generic Development Team message is not evidence that credentials are required
or authorization to change signing behavior. Diagnose the actual runner error
before choosing an iOS build fix; verbose logging alone does not fix or pass it.
For ad-hoc macOS builds, keep code signing required with identity '-'. Disabling
that requirement makes Flutter skip embedded framework signatures and can fail
the outer app signature on Intel. Verify the completed bundle with codesign.
Validate runtime exports, architecture, Flutter engine/app payload and assets
before publishing a complete package. Android also checks ELF/ZIP alignment.
Tar desktop/Web directories before uploading to preserve modes and symlinks.

Android retries only an explicit Maven Central GET/HEAD dependency-download
HTTP 429 failure. Use at most three Flutter build attempts with 30s/90s backoff,
one retained log per attempt and manifest attempt receipts. Do not retry compiler,
package, capture or inspection failures. A successful retry still runs every
ABI/export/alignment/intermediate/package check. No alternate dependency source,
version change or ignored final failure is permitted.

Flutter setup may retry its initial flutter config --no-analytics
<ohos-flag> command, once after 60 seconds, on macOS x86_64. The first
reports/flutter-config.log must show the pinned Darwin x64 SDK URL under engine
4cbeea6a36f7aea39a60f2c5d57b1ffd84bfd106, curl 6 DNS failures for that URL's
exact host, and the matching SDK retrieval failure. Keep that first attempt
failed with its retry reason and delay, and retain the second attempt in
reports/flutter-config-attempt-2.log. Both invocations use the same command
and environment. Record the terminal attempt as passed or failed. Do not retry
timeouts, mixed or other curl failures, TLS, integrity, checksum, hash, MD5,
disk-space, compiler, storage or configuration errors. Do not retry any build,
package, dependency or quality command, or switch endpoints, SDKs, cores or
runners. Suppress the recoverable first failure annotation and preserve the
terminal command failure annotation.

The iOS ARM64 target may also retry `flutter precache --ios` once after
60 seconds for the observed pinned `sky_engine.zip` DNS failure. Require the
exact download-failure URL under OHOS engine
`4cbeea6a36f7aea39a60f2c5d57b1ffd84bfd106` and the matching host's
`SocketException: Failed host lookup` diagnostic with Darwin errno 8. Both
complete diagnostic lines must occur exactly once. Reject additional or mixed
failure diagnostics, changed URLs, engines or hosts, and other platform/target
pairs. Normal download progress, including Gradle Wrapper, is not an error.
Keep the identical command, environment and pinned endpoints for both attempts.
Retain `reports/flutter-precache.log`, `reports/flutter-precache-attempt-2.log`
and `flutter.precache_attempts` with their actual statuses. Annotate and
propagate an unmatched failure or exhausted retry. No other setup command gains
a retry. This bounded recovery follows iOS job `145180506946` in Apps run
`47372975654`, attempt 1; it changes no package or acceptance gate.

Stage all outputs outside packages/, then publish them together after success.
Failed finalization removes this attempt's packages and clears success markers.
Retain logs, manifest, licenses and SHA256SUMS. Manifests bind source, run and
toolchain identities and keep device/browser execution separate from compilation.
Apply the same failure invalidation when license copying or checksum generation
fails after a successful package build. Source Chrome tests do not establish
release-bundle browser acceptance; record those outcomes in separate fields.
Uploads expire after 14 days. A workflow does not automatically create a Release.

Android artifacts use existing testing keys. iOS and OHOS are unsigned. macOS
uses ad-hoc signing without notarization. Do not call these store-ready releases.

## Installer contract

Retain existing tar archives, Android three APKs/AAB, OHOS HAP/APP and Web bundle.
`ci_app_installers.py` adds Windows `qfliscript-windows-x86_64-setup.exe`, Linux
`qfliscript-linux-x86_64.deb`/`.rpm`, macOS `qfliscript-macos-<arch>.dmg` for both
architectures and `qfliscript-ios-arm64-unsigned.ipa`. Version comes from pubspec.
Windows silently installs in a runner-owned current-user directory, compares the
bundle and added CRT bytes, then uninstalls. DEB is extracted, compared, installed
through apt on the runner, compared and removed. RPM metadata and compressed
payload are both read back (`rpm2cpio | cpio` with pipefail); extracted hashes,
links and executable modes must match. RPM installation is not run. DMGs are
verified, mounted read-only, compared and code-signature checked, then detached.
IPA ZIP CRC, Unix modes, symlink targets and payload hashes must match the app.
Every report states installation/signing limits in `reports/installer-inspection.json`.
Manifest `installers` lists installer paths and verification states. AAB is a store
upload bundle, not a device installer. Web has no installer. Any installer failure
withholds the entire job's package set and finalization clears success receipts.

## Actual intermediate payloads and downstream verification

`ci_payloads.py` owns the schema and target matrix. Application builds capture
native `.o`/`.obj` files from project CMake/Xcode build directories and Flutter
compiler outputs from `.dart_tool/flutter_build`, never whole build trees or SDKs.
Each non-Web job requires Lua and Script bridge objects for every requested ABI.
Android captures split-APK objects before the AAB build can replace variant trees.
Capture finishes before installer work and `collect()` publication. Desktop and
Web require real Flutter compiler outputs too; a manifest alone is insufficient.
Non-Web Flutter payloads require AOT architecture union equal to the target ABI
set; kernel files cannot bypass this gate. Web contains actual JS/Wasm output and
has no native payload because native execution is disabled.

Artifacts are `app-native-<platform>-<arch>` (seven) and
`app-flutter-<platform>-<arch>` (eight). Each contains `payload.tar.gz`, schema-1
`manifest.json` and `SHA256SUMS`. Receipts bind source SHA, run, release mode,
toolchain, relative file names, category, target-header architecture, byte count,
per-file hash and archive hash. Reject every symlink/reparse ancestor of captured
files, unexpected categories, empty files and incomplete bridge/AOT coverage.

The dependent `verify-downloads` job runs after producer failures unless the
workflow was cancelled. It downloads all 23 producer artifacts on a runner.
Verification still runs after a download-step failure so missing/failed payloads
produce a source-bound failure report and a nonzero result. Success requires all
23 artifacts; never turn partial matrix coverage into a pass. It checks exact
matrix/file sets, package names, successful app manifests, installer evidence,
archive integrity/magic and all hashes. It streams each
intermediate tar member and independently checks actual bytes, size, category and
ELF/PE/COFF/Mach-O target identity; duplicate/nonregular members fail. PE32+
linked AOT images are accepted, but linked images disguised as objects fail.
Its JSON and step summary retain observed architecture coverage and producer
signing/read-back
reports. Downstream installation is `not_run`; do not confuse package byte checks
with reinstalling each platform installer. `apps-download-verification` retains
this report outside the `app-*` download glob and allows report overwrite on rerun.
Same-SHA app, native and quality workflow success is final acceptance. The CLI
writes JSON and the step summary on failure as well as success, then re-raises
the original verification error. Keep the final runner verifier report on GitHub.
A final-SHA native rerun remains required even if only app/helper/spec files changed.

The Windows checkout can convert LICENSE to CRLF. Checksums must match the actual
packaged bytes; compare normalized text when confirming license equivalence to
the Git blob. Do not claim cross-platform license hashes are identical.

`apps.yml`, `native.yml`, and `quality.yml` check out the application with the
explicit ref `${{ github.event.pull_request.head.sha || github.sha }}` so PR
validation uses the source head that producer manifests attest. The shared core
remains separately checked out at its fixed full commit. The app producer binds
`source_commit` using `git rev-parse HEAD`. The downstream payload verifier does
the same from its checked-out source tree for both its success and failure
report. `GITHUB_SHA` remains GitHub event context and may identify the synthetic
PR merge commit; never use it as the application source identity. Keep source,
run, platform, architecture, manifest and package-byte gates unchanged.

## Validation and error matrix

| Condition | Required result |
| --- | --- |
| Existing packages at init | Refuse reuse without changing files or manifest |
| SDK or framework identity mismatch | Stop before compilation |
| Build, architecture, bridge or resource check fails | Failed manifest; no packages |
| License copy or checksum finalization fails | Remove current packages and revoke success flags |
| Source Chrome test passes | Set browser_tests; leave release-bundle acceptance separate |
| Build and package checks pass | Passed status; keep unrun GUI/device checks explicit |

## Good, base and bad cases

- Base: every platform artifact contains complete packages, logs, licenses and hashes.
- Good: manifest source and toolchain pins match the run; signatures and runtime
  acceptance are reported at their actual verification levels.
- Bad: a failed finalize retains an old success flag or a package from another run.

## Validation

Run actionlint, Python syntax and helper tests only in Actions. Apps runs
`python [-S] -m unittest discover -s tools -p 'test_ci_*.py'` on every app runner.
The separate quality workflow owns scoped Chinese lint, analysis, full Linux and
Windows native-backed Dart VM suites, explicit full-content/Script opt-ins,
Chrome-only browser tests and fresh-clone Trellis closure. It must prove default
bridge loaders work and retain execution/skip counts. Every toolchain/matrix
change requires an actual Actions run; static checks cannot establish a pass.
Web additionally requires model/widget tests and actual Chrome storage tests.
The helper regression suite must assert refusal preserves existing bytes, failure
invalidates current packages and metadata, and source-browser evidence does not
set release_bundle_browser_tests. Cloud checks assert real architecture/exports.

## Wrong versus correct

Wrong: poll one stale jobs response indefinitely and report a runner outage.
Correct: compare a fresh jobs query with recent runs, individual check runs and
completed logs when timestamps/status disagree. Record the source commit with
every artifact result. Do not change runner labels without a concrete failure.

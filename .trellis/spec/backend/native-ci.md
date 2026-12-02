# Native cloud build contract

## 1. Scope / Trigger
Read when changing `.github/workflows/native.yml`, `tools/ci_native_build.py`, native CMake, artifact contents or cloud toolchains.

## 2. Signatures
- `python tools/ci_native_build.py build --platform <platform> --arch <arch> --build-dir <path> --output-dir <path> [--readelf <tool>] [--nm <tool>] -- <cmake-options>`
- `python tools/ci_native_build.py package-ios --output-dir <path>`
- CMake `QFLI_REQUIRE_SCRIPT=ON` rejects a compiler configuration that would silently skip Script. Existing app builds retain the default OFF behavior.
- `CMAKE_SYSTEM_NAME=iOS` produces two static archives and suppresses host test executables. Other current native targets remain shared libraries.

## 3. Contracts
- Native CI does not require Flutter or the sibling core repository. It does not package an application.
- Windows UCRT64 has an isolated MSYS2 PATH; do not rely on host Windows Git being available to MSYS2 shells. Explicitly install the MSYS2 `git` package in the Windows provisioning steps for `apps.yml`, `native.yml`, and `quality.yml` before invoking `tools/ci_native_build.py`.
- Desktop jobs build both runtimes, inspect native formats and run Lua CTest and the real Script probes before staging libraries.
- Android/OHOS/iOS jobs cross-compile and inspect architecture and bridge symbols. They must retain `device_tests=not_run`.
- Artifacts contain libraries, headers, the root GPL text, upstream licenses, reports, a source-bound `manifest.json` and `SHA256SUMS`. Never upload SDK caches or signing files.
- Every application-source checkout, including the downstream verifier, uses `${{ github.event.pull_request.head.sha || github.sha }}`. PR runs build the immutable candidate head. Push and dispatch runs use their exact event commit.
- Native manifest `source_commit` comes only from `git rev-parse HEAD` in the actual application checkout. `GITHUB_SHA` can name a synthetic PR merge commit and must never override checkout identity. A failed Git identity lookup stops before compilation without an environment fallback. Keep `github_run_id` bound to the Actions run.
- LICENSE may use checkout-specific CRLF on Windows. Hash the actual packaged bytes and compare normalized text to establish equivalence with the Git blob.
- Windows uses modern GNU tools, static compiler support libraries and explicit static winpthread for QuickJS. Reject undeclared compiler runtime DLL imports.
- iOS reuses `LUA_USE_IOS` and force-includes `ios/Runner/QfliLuaIos.h` only for liolib.c. Keep vendored Lua unchanged and preserve Apple process-symbol contracts.
- Android uses NDK 27.0.12077973 and verifies 64-bit ELF LOAD alignment of at least 16 KiB. This does not verify APK ZIP alignment.
- All Android ABIs target API24, matching the app's FlutterExtension and merged manifests. Lua enables 64-bit file offsets; on ARM32, the NDK only declares the corresponding fseeko/ftello functions at API24. Do not disable large-file support or patch vendored sources to accommodate an incorrect CI API21 target.
- Download the fixed Google NDK r27 archive directly. Verify Google's published SHA1 and record its SHA256 plus source.properties. Do not assume sdkmanager is on the hosted runner PATH.
- macOS hosts target macOS 11.0 even when the ARM runner uses macOS 26. iOS archives target iOS 13.0.
- OHOS pins the public OpenHarmony 5.1.0.107 API18 SDK archive and its SHA256. This is not Huawei HarmonyOS HAP/device acceptance.
- Workflow permissions are contents:read. Uploads retain artifacts for 14 days. Failed builds retain diagnostics and failure metadata.

## 4. Validation & Error Matrix
| Case | Required behavior |
| --- | --- |
| Unsupported Script compiler with require option | Configure fails |
| Missing runtime or bridge export | Build helper fails |
| Wrong architecture or Android alignment | Inspection fails |
| Desktop regression fails | Failed manifest; no staged runtime libraries |
| Cross-compilation succeeds | Explicit cross-compiled status; no runtime test claim |
| SDK checksum differs | Stop before extraction/build |
| PR event SHA differs from checkout HEAD | Record checkout HEAD, never the event merge SHA |
| Git cannot resolve checkout HEAD | Stop before compiler commands; do not use an environment SHA |

## 5. Good / Base / Bad Cases
- Base: Windows contains two DLLs and passing Lua/Script reports.
- Good: each platform artifact identifies its exact commit, architecture and verification level.
- Bad: upload a successful-looking archive from an old build tree after current tests fail.

## 6. Real compiler payloads and download verification

`tools/ci_payloads.py capture-native` runs after a successful native build. Pass
its exact `--platform`, `--arch`, `--build-dir`, `--build-manifest` and
`--output-dir`. Keep the existing nine library artifacts and add eleven
`native-intermediate-<platform>-<arch>` artifacts: four desktop targets, three
Android ABIs, two OHOS ABIs and two iOS targets (device and universal simulator).
Capture only real project `.o`/`.obj` compiler files, not SDK/global cache trees.
Require Lua and Script bridge objects for each target architecture. Universal
simulator objects must establish both ARM64 and x86_64 coverage.

Each payload has a tar archive, schema-1 manifest and SHA256SUMS. The manifest
binds source/run, release mode, CMake identity/configuration log hash, relative
file paths, byte counts, categories, ELF/COFF/Mach-O architectures and per-file
hashes. Reject source symlink/reparse traversal, empty payloads, wrong targets,
missing bridge units and duplicate members. The original build directories stay
on the runner; no cleanup of local build output is implied.

The dependent `verify-downloads` job downloads all twenty producer artifacts on
an Actions runner. It verifies native library manifests/checksums, then streams
the compiler tar members and checks actual size, hash, category, architecture and
complete matrix coverage. It does not trust artifact names or manifest claims
alone. `verification-native-downloads` and the job summary retain the result.
Keep this evidence artifact outside the `native-*` producer download glob, so a
rerun cannot re-ingest its previous report as a producer payload. Only report
uploads use `overwrite: true`, allowing a later attempt to replace its old report.
Stdlib helper tests check both workflows' report names against their producer
download globs and require report replacement on rerun.
Artifacts expire after 14 days. Final acceptance requires native, app and quality
workflows passing on the same final SHA, including both download verifiers.
The shared verifier CLI retains source/run-bound failure JSON and a step summary,
then raises the original error; report retention must not convert a failure to a pass.
Rerun native on the final application revision even when native sources are unchanged.
Keep the final runner report artifact and its digest/expiry as acceptance evidence.

## 7. Tests Required
All builds, tests, lint, dependency installation, payload downloads and packaging
run only in GitHub Actions. Never execute helpers locally as a validation shortcut.
The quality workflow owns actionlint, syntax/helper tests with ordinary Python
and `-S`, analysis and full native-backed Dart host acceptance. Native workflow
host builds still run CTest and Script probes before library staging. Verify hashes,
failure manifests and actual downstream bytes in Actions. Configuration review
alone cannot establish a platform pass.

`tools/test_ci_native_build.py` is discovered by the existing `test_ci_*.py`
ordinary and `-S` helper suites. Its successful identity regression calls the
real native build entry with compiler commands mocked, resolves its temporary
fixture root with `Path(directory).resolve()` before deriving the build and
output paths, sets a different synthetic merge `GITHUB_SHA` or leaves it absent,
and reads the emitted manifest to require the actual checkout SHA. Resolve this
fixture root so macOS `/var` aliases and Windows short paths become canonical
before derived paths are compared. The separate failed-identity regression must
still prove that Git lookup failure stops before compiler commands and never
falls back to `GITHUB_SHA`; do not imply that every test fixture uses a resolved
root. Native push/PR path filters include this regression module. These
source-identity cases do not replace platform builds, bridge/architecture
checks, runtime probes or downstream byte verification.

## 8. Wrong vs Correct
- Wrong: rely on host Windows Git inside the isolated UCRT64 PATH or leave the successful identity fixture rooted at an unresolved temporary path.
- Correct: install MSYS2 `git` in each Windows workflow and resolve that fixture root before deriving build/output paths; keep failed checkout identity fatal with no `GITHUB_SHA` fallback.
- Wrong: claim native cloud builds remove local Flutter caches or produce installable apps.
- Correct: report native artifact evidence separately from local disk measurements and full application packaging.

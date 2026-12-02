# Lua Product Rollout: PR Evidence

## Accepted PR source

PR [#1](https://github.com/azurekiln2333/qflistudio-lua/pull/1) passed Full applications, Native libraries, and Source quality for source `e986c1f50e8475a72f82dd4c785d794986135248`. This record transcribes the coordinator and designated watchers' terminal receipts. It records PR acceptance only; later main commits require their own exact-source workflow evidence.

| Workflow | Run | Terminal receipt | Conclusion |
| --- | --- | --- | --- |
| Full applications | [46810976313](https://github.com/azurekiln2333/qflistudio-lua/actions/runs/46810976313), attempt 2 | Download verifier `143244445145` accepted all 23 required artifact roots. | success |
| Native libraries | [46810976237](https://github.com/azurekiln2333/qflistudio-lua/actions/runs/46810976237) | Download verifier `143232510560` passed. | success |
| Source quality | [46810976347](https://github.com/azurekiln2333/qflistudio-lua/actions/runs/46810976347) | Quality acceptance `143235297234` passed. | success |

## Application retry and retained producers

Full applications attempt 2 retained seven successful producer results from attempt 1 at the same source SHA. Attempt 2 reran the failed Intel macOS leg and downstream verification. The received job correspondence is:

| Producer | Attempt 1 job | Attempt 2 aggregate job | Result |
| --- | --- | --- | --- |
| OHOS ARM64 | `143220801292` | `143240031448` | retained success |
| Android | `143220801497` | `143240080303` | retained success |
| macOS ARM64 | `143220801523` | `143240099710` | retained success |
| Web | `143220801530` | `143240031870` | retained success |
| Windows x64 | `143220801674` | `143240090909` | retained success |
| Linux x64 | `143220801675` | `143240031001` | retained success |
| iOS ARM64 | `143220801682` | `143240088244` | retained success |
| macOS x64 | `143220801621` | `143240029740` | rerun success |
| Application download verifier | `143238113983` | `143244445145` | rerun success |

The initial Intel macOS job failed after three pinned-source fetch failures because the runner could not resolve `gitcode.com`. The first downstream verifier failed because it lacked a successful macOS x64 producer. The hosted retry completed successfully without changing the candidate source, pinned Flutter tag/commit, engine identities, or shared-core pin. The final verifier accepted the complete 23-root package/intermediate set rather than treating partial coverage as a pass.

## OHOS HAP and APP byte evidence

The successful application receipt records these individual package bytes in artifact `app-ohos-arm64-v8a`:

| Package path within artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `packages/entry-default-unsigned.hap` | 58,016,652 | `f3393c2bf754b91f4c04995f65673f86e218f0b248e7ae970a247998d0d0ea77` |
| `packages/ohos-default-unsigned.app` | 22,732,341 | `2c8f5ff8ccf5519eadb1fb5b1c44c1970f8604334a6992546a8aa144ad67c3b0` |

The APP assembly receipt confirms 53 matching payload members between the standalone and embedded HAP, excluding the root `pack.info` replacement defined by the packing-tool contract. The APP-root and embedded-HAP-root `pack.info` hashes match: `67c727e5a31e063357c60206b79663c8c78f3666d8f562ae56fa3870ee8cd1ff`. These are individual package/member checksums, not an uploaded artifact ZIP checksum.

## Earlier failures and fixes

The earlier source `8e525e1fa5b5725826be688aa10c2ab83286f4b5` failed the three acceptance workflows:

| Workflow | Run | Terminal failure |
| --- | --- | --- |
| Full applications | [46800381950](https://github.com/azurekiln2333/qflistudio-lua/actions/runs/46800381950) | OHOS `143184999344`, Web `143184999952`, Linux `143184999987`, and Android `143185000041` passed. macOS ARM64 `143184999600`, macOS x64 `143184999667`, iOS `143184999760`, and Windows `143184999693` failed before builds on the synthetic native-build fixture path assertion. Verifier `143208452901` failed on Windows artifact identity/status and observed 15 of 23 required roots. |
| Native libraries | [46800382904](https://github.com/azurekiln2333/qflistudio-lua/actions/runs/46800382904) | Eight producers passed. Windows `143185085607` failed at step 8 with `WinError 2`: Git was absent in isolated MSYS2 before CMake. Verifier `143204074797` was skipped. |
| Source quality | [46800381947](https://github.com/azurekiln2333/qflistudio-lua/actions/runs/46800381947) | Source `143190283135` and Linux `143190282713` passed. Windows `143190283253` failed the same fixture-path assertion: 195 tests, 2 failures, 2 skips. Its `-S`, native, and Dart stages were not reached. Acceptance `143205477982` failed. |

The path assertion compared unresolved `/var` with `/private/var` on Apple runners and `RUNNER~1` with `runneradmin` on Windows in both event-SHA test cases at `tools/test_ci_native_build.py:41`. Commit `648bdc8f4c4fa22256ce65ff9cdf2773822db7fd` (`test(ci): resolve the native build fixture path`) resolves the synthetic fixture root before constructing expected paths. It preserves the checkout-HEAD source assertion and leaves production identity lookup unchanged.

Commit `e986c1f50e8475a72f82dd4c785d794986135248` (`fix(ci): install Git for isolated Windows native builds`) adds the MSYS2 Git prerequisite in the apps, native, and quality workflows. `tools/ci_native_build.py:94-95` still obtains source identity through `git rev-parse HEAD`; there is no environment-SHA fallback. The successful PR runs above validate the candidate containing both fixes.

## Signing and installation scope

- Android APKs use the repository's testing/debug signing key. Formal release signing belongs to the private central signing repository.
- OHOS HAP/APP and iOS packages remain unsigned. Their package checks do not establish installation or startup on target devices.
- macOS applications use ad-hoc signatures without notarization. Windows installer/executable outputs remain unsigned.
- Runner-side installer read-back and package-byte verification are separate from target-device startup. Downstream byte verification does not reinstall every platform's installer.
- The hosted package/intermediate verifiers establish the reported archive, identity, architecture, asset, checksum, and package comparison gates. They do not establish store publication, release signing, OHOS/iOS device execution, or release-bundle browser interaction.

All artifacts remain on GitHub. This document was prepared from received receipts without local artifact downloads, builds, tests, lint, installs, helper execution, or Actions polling.

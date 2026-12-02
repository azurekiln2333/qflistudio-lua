# Main Native Libraries Receipt

## Exact run identity

- Repository: `azurekiln2333/qflistudio-lua`.
- Workflow: `Native libraries` (`native.yml`).
- Branch: `main`.
- Source commit: `091c6b4a9ce99352af2bdeff86f96d406cc9adaf`.
- Run ID: `46820947272`; attempt: `1`; event: `workflow_dispatch`.
- Run conclusion: **success**.
- Created: `2026-12-02T05:57:40Z`; terminal updated: `2026-12-02T08:18:36Z`.

## Job conclusions

| Job | Job ID | Conclusion | Completed UTC |
| --- | --- | --- | --- |
| Linux x86_64 | 143254235792 | success | 2026-12-02T06:43:45Z |
| Windows x86_64 | 143254236090 | success | 2026-12-02T06:34:52Z |
| macOS ARM64 | 143254236001 | success | 2026-12-02T08:18:21Z |
| macOS x86_64 | 143254235740 | success | 2026-12-02T07:37:56Z |
| Android arm64-v8a | 143254235686 | success | 2026-12-02T06:38:51Z |
| Android armeabi-v7a | 143254236073 | success | 2026-12-02T06:53:18Z |
| Android x86_64 | 143254235696 | success | 2026-12-02T06:48:17Z |
| OHOS arm64-v8a + x86_64 | 143254236066 | success | 2026-12-02T06:54:33Z |
| iOS device + simulator | 143254235486 | success | 2026-12-02T07:28:41Z |
| Verify downloaded native libraries and intermediates | 143318085767 | success | 2026-12-02T08:18:35Z |

## Downstream verification

The verifier job's text log contains the actual JSON report with:

- `workflow`: `native`.
- `source_commit`: `091c6b4a9ce99352af2bdeff86f96d406cc9adaf`.
- `github_run_id`: `46820947272`.
- `verification`: `passed`.
- Exactly **20 producer artifact roots**: 11 compiler-intermediate roots and nine library roots. The combined OHOS and iOS library roots each cover two target manifests.
- Every intermediate root reports `downloaded_bytes_target_and_categories_verified`.
- Every library root reports `downloaded_native_libraries_and_checksums_verified`.

## Retained verification artifact

- Name: `verification-native-downloads`.
- Artifact ID: `15583971089`.
- Size: `1191` bytes.
- GitHub-reported artifact digest: `sha256:4481fe5ae6efe3b8d4a18469756f3c7feed6276b976e886d93baaf052c482e2c`.
- Created: `2026-12-02T08:18:33Z`.
- Expires: `2026-12-16T08:18:32Z`.
- `expired`: `false` when read.
- Run inventory contains 21 artifacts: 20 producers plus this verification report.

## Evidence limits

Windows, Linux and both macOS targets run host-native Lua CTest and Script probes before library staging. Their successful jobs establish the workflow's host-runtime checks, not application GUI acceptance.

Android, OHOS and iOS results establish cross-compilation, library inspection and compiler-payload verification. They do not establish emulator, simulator or physical-device runtime execution; device tests remain not run. Native CI does not produce or validate installable application packages.

Evidence was read through `gh` run/job metadata, the downstream job text log and artifact metadata. No artifact payload was downloaded. No local build, test, lint, helper or installation was executed. No repository file or Git state was changed. Monitoring stopped after terminal success and this receipt was frozen for root integration.

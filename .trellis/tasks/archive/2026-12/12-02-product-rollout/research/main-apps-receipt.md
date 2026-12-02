# Main Full Applications Receipt

## Exact run and result

- Repository: `azurekiln2333/qflistudio-lua`.
- Workflow: `Full applications` (`.github/workflows/apps.yml`).
- Run: `46820936202`; attempt: `1`; event: `workflow_dispatch`.
- Branch: `main`.
- Source SHA: `091c6b4a9ce99352af2bdeff86f96d406cc9adaf`.
- Run status: `completed`; conclusion: `success`.
- Created: `2026-12-02T05:57:35Z`; terminal run updated: `2026-12-02T08:26:36Z`.
- Downstream verifier: `143322061555`, completed successfully at `2026-12-02T08:26:35Z`.
- Its completed text-log JSON binds the exact source and run, reports `verification: passed`, and contains all **23 verified producer artifacts**. All eight producers succeeded in this attempt; no rerun was needed.

## All job conclusions

| Job | Job ID | Conclusion |
| --- | ---: | --- |
| App / macos / x86_64 | 143254303927 | success |
| App / linux / x86_64 | 143254304174 | success |
| App / android / universal | 143254304240 | success |
| App / ohos / arm64-v8a | 143254304308 | success |
| App / web / browser | 143254304355 | success |
| App / macos / arm64 | 143254304375 | success |
| App / ios / arm64 | 143254304434 | success |
| App / windows / x86_64 | 143254304571 | success |
| Verify downloaded applications and intermediates | 143322061555 | success |

## Verified OHOS package receipts

Paths below are relative to artifact `app-ohos-arm64-v8a`.
Bundle name: `com.azurekiln.qfli.script`.

| Package path | Bytes | SHA-256 |
| --- | ---: | --- |
| `packages/entry-default-unsigned.hap` | 58,016,652 | `8b810501c1a8e26e17e9fe1f69b65acd37e20c5f372081e28db81169abf38960` |
| `packages/ohos-default-unsigned.app` | 22,723,905 | `6dda49bb8d3a06b089bb8a21e6efaaad56ab72b74106be1bfd40dc4c0b4e9cd3` |

Successful downstream JSON records:

- `embedded_hap`: `entry-default.hap`.
- `embedded_hap_bytes`: `58016906`.
- `embedded_hap_sha256`: `cd465f1b895ad8e2e343e0965f41975929bb0b910b72f84c1d43c92a6bbcd072`.
- `embedded_hap_payload_matches`: `true`.
- `payload_members`: `53`.
- `payload_comparison`: `all_hap_member_sha256_except_root_pack.info`.
- `app_pack_info_matches_embedded_hap`: `true`.
- `app_pack_info_sha256` and `embedded_pack_info_sha256` both equal `67c727e5a31e063357c60206b79663c8c78f3666d8f562ae56fa3870ee8cd1ff`.

The comparison matches every non-root-`pack.info` HAP payload member by name and SHA-256. The APP-root and embedded-HAP `pack.info` hashes match. This is not a claim that the standalone and embedded HAP archives are byte-identical.

Both OHOS packages report `package_inspected_installation_not_run` and signing `unsigned_requires_signing_before_device_installation`. Producer installation and downstream installation are `not_run`. Downstream verification is `downloaded_package_bytes_checksums_and_producer_evidence_verified`.

## Android signing and device limits

The successful downstream JSON lists `app-arm64-v8a-release.apk`, `app-armeabi-v7a-release.apk`, `app-x86_64-release.apk`, and `app-release.aab` in artifact `app-android-universal`.

Signing is `debug_key_for_testing_not_store_release`. Each APK reports `package_inspected_installation_not_run`; producer installation and downstream installation are `not_run`. Downstream byte/checksum/producer-evidence verification succeeded. These packages are not production/store signed, and this run establishes no Android or OHOS device-installation acceptance. OHOS requires signing before device installation.

## Retained verification artifact

- Name: `apps-download-verification`.
- Artifact ID: `15583688525`.
- API `size_in_bytes`: `3026`.
- API `digest`: `sha256:06d3e6ef4a790ea403586e45328e9b03f9846bc61b5ec9c9d3213f474f2c95bf`.
- The upload log reports the same SHA-256 digest.
- Created: `2026-12-02T08:26:32Z`; expires: `2026-12-16T08:26:32Z`; API `expired: false` at observation.
- Artifact API workflow identity matches this run, source SHA, and `main` branch. This digest identifies the retained verification artifact, not either OHOS package.

## Evidence acquisition and scope

Read-only evidence came from `gh api` for this run, attempt-1 jobs and artifact metadata, plus `gh run view 46820936202 --attempt 1 --job 143322061555 --log`. The verifier parsed and checked packages on the GitHub-hosted runner. Only text logs and API metadata were read locally; no artifact payloads were downloaded and no local checks, builds, tests, helpers or installs ran. No source or Git mutations were made. Only this authorized text receipt was written. Status polling stopped after terminal success; the coordinator owns integration.

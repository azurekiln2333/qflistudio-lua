# Add installer packages to application CI

## Superseding execution policy — November 26, 2026

The in-progress `11-26-github-cloud-migration` task owns implementation and
acceptance on `main`. Preserve this task's installer requirements and history.
Its cloud-only rule supersedes the acceptance wording that requests local tests
and local Chinese lint. Run ordinary Python, `python -S`, lint and all packaging
checks only in GitHub Actions. Do not create `ci/apps-installers` for this work.
Only the migration coordinator stages, commits or pushes. Current signing limits
remain unchanged. Device installation and store acceptance remain out of scope.

## Goal

The `Full applications` workflow publishes an installer package for Android, iOS, OHOS,
Linux, Windows and macOS, and an actual GitHub Actions run proves it.

## Requirements

- Android keeps its three APK files and the AAB. OHOS keeps its HAP.
- Windows gains a setup program. Linux gains `.deb` and `.rpm`. macOS gains a `.dmg`
  for each architecture. iOS gains an unsigned `.ipa`.
- Existing archives, reports, manifest, licenses and checksums stay available.
- Each new installer is read back and compared with the inspected application bundle.
- A failed installer step publishes no package from that job.
- Signing states stay as they are. No secret, certificate or local signing file is used.
- Preserve the uncommitted `ohos/build-profile.json5` edit and `.tmp_bytecode_block.txt`.
  Do not commit them.
- Commit messages use the conventional format and carry no assistant attribution.
  Check this before the push.
- Push to GitHub and observe the actual run.

## Acceptance Criteria

- All eight application jobs pass in an actual run from the pushed source.
- The run's artifacts contain the installer files named in `design.md`.
- `manifest.json` lists the installers and their verification state.
- Helper tests pass on every runner and locally, including `python -S`.
- `docs/APP_CI.zh-CN.md` describes the installers and their limits and passes the Chinese lint.
- The pushed commits contain no attribution line and no local signing material.

## Notes

- Installation on real devices, store signing and notarization are outside this task.
- An unsigned IPA and an unsigned HAP need signing before device installation.

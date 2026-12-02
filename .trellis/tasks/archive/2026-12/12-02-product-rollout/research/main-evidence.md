# Main rollout acceptance

PR #1 merged candidate `e986c1f50e8475a72f82dd4c785d794986135248` into
`main` on December 2, 2026 at 05:43:54 UTC. The merge commit is
`c9e8153af89db96ea990de1d20da4eee9347873a`. See [PR evidence](pr-evidence.md)
for the three successful candidate runs and the Intel macOS retry.

The following receipts belong to main commit
`091c6b4a9ce99352af2bdeff86f96d406cc9adaf`. Its only change after merge
was the requested repository-root `CLAUDE.md`. The application and native
workflows ran by dispatch because their push filters exclude that document.

All three workflows completed successfully for this exact main commit.

| Workflow | Run | Final job | Result |
| --- | --- | --- | --- |
| Source quality | [46820153381](https://github.com/azurekiln2333/qflistudio-lua/actions/runs/46820153381) | 143264287107 | success |
| Full applications | [46820936202](https://github.com/azurekiln2333/qflistudio-lua/actions/runs/46820936202), attempt 1 | 143322061555 | success |
| Native libraries | [46820947272](https://github.com/azurekiln2333/qflistudio-lua/actions/runs/46820947272), attempt 1 | 143318085767 | success |

Source quality jobs for source (143254725382), Linux (143254725038) and
Windows (143254725392) all passed. The workflow completed with a successful
acceptance job.

The [main application receipt](main-apps-receipt.md) records all eight
successful producers and the successful downstream verification of all 23
package/intermediate artifact roots. It includes individual OHOS HAP/APP
sizes and SHA-256 values, 53 matching non-root-`pack.info` HAP payload members,
and matching APP-root and embedded-HAP `pack.info` hashes. All application
jobs succeeded in attempt 1.

The [main native receipt](main-native-receipt.md) records all nine successful
producers and downstream verification of 20 artifact roots: eleven compiler
intermediate roots and nine library roots. The combined OHOS and iOS library
roots each cover two target manifests.

These receipts apply to `091c6b4a9ce99352af2bdeff86f96d406cc9adaf` only.
A later evidence or bookkeeping commit requires its own exact-source main
workflow results; this record does not assign these results to a newer SHA.

## Signing and execution scope

Android APKs use testing/debug signing, not production/store signing. OHOS
HAP/APP and iOS packages remain unsigned. macOS applications use ad-hoc
signatures without notarization; Windows installer/executable outputs remain
unsigned. Formal release signing belongs to the private central signing
repository.

Application package inspection and downstream byte verification passed.
Android and OHOS installation fields remain `not_run`; these runs do not
establish target-device installation or startup. Native Android/OHOS/iOS
results establish cross-compilation and payload inspection, not device or
simulator execution. Desktop native CTest and Script probes are host-runtime
evidence, not application GUI acceptance. Downstream verification does not
reinstall every platform installer. See both linked receipts for retained
verification artifact IDs, digests, expiry dates, and the exact evidence scope.

## Repository and preservation

GitHub reported PR #1 merged. The merged branch
`feat/product-rollout-20261202` was removed locally and on GitHub. Local and
remote inventories contain one branch, `main`, and zero open PRs. No branch
required an archive tag. Both README and Claude-rules worktrees were detached
and moved with Git to `E:/MyNewProjects/Temp/ARecyclerBin/`. The primary
checkout preserves the user's untracked `icon/QFLIScript.png`. Original
journals, developer identity, runtime/session pointers, private configuration,
and protected recovery material remain preserved locally. No lifecycle cleanup
or deletion of those paths is implied by the merged branch inventory.

## Next task

Next froze the cross-app toolchain contract at
`8be1e97651bd7a3ebd64e1ef2018bd5328b8ee5c`. Its design, implementation
plan and capability matrix also appear in Next main
`f2f40db51cc9fa2fa9e87c75f24e3921548aae82`. Lua acknowledged the revision
and its Android and OHOS ownership to the Next coordinator. See the Android
and OHOS preflight notes in this directory.

The initial freeze is accepted as a reviewed baseline, not as an implementation-
ready contract. Next accepted the `stdinPresent` field-table defect; the
`stdinPresent`, authentication, and artifact-expiry amendment receipt is still
pending. Lua must use the reviewed amended contract before follow-up wiring.
Shared codec and receiver wiring also requires the subsequently published,
green Core implementation SHA.

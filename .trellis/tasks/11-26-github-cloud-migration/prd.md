# Publish and hand off the Lua workspace

## Goal and scope

A new PC can clone the GitHub Lua repository, read the entire project history, resume active Trellis tasks and use GitHub Actions for builds and tests. This task owns the Lua project in the QFLI product line.

- Source is the existing Lua checkout on `main`. Its canonical publication remote is `github`; source `origin` is GitLab and must not receive publication.
- Destination is the existing `qflistudio-lua` clone coordinated by Herdr w6R:p1. Its only remote must be GitHub `origin` for both fetch and push.
- The **November 27, 2026 directive supersedes conflicting November 26 coordination**. The later CI-decoupled ruling supersedes CI-before-cutover prose: published-state sync, parity, receiving Codex acknowledgment and `migrated.json` do not wait for CI completion. Source Codex w5Y:p1 leads. Pi workers assist within assigned files and report to p1. Target Codex w6R:p1 acknowledgment is mandatory; Pi readiness cannot substitute. Do not contact Claude or another repository. Continue this task without creating a replacement.
- Reviewed local commits and a truly clean source `main` precede a publication request. The orchestrator gate is the sole publication mechanism, not an extra human review. No agent runs `git push`. Gate results and Actions/package evidence are separate. See `research/directive-20261127.md` for the exact request contract and preservation attestation. No cleanup or deletion is authorized. p2 owns task documentation/manifests/sanitized historical notes only and does not stage, commit or submit the gate request.

## Current evidence

Historical inventory found both Lua checkouts at baseline commit `2edc9b0417775374af2b60d3f22bc34c08bc5c47` and tree `e535d59be8ee51522ef3f92e760eecbb93d23579`, with a clean target and unpublished source work. Only main was observed locally and on the five remotes; the four non-GitHub tips were ancestors of GitHub main. Baseline cloud runs passed 8 app and 9 native jobs but predate the pending packaging changes. None of these observations is final acceptance.

The user reports that p1 completed byte-for-byte restricted-vault preservation of private OHOS/scratch originals, moved scratch into that vault, prepared public unsigned OHOS from committed non-signing fields, and backed up 51 recovery-material/journal files with hash verification. Old ignored trees stay in place. Record this as coordinator attestation, not a new private-byte review. Do not publish private fingerprints, device identifiers or personal absolute paths. Current parity, clean-state, receiving acknowledgment and final-SHA cloud evidence belong in external coordinator records; this document does not certify them.

The inventory and exact hold list are in `research/cleanup-inventory.md`. The Trellis, clone and CI findings are in `research/portability-and-actions.md`.

## Requirements and acceptance

| ID | Required result | Evidence |
| --- | --- | --- |
| R1 | Preserve approved source, installers and every local/remote branch tip in GitHub main. | Fresh branch dispositions and ancestry, reviewed local commits on clean main, exact-HEAD gate request/result and confirmed live GitHub SHA. Only the orchestrator pushes. No force-push or branch deletion. |
| R2 | Preserve active and archived Trellis progress, journal-only decisions, outstanding tasks and the workflow needed by a successor. | Source-to-published coverage for tasks, seven journal sessions, hook imports, specs, skills and context references. A clean cloud checkout resolves the pinned shared core and required Trellis inputs. |
| R3 | Execute builds, tests, linting, dependency installation, generation and packaging on GitHub Actions. | Tracked root AGENTS.md outside the managed block, coherent specs, actual final-SHA cloud evidence with CI-decoupled section 3 triage, and a clean target with no local outputs. |
| R4 | Publish native and Flutter intermediate files and complete application packages in Actions. Keep Web coverage. | On the same final SHA inspect jobs, downloaded artifact contents on a runner, per-platform payload manifests, checksums, signing state and run/expiry information. Verify Windows Setup, Linux DEB/RPM, macOS DMGs for two architectures, iOS IPA, Android APKs/AAB and OHOS HAP. |
| R5 | Preserve private edits and unique recovery materials. | Retain p1's restricted-vault and 51-file hash-verification attestation without opening private data or publishing fingerprints. Keep old ignored trees in place, preserve useful public evidence and exclude secrets/generated outputs/machine state. Audit fresh-clone inputs on Actions. |
| R6 | Fast-forward the GitHub-only destination and compare source, target and live GitHub without waiting for CI completion. | Identical full commit and tree IDs for the published SHA. Both checkouts return empty `git status --porcelain --untracked-files=all`; no private exceptions or status-hiding workaround. Review unexpected target ignored outputs without removing retained source trees. Preserve portable instructions and project progress. |
| R7 | Hand off published state and the no-cleanup disposition to target Codex, then distinguish migration from final CI acceptance. | Branch/preservation inventory; explicit w6R:p1 acknowledgment of the exact published SHA; external `migrated.json` with parity and pending CI allowed. `done.json` additionally requires final-SHA CI evidence and section 3 triage. Keep gate, run and package evidence separate. Pi fallback cannot close acknowledgment. No deletion, restoration, stash cleanup or WSL operation. |

## Migration state and final acceptance

The later CI-decoupled ruling is authoritative over historical CI-before-cutover wording. Published-state sync, source/target/live GitHub parity, both clean statuses, receiving Codex acknowledgment and `migrated.json` must not wait for CI completion. A `migrated.json` records the pushed full SHA/tree, parity, acknowledgment, cleanup record and CI run IDs; CI may be pending. It is not a passing validation or package certificate. Repeat parity and acknowledgment when the published SHA changes, not merely when a same-SHA CI run finishes.

`done.json` adds actual final-SHA app/native/quality and package/intermediate evidence to the migrated state. Apply CI-decoupled section 3: one failed-job rerun for infrastructure failures, workflow correction after recurrence, evidence-backed pre-migration failures recorded as follow-up notes rather than migration blockers, and immediate correction/republication for migration-caused failures. Never relabel failure as success or waive R4 payload, checksum, signing or failure-invalidation gates.

The November 28 CORE_REF wave selects immutable core `1ae4674a4b153701b0c3b3ff04b1a1b77a318611` and performs the previously deferred final-core bump. The previous coordinator selection under core-last section 3 was `573d1b6eecf1c2b392ad753264a5a09f62f8335e`. Baseline Full applications run `44010859843` succeeded at Lua `2edc9b0417775374af2b60d3f22bc34c08bc5c47` with that historical pin. Attempted core `476a30acee21dc486ee2849dd8064a7be665e4d5` remains historical evidence: app run `45990274059` at Lua `a9e7b89f2974fed3502baae4eecbe21079b7a196` exposed core `UnicodeV11`, num-to-int and xterm `TargetPlatform.ohos` compatibility failures on Android, both macOS architectures and OHOS. The previous selection addressed those core failures; independent runner and iOS failures belonged to that historical candidate. Update every active pin together and rerun full app/native/quality and package/intermediate acceptance on the new gate-published Lua SHA. The baseline success proves prior compatibility, not acceptance of the new candidate. Record the selected SHA and fresh run evidence in `done.json`. Runtime, per-job, silent and floating fallbacks, branches, tags and unapproved revisions remain prohibited.

## Cleanup boundary

The historical cleanup review identified 32 candidates totaling 2,877,288,080 logical bytes. Retain that inventory and its hold list as historical evidence only. Do not execute cleanup, deletion or further relocation. Old ignored trees stay in place. The historical review found no registered Lua WSL image; no WSL startup, cleanup or unregister operation is in scope.

## Signing and destructive-operation decisions

Use the existing installer scope: unsigned Windows installer, Android test signing, unsigned iOS/OHOS and ad-hoc macOS without notarization. Complete packages do not imply store readiness or device acceptance. Production signing remains a separate credential-dependent follow-up and does not block this migration.

No deletion or cleanup is authorized in this handoff. Report progress, missing evidence and receiving-Codex blockers to w5Y:p1. Do not repeat completed preservation actions or expose vault details. A future destructive-operation proposal would require a separate explicit scope decision and fresh inventory.

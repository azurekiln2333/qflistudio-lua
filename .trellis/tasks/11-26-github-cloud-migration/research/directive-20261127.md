# Current Lua migration directive: November 27, 2026

## Authority and scope

The November 27 unified migration directive and the user's gate clarification supersede conflicting November 26 coordination in this task. The later CI-decoupled ruling supersedes historical CI-before-cutover prose: published-state sync, parity, receiving Codex acknowledgment and `migrated.json` do not wait for CI completion. `done.json` requires actual final-SHA evidence and section 3 triage. Herdr **w5Y:p1 (source Codex)** leads. Pi workers assist within assigned files and report to p1. A model/gateway failure does not transfer leadership to Pi. Do not contact Claude or another repository's agents. Continue this existing in-progress task without creating a replacement or marking unfinished work complete.

The current pin-selection follow-up supersedes the earlier CI-decoupled ownership split only for the named files. P3 owns app workflow/helper/regression pin sites. P4 owns the assigned hook, quality workflow, clone/source helpers and named policy/report references. P2 alone owns `implement.md`. P5 reviews the frozen pin deltas read-only. P3 remains the sole CI watcher; p1 owns publication and migrated/done/blocked records. Prior target sync/parity and receiving acknowledgment evidence remains external and SHA-bound. No new tracked filename, local validation, private preservation access, staging, commit, push or target mutation is authorized to these pin-edit workers. Earlier ownership does not broaden this scope.

## Shared core pin: authorized November 28 CORE_REF wave

The November 28 CORE_REF wave selects exact immutable core `1ae4674a4b153701b0c3b3ff04b1a1b77a318611` and performs the previously deferred final-core bump. The previous coordinator selection under core-last section 3 was `573d1b6eecf1c2b392ad753264a5a09f62f8335e` after the attempted candidate exposed core compatibility failures. Every active tracked pin, hook, helper, workflow and regression assertion must name the new selected SHA. No component may choose a different revision at runtime.

Historical selection evidence is baseline Full applications run `44010859843`, completed successfully at Lua `2edc9b0417775374af2b60d3f22bc34c08bc5c47`. The baseline's committed app workflow and helper both name core `573d1b6eecf1c2b392ad753264a5a09f62f8335e`. Attempted core `476a30acee21dc486ee2849dd8064a7be665e4d5` remains historical evidence. At Lua `a9e7b89f2974fed3502baae4eecbe21079b7a196`, Full applications run `45990274059` exposed core `remote_control/models/herdr.dart` num-to-int and missing `UnicodeV11` errors, plus xterm `4.0.0` missing `TargetPlatform.ohos` handling, on Android, both macOS architectures and OHOS. Those core incompatibilities motivated the previous selection. Independent runner and iOS failures belonged to that historical candidate and do not establish a result for the new pin.

Update every active static pin together before publication. Then publish the reviewed clean Lua SHA through the gate and rerun full app, native and quality acceptance at that new SHA, including actual hook materialization, clone closure and both runner-side package/intermediate verifiers. The baseline success establishes prior compatibility only; it is not acceptance of the new core pin. Record the selected SHA and fresh passing evidence in `done.json`. Runtime, per-job, silent, implicit and floating fallbacks remain prohibited, as do branches, tags and unapproved commits. The Dart package identifier remains `qfli_studio_core`; the sibling path remains `../qflistudio-core`.

Earlier run and commit records are not rewritten. In this pin-selection follow-up, p3 owns app workflow/helper/regression pin sites. P4 owns the assigned hook, quality workflow, clone/source helpers and named policy/report references. P2 alone owns `implement.md`. P5 reviews the frozen pin deltas read-only. This scoped reassignment does not authorize other source edits, local validation, staging, commits, push or target mutation.

## Publication gate: sole mechanism, not extra human review

After reviewed local commits and a truly clean source `main`, p1 submits the request at the private orchestrator location specified by `qfli-unified-migration.md`. Direct external gate paths are not public report content. The exact request contract is:

```json
{"repo":"qflistudio-lua","commit":"<exact full HEAD SHA>","allow":[]}
```

Use named exceptions only when needed: `allow` entries have `path` and `reason`. Keep `allow` empty when none are needed. Reasons identify the reviewed path and why that restricted path or size is necessary; they do not waive hard prohibitions, clean status or secret checks.

The orchestrator verifies the requested HEAD equals current HEAD on `main`, an empty `git status --porcelain --untracked-files=all`, fast-forward ancestry to GitHub main, prohibited files, secret patterns, commit attribution and declared restricted path/size exceptions. The orchestrator alone pushes to GitHub main and writes `<repo>.result.json` (`qflistudio-lua.result.json` here), then notifies the coordinator through Herdr. **No agent runs `git push`.** Submission is not proof of publication. Read the result and confirm the live GitHub SHA.

Hard-prohibited payloads cannot be allowed: application/native/compiler binaries, root `build/`, generated/cache directory classes, local overrides/properties and `.env`, luajava ZIP/JAR/AAR payloads, and files over 20 MB, as enumerated in the unified directive. Restricted archives/documents, nested `build/target/out/dist`, 5-20 MB files and Trellis screenshots require a named allow reason where that directive requires one. The Gradle wrapper JAR has the directive's stated exception. OHOS certificate extensions not being blocked by the gate is **not** permission to publish private signing material.

The gate is the publication mechanism, not a second human approval or an Actions/package acceptance result. Keep gate result, cloud run evidence and package/intermediate evidence distinct. Do not wait for CI on an unpublished candidate. After the gate publishes, inspect Actions for the exact published SHA while sync, parity, receiving acknowledgment and `migrated.json` proceed without waiting for CI completion. A corrective commit or any later tracked report edit requires another clean-source gate request, new exact-SHA validation and refreshed parity/acknowledgment for the changed SHA.

## Preservation: coordinator attestation, not a new private-byte review

The user reports these completed p1 actions:

- Private OHOS and scratch originals were preserved byte-for-byte in a separate user-only restricted vault. Scratch was moved into that vault.
- The public tracked OHOS profile was generated from the committed baseline without credentials/signing material and committed as `516df06f3df04647bec934cf1ed1852bba60facf`. It is unsigned. The private profile is not a candidate publication input.
- p1 separately verified exact byte copies for **all 51 inventoried recovery-material/journal files**. This proves independent copies exist; Git/public equivalent coverage for each ignored patch/snapshot remains unproven. The old ignored trees remain in place.

This public record preserves p1's sanitized attestation without opening the vault, rereading originals, reproducing private hashes, listing private sizes or disclosing the vault's name/location. The documentation worker has not independently certified bytes, permissions or complete Git equivalence for every ignored fragment. Public source commit IDs, cloud run IDs, package checksums and historical acceptance limits remain useful evidence and are not private-original fingerprints.

No further move, restoration, cleanup, deletion, stash operation, cache removal or WSL operation is authorized by this report. Keep all old ignored trees and protected recovery material. The historical cleanup inventory is reference-only, not an execution list. Do not repeat the completed p1 preservation actions.

## Pre-existing signing-history risk

Pre-existing public Git history contains old OHOS signing configuration. The current main profile is unsigned following coordinator commit `516df06f3df04647bec934cf1ed1852bba60facf`. Removing signing material from the current tree does not remove it from existing history. Credential validity and revocation status are unknown and require owner security review. Preserve history: do not rewrite it, reproduce/fingerprint the old configuration, contact anyone about credentials or change credentials under this task. This note records risk, not a security clearance.

## Migrated state, final acceptance and receiving acknowledgment

- Source and destination must both be genuinely clean: an empty `git status --porcelain --untracked-files=all` in each checkout. There are **no private source-status exceptions**. Do not hide dirt with new ignores, skip-worktree, assume-unchanged, stash, reset, clean or deletion. Retained ignored trees do not by themselves make this status dirty and must not be removed to simulate migration progress.
- After confirmed publication, use the coordinator-controlled fast-forward cutover without waiting for CI completion. Compare source HEAD, destination HEAD and live GitHub main at the same full commit and tree IDs. Verify both destination fetch and push URLs are GitHub-only. Preserve any new target work and stop on divergence.
- Herdr **w6R:p1 (target Codex)** acknowledges the exact published SHA/tree, verified receiving state, pending CI and follow-up after sync/parity. Obtain acknowledgment before `migrated.json`, without waiting for CI. Repeat it only if the SHA changes. A Pi readiness message or the historical Codex 403 is not a substitute. If Codex is unavailable, p1 reports handoff blocked rather than declaring completion through Pi fallback.
- P1 writes external `migrated.json` with pushed full SHA/tree, both clean statuses, parity, exact-SHA acknowledgment, branch/cleanup records and CI run IDs. CI may be pending. This records migration, not a passing build or package certificate. P3 alone watches CI while other non-CI steps proceed.
- `done.json` adds actual final-SHA app/native/quality evidence and CI-decoupled section 3 triage to the migrated state. Inspect intermediates and packages only on GitHub-hosted runners. Record run IDs, real conclusions, platform/payload coverage, public checksums, artifact identity/expiry and signing limits separately from the gate result. A historical green run or artifact name is not a current pass.
- Section 3 requires one failed-job rerun for infrastructure-only failure with `gh run rerun <id> --failed`, then workflow correction if it recurs. Record a failure also present at pre-migration GitHub main as an evidence-backed follow-up in `done.json`, not a migration blocker or a pass. Fix migration-caused failures now and pass the gate again. Do not weaken package/intermediate payload, checksum, matrix or failure-invalidation gates. Missing evidence stays missing; a pending or failed check is never relabeled success.
- Keep Windows unsigned, Android test signing, unsigned iOS/OHOS and ad-hoc macOS without notarization distinct from production distribution/device acceptance. Preserve Web coverage. Record the chosen immutable core pin and fresh run evidence in `done.json`. The selected core `1ae4674a4b153701b0c3b3ff04b1a1b77a318611` and the evidence/full-rerun requirements above apply; runtime fallback remains forbidden.
- P1 owns external orchestration progress and migrated/done/blocked records. `done.json` retains exact source/target identities, clean-state evidence, branch dispositions, final-SHA cloud/package evidence and explicit triage, the target Codex acknowledgment and the no-cleanup disposition. This documentation update certifies none of those observations.

## Documentation handoff and manifest boundary

This directive is p2's named public report; no extra completion-report file is introduced. P4 reserved it together with `research/portability-implementation.md`. The read-back `.trellis/portable-files.json` names all 13 migration files, including this report, `research/branch-dispositions.md`, `research/acceptance-review.md`, `research/portability-implementation.md` and `research/handoff-summary.md`. Both `implement.jsonl` and `check.jsonl` now reference those reports and the portable inventory/progress records. A later report needs a named migrationTasks addition before publication; Actions, not local checks, must establish exact tracked-prefix equality and context resolution.

P2 reconciled PRD/design/implementation/handoff, refreshed both context manifests, and sanitized migration historical reports by removing private-original fingerprints and personal absolute checkout roots. Useful public commit/ref/run evidence, historical test mappings and explicit acceptance limits remain. All changed migration documentation was read back as text; no implementation source was edited. Baseline reports outside this migration were not comprehensively sanitized or recertified by this handoff. Pre-existing historical device/path fields outside this task were flagged to p1 for scoped owner review; raw exact-file receipts were not silently rewritten.

## Evidence state at this documentation update

This follow-up records the coordinator's selected core and reconciles only the assigned active pin and policy/report references; branch/cleanup observations remain external. The baseline run and committed pin are historical selection evidence, not a new Actions pass. The public profile commit remains p1-reported preservation evidence. No local validation, new package inspection, corrective-SHA clean-state comparison or target acknowledgment is asserted here. The full acceptance rerun remains required after publication. Use external coordinator evidence for current migrated and CI states. The task remains `in_progress`.

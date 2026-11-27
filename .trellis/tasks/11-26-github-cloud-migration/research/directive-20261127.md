# Current Lua migration directive: November 27, 2026

## Authority and scope

The November 27 unified migration directive and the user's gate clarification supersede conflicting November 26 coordination in this task. Herdr **w5Y:p1 (source Codex)** leads. Pi workers assist within assigned files and report to p1. A model/gateway failure does not transfer leadership to Pi. Do not contact Claude or another repository's agents. Continue this existing in-progress task without creating a replacement or marking unfinished work complete.

p2 owns the task PRD, design, implementation plan, handoff-summary, task context manifests and sanitation of historical task reports only. p2 does not edit implementation sources, stage, commit, publish, submit a gate request, operate on the destination or access private preservation material. p4 owns the portable inventory/progress inputs and must include each named public task report. Ownership changes require coordination before overlapping writes.

## Publication gate: sole mechanism, not extra human review

After reviewed local commits and a truly clean source `main`, p1 submits the request at the private orchestrator location specified by `qfli-unified-migration.md`. Direct external gate paths are not public report content. The exact request contract is:

```json
{"repo":"qflistudio-lua","commit":"<exact full HEAD SHA>","allow":[]}
```

Use named exceptions only when needed: `allow` entries have `path` and `reason`. Keep `allow` empty when none are needed. Reasons identify the reviewed path and why that restricted path or size is necessary; they do not waive hard prohibitions, clean status or secret checks.

The orchestrator verifies the requested HEAD equals current HEAD on `main`, an empty `git status --porcelain --untracked-files=all`, fast-forward ancestry to GitHub main, prohibited files, secret patterns, commit attribution and declared restricted path/size exceptions. The orchestrator alone pushes to GitHub main and writes `<repo>.result.json` (`qflistudio-lua.result.json` here), then notifies the coordinator through Herdr. **No agent runs `git push`.** Submission is not proof of publication. Read the result and confirm the live GitHub SHA.

Hard-prohibited payloads cannot be allowed: application/native/compiler binaries, root `build/`, generated/cache directory classes, local overrides/properties and `.env`, luajava ZIP/JAR/AAR payloads, and files over 20 MB, as enumerated in the unified directive. Restricted archives/documents, nested `build/target/out/dist`, 5-20 MB files and Trellis screenshots require a named allow reason where that directive requires one. The Gradle wrapper JAR has the directive's stated exception. OHOS certificate extensions not being blocked by the gate is **not** permission to publish private signing material.

The gate is the publication mechanism, not a second human approval or an Actions/package acceptance result. Keep gate result, cloud run evidence and package/intermediate evidence distinct. Do not wait for CI on an unpublished candidate. After the gate publishes, inspect Actions for the exact published SHA. A corrective commit or any later tracked report edit requires another clean-source gate request and new exact-SHA validation.

## Preservation: coordinator attestation, not a new private-byte review

The user reports these completed p1 actions:

- Private OHOS and scratch originals were preserved byte-for-byte in a separate user-only restricted vault. Scratch was moved into that vault.
- The public tracked OHOS profile was generated from the committed baseline without credentials/signing material and committed as `516df06f3df04647bec934cf1ed1852bba60facf`. It is unsigned. The private profile is not a candidate publication input.
- p1 separately verified exact byte copies for **all 51 inventoried recovery-material/journal files**. This proves independent copies exist; Git/public equivalent coverage for each ignored patch/snapshot remains unproven. The old ignored trees remain in place.

This public record preserves p1's sanitized attestation without opening the vault, rereading originals, reproducing private hashes, listing private sizes or disclosing the vault's name/location. The documentation worker has not independently certified bytes, permissions or complete Git equivalence for every ignored fragment. Public source commit IDs, cloud run IDs, package checksums and historical acceptance limits remain useful evidence and are not private-original fingerprints.

No further move, restoration, cleanup, deletion, stash operation, cache removal or WSL operation is authorized by this report. Keep all old ignored trees and protected recovery material. The historical cleanup inventory is reference-only, not an execution list. Do not repeat the completed p1 preservation actions.

## Pre-existing signing-history risk

Pre-existing public Git history contains old OHOS signing configuration. The current main profile is unsigned following coordinator commit `516df06f3df04647bec934cf1ed1852bba60facf`. Removing signing material from the current tree does not remove it from existing history. Credential validity and revocation status are unknown and require owner security review. Preserve history: do not rewrite it, reproduce/fingerprint the old configuration, contact anyone about credentials or change credentials under this task. This note records risk, not a security clearance.

## Final acceptance and receiving acknowledgment

- Source and destination must both be genuinely clean: an empty `git status --porcelain --untracked-files=all` in each checkout. There are **no private source-status exceptions**. Do not hide dirt with new ignores, skip-worktree, assume-unchanged, stash, reset, clean or deletion. Retained ignored trees do not by themselves make this status dirty and must not be removed to simulate migration progress.
- Compare source HEAD, destination HEAD and live GitHub main at the same full commit and tree IDs. Verify both destination fetch and push URLs are GitHub-only, then use the coordinator-controlled fast-forward cutover. Preserve any new target work and stop on divergence.
- Require app, native and quality Actions evidence at that exact SHA. Inspect intermediates and packages only on GitHub-hosted runners. Record run IDs, conclusions, platform/payload coverage, public checksums, artifact identity/expiry and signing limits separately from the gate result. A historical green run is not a current pass.
- Herdr **w6R:p1 (target Codex)** must acknowledge the verified receiving state and follow-up. A Pi readiness message or the historical Codex 403 is not a substitute. If Codex is unavailable, p1 reports the handoff as blocked rather than declaring completion through Pi fallback.
- Keep Windows unsigned, Android test signing, unsigned iOS/OHOS and ad-hoc macOS without notarization distinct from production distribution/device acceptance. Preserve Web coverage.
- p1 owns orchestration progress and done/blocked records outside the repository. A done record requires exact source/target identities, clean-state evidence, branch dispositions, cloud evidence, the target Codex acknowledgment and the no-cleanup disposition. This documentation update is not such a completion record.

## Documentation handoff and manifest boundary

This directive is p2's named public report; no extra completion-report file is introduced. P4 reserved it together with `research/portability-implementation.md`. The read-back `.trellis/portable-files.json` names all 13 migration files, including this report, `research/branch-dispositions.md`, `research/acceptance-review.md`, `research/portability-implementation.md` and `research/handoff-summary.md`. Both `implement.jsonl` and `check.jsonl` now reference those reports and the portable inventory/progress records. A later report needs a named migrationTasks addition before publication; Actions, not local checks, must establish exact tracked-prefix equality and context resolution.

P2 reconciled PRD/design/implementation/handoff, refreshed both context manifests, and sanitized migration historical reports by removing private-original fingerprints and personal absolute checkout roots. Useful public commit/ref/run evidence, historical test mappings and explicit acceptance limits remain. All changed migration documentation was read back as text; no implementation source was edited. Baseline reports outside this migration were not comprehensively sanitized or recertified by this handoff. Pre-existing historical device/path fields outside this task were flagged to p1 for scoped owner review; raw exact-file receipts were not silently rewritten.

## Evidence state at this documentation update

Only task documentation and context references are being reconciled here. The public profile commit above is p1-reported source evidence, not a commit made by this documentation worker or proof of publication. No new gate publication, Actions pass, package inspection, final clean-state comparison or target acknowledgment is asserted. Keep those acceptance items pending until the responsible coordinator records their actual evidence. The task remains `in_progress`.

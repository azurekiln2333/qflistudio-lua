# Lua migration coordination handoff

Updated: November 27, 2026. Lead: **Herdr w5Y:p1 (source Codex)**. Task status remains `in_progress`; a missing session-local pointer does not change the explicit assignment. Current authority and sanitized preservation evidence are in `research/directive-20261127.md`. Historical observations below are not final acceptance.

## Authority and execution boundary

The November 27 directive supersedes the November 26 Pi-lead arrangement. Source Codex w5Y:p1 leads; Pi workers assist within assigned files and report to p1. A gateway/model failure does not transfer leadership to Pi. Continue this existing task. Do not contact Claude or another repository.

After reviewed local commits and truly clean source main, p1 writes the request at the private orchestrator location specified in `qfli-unified-migration.md`: `{"repo":"qflistudio-lua","commit":"<exact full HEAD SHA>","allow":[]}`. Named allow entries use `path` and `reason`; keep the list empty if none are required. The orchestrator verifies HEAD/main, clean status, fast-forward ancestry, prohibited files, secrets, attribution and restricted path/size exceptions. It alone pushes to GitHub and writes `qflistudio-lua.result.json`. **No agent runs `git push`.** This is the sole publication mechanism, not extra human review. Submission alone is not success; read the result and confirm live GitHub SHA. Keep run/package evidence separate. Source origin is GitLab and must not receive publication. p1 coordinates staging/commits; p2 never stages, commits or submits a gate request. Commit messages must not contain `Co-Authored-By` or `Generated with`.

All builds, tests, lint, dependency installation, code generation, package creation and artifact-producing validation run in GitHub Actions. Local operations are source reading/editing, Trellis planning/lifecycle records, communication and Git operations. Do not execute a helper in a supposedly harmless local mode. Do not download CI payloads to either checkout.

No cleanup, deletion, further relocation, restoration, stash, cache removal or WSL operation is authorized. The user/p1 reports completed byte-for-byte preservation of private OHOS/scratch in a separate user-only restricted vault, scratch relocation, and exact-copy verification for all 51 inventoried recovery-material/journal files. The public unsigned OHOS profile was generated from the committed baseline without credentials/signing material and committed as `516df06f3df04647bec934cf1ed1852bba60facf`. Do not repeat preservation work or read private bytes. Independent copies exist per p1's attestation; Git/public equivalence for each ignored patch/snapshot remains unproven. Keep all old ignored trees in place. Both final checkouts must be genuinely clean with neither prior private exception. Do not hide dirty status or publish vault paths, private digests, device identifiers or personal absolute paths.

**Signing-history risk:** pre-existing public Git history contains old OHOS signing configuration. Current main is unsigned following `516df06f3df04647bec934cf1ed1852bba60facf`; historical exposure remains. Credential validity/revocation is unknown and requires owner security review. Preserve history. Do not reproduce or fingerprint the old configuration, rewrite history, contact anyone about credentials or change them. This task grants no such authority.

## Baseline and research

Baseline full commit is 2edc9b0417775374af2b60d3f22bc34c08bc5c47. Baseline tree is e535d59be8ee51522ef3f92e760eecbb93d23579. These are historical inventory identities, not final acceptance.

- research/directive-20261127.md records current authority, exact gate contract, p1's sanitized preservation attestation and pending final acceptance.
- research/portability-and-actions.md records historical clone, branch, progress, core-path and cloud coverage gaps; research/portability-implementation.md records p4's reviewed-input boundary and unexecuted cloud checks.
- research/branch-dispositions.md retains time-bounded public branch/ancestry evidence. research/acceptance-review.md retains source-review findings and cloud unknowns.
- research/cleanup-inventory.md retains 32 historical candidates totaling 2,877,288,080 logical bytes and the hold list. It is reference-only: no deletion or further relocation, and no claim of reclaimed space.
- The initial task inventory was 185 committed files plus 14 unpublished files. Preserve all active and archived records, including unfinished bootstrap, installer and migration tasks. New migration research files expand this inventory.
- Preserve project knowledge from all seven journal sessions in a reviewed project record. Keep journal originals, developer identity, runtime pointers, private paths and session-only metadata local.

## Scope resolution

Use the current installer contract: Android test signing, unsigned iOS/OHOS and ad-hoc macOS without notarization. Packages are complete within that scope, not production-store-ready or device-accepted. Production signing is a separate credential-dependent follow-up and does not block this migration.

The migration integrates the existing 11-17-app-installer-packages work directly into main. Retain that task and its requirements. Its old ci/apps-installers branch step and local validation commands are superseded by the migration main/cloud-only sequence. Never mark unfinished historical tasks completed merely to clean the task list.

## Deliverables

1. Approved installer sources and tests, docs and CI specs.
2. Durable cloud-only AGENTS rule outside its managed block.
3. A reviewed, working Trellis dependency set: workflow, required runtime/scripts, referenced specs/skills, local-state ignore protections and portable context references.
4. Seven-session project history and outstanding-work coverage, without private runtime records.
5. Portable ../qflistudio-core layout, unchanged Dart package identity and pinned revision, aligned across source/tooling/CI/docs.
6. App/native workflows and the quality workflow with actual per-target native/Flutter intermediates, complete installers, manifests, public checksums, source/toolchain identity and runner-side download/read-back verification.
7. Separate orchestrator gate result and exact-SHA app/native/quality evidence, matching source/GitHub/target SHA/tree, both genuinely clean worktrees, **target Codex** acknowledgment and no-cleanup disposition.

## Worker ownership

### w5Y:p3: CI and installer implementation

Own tools/ci_app_build.py, tools/ci_app_installers.py, their tests, .github/workflows/apps.yml, .github/workflows/native.yml, any new scoped CI payload verifier/helper, docs/APP_CI.zh-CN.md, application-ci.md and native-ci.md. Implement installer checks, intermediate payloads and downstream cloud verification. Coordinate core-path substitutions in these files with p4. Add normal and Python -S helper passes on Actions. Map lint and applicable Dart/browser/native tests to cloud jobs. Never run these locally.

### w5Y:p4: clone portability and progress

Own root AGENTS.md, portable core-path declarations/docs/tooling outside p3-owned files, Trellis inclusion/ignore closure, legacy context portability, portable-files/project-progress JSON and research/portability-implementation.md. Preserve source/vendor inputs and sanitized coverage of all seven sessions. Coordinate every new task report name and keep migrationTasks equal to the eventual tracked task prefix. Do not copy ignored folders wholesale, disclose secrets, edit another repository or overlap p2's task docs/manifests/historical sanitation.

### w5Y:p5: source quality and cross-review

Own .github/workflows/quality.yml, tools/ci_source_checks.py and independent regression tests, including p1's unsigned-profile gate. Map native-backed Linux/Windows VM tests, Chrome, opt-ins, normal/-S Python, lint and clone checks to Actions. Reuse p3/p4 contracts and report to p1, who independently reviews p5's source. Continue assigned source/branch review without editing another owner's files. No local validation or payload downloads.

### w5Y:p2: task documentation and sanitized history

Own only this task's PRD, design, implementation plan, handoff-summary, context manifests and sanitation of historical task notes. Coordinate new names with p4 and retain useful public evidence while removing private fingerprints, device identifiers and personal absolute paths. Report to w5Y:p1. No implementation edits, private-byte reads, staging, commit, gate submission, direct push or target operations.

### w5Y:p1: source Codex leadership

Coordinate worker/source review, branch dispositions, approved staging and local commits, truly clean main, exact-HEAD publication request/result, final-SHA cloud acceptance and target Codex handoff. Only the orchestrator pushes. Do not transfer leadership to Pi after model/transport errors. Own outside-repository progress and done/blocked records, keeping dynamic gate/run/package evidence separate.

## Preservation and no-cleanup disposition

p1's completed backup work is recorded in the current directive as a sanitized attestation, not new verification by this worker. Do not expose the vault location or digests, or claim public equivalents for all ignored fragments. Keep the original ignored trees, hold paths, historical release evidence, local journals and runtime material. No additional cleanup, deletion, move, restoration, stash operation or WSL action is in scope. The old 32-entry inventory remains historical reference only; no reclaimed-space result exists.

p4 reserved research/directive-20261127.md for p2 and research/portability-implementation.md for p4. Its reported final inventory is 285 named inputs: baseline185/bootstrap2/installer6/migration13/runtime32/specs23/skills14/platform10. These are reported manifest contents, not a new passing check. Exact tracked migration-prefix equality must be checked on Actions for the candidate commit. Any later report needs a named manifest addition before publication.

## Final acceptance and cutover

Refresh branch dispositions and prove tip reachability. p1 submits the gate only after reviewed commits and clean source main. After orchestrator publication/result and live GitHub identity are confirmed, require app/native/quality and downstream package/intermediate verification at the same final SHA. Inspect payloads only on GitHub-hosted runners. Record public checksums, source identity, signing limits, artifact IDs and expiry separately from gate/run metadata. An old green run or container name is insufficient.

After acceptance, verify target origin fetch/push URLs are GitHub-only, clean main, ancestry and no operation in progress. Use coordinator-controlled --ff-only cutover, then compare source/target/live GitHub full SHA/tree and progress. Require empty `git status --porcelain --untracked-files=all` in **both** checkouts, with no private exceptions, status-hiding ignores/index flags, stash, reset or clean. Retained source ignored trees stay in place.

**Target Codex w6R:p1 acknowledgment is mandatory.** The historical Codex 403 and Pi w6R:p2 readiness are only transport/history observations, not an accepted fallback. If receiving Codex is unavailable, report handoff blocked to w5Y:p1. Send the exact identities, both clean statuses, separate gate/run/package evidence, signing/device limits, preservation attestation, no-cleanup disposition and remaining work. Do not contact Claude or another repository.

At this documentation update, final gate publication, exact-SHA cloud acceptance, both final clean-state observations and target Codex acknowledgment remain pending. The profile source commit is not proof of publication. Any later tracked edit needs a new reviewed commit, clean-source gate and exact-SHA app/native/quality verification and comparison. Keep dynamic final evidence in Actions/Herdr/outside-repository orchestration records where possible.

## November 28 takeover and save-action fixture correction

This dated continuation preserves the earlier sections as history. The selected core is `8e031313ffc8d531c5a6b4d131f721f35da04c86`. Published Lua `82b235b49afd74b98cf963f49c171a89ecd20c7c`, tree `12a40c0cc9a63ce0f175eae6c1b590eb897d1e43`, aligns the active pins. Fresh hosted evidence confirms application run `46113289970` and native run `46114831393` succeeded on attempt 1. Their downstream runner jobs verified 23 application and 20 native producer artifacts. Quality run `46113289914` failed on both Linux and Windows in the named-workspace test. Browser and authored-content checks were skipped after that VM failure. These outcomes cover that published SHA only.

The fixture located the save action by `PopupMenuItem<String>.value == 'save'`. The pinned core exposes the same real save command through `ValueKey('workbench-menu-save')` across its menu layouts. The correction uses that key. It retains the hit-testability wait, real UI tap, dirty-state transition, disk-byte assertions, workspace reconstruction and all other assertions. Do not replace this interaction with a direct controller save or weaken the assertions to accommodate a menu implementation change.

The four Pi roles for this continuation are quality diagnosis/fix, exact-SHA hosted CI evidence, independent source/parity review, and durable receiving receipts. Source Codex remains lead. The receiving Codex acknowledged the published SHA above after independent target/live inspection. A corrective commit still requires gate publication, complete app/native/quality acceptance, fresh clean parity and a changed-SHA receiving acknowledgment. Keep the task in progress until those steps finish. Preserve the protected stash, ignored material and unfinished tasks. No cleanup or local validation is authorized.

### Hosted result and phone-layout follow-up

The first locator correction was published as `98affb0fb062ffc4a254b8ce8fda2811ecade57e`. Quality run `46152033239` still failed the same save-interactivity assertion on Linux and Windows. The source gate passed. Each host reported 390 passing tests, one failing test and one skipped test. Browser and authored-content checks remained skipped. The earlier source review and locator correction did not establish a passing fixture.

The fixture explicitly selects `AppFormFactor.phone` at 1100 by 850 logical pixels. The pinned core routes that form factor through the phone editor without a large-screen scope. At this height the quick bar fits, so the More menu omits its fallback save action. `workbench-menu-save` exists in other menu layouts but is absent from this tested layout. The real phone save control is keyed `quick-save`. The follow-up uses that control directly and retains the existing hit-testability assertion, actual UI tap and all disk/session assertions. Review the active form factor and visibility conditions before choosing a control locator; a key existing in source does not prove that control exists in the tested layout.

Native run `46152755279` passed at `98affb0`, including its 20-payload hosted verifier. Application run `46152750080` encountered an independent iOS SDK-download DNS failure before the app build. Its failed attempt and any bounded infrastructure retry remain separate from the fixture result. All successor-SHA acceptance, gate, clean parity and receiving acknowledgment requirements still apply.

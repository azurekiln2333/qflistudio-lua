# Independent migration acceptance review

Historical reviewer: Herdr w5Y:p5. Current coordinator: **w5Y:p1 (source Codex)**.

November 27 update: `research/directive-20261127.md` supersedes conflicting coordination in this historical review. Only the orchestrator publishes after reviewed local commits and clean source main; the gate is not extra human review. Both final worktrees must be genuinely clean, target Codex w6R:p1 acknowledgment is mandatory, and no cleanup/deletion is authorized. p2 sanitized this report without rereading private originals. Public Git/run/source-review evidence below is retained with its observation limits, not recertified.

## Scope and verdict

This is a source/Git review, not a passing execution result. The first pass was report-only. The coordinator subsequently assigned this worker three new quality-gate source files: `.github/workflows/quality.yml`, `tools/ci_source_checks.py` and its independent `tools/test_ci_source_checks.py`. No other implementation or planning file was changed by this worker. **Current coordinator p1 must independently review this worker's quality implementation; this report does not approve it.** Independent review of p3/p4 remains in scope.

No fetch, pull, merge, stage, commit, push, local test, lint, build, dependency installation, generation, package download, restoration, stash operation, deletion or WSL operation was performed. No other product checkout was inspected. Git reads used `--no-optional-locks`.

**Acceptance remains pending.** Branch ancestry and destination preflight passed only at the historical observations below. Cloud/package/intermediate acceptance, final publication, both final clean statuses and target Codex acknowledgment are not established here. P4's later source handoff is named at the end of this report; initial gaps below are not a claim about the eventual final diff.

Historical runs Full applications `44010859843` and Native libraries `44010859861` succeeded at baseline `2edc9b0`, as confirmed by the coordinator. They are not final-SHA evidence. No new workflow was dispatched by this reviewer.

## Observation clock

The audit window ended at `2026-11-26T19:32:30Z`. The local shell displayed `2026-11-27T03:32:30+08:00`. These are the same instant. Live listings and target checks below were taken immediately before that clock observation. Recheck them immediately before publication/cutover because concurrent agents and remote writers can change the state.

## Live branches and ancestry

Source: the existing Lua checkout. Local integration branch: `main`. Personal absolute checkout paths are omitted from this public report.

`git ls-remote --heads <configured-remote>` succeeded for all five remotes. It reads advertisements without fetching or changing refs. Every remote advertised exactly one branch, `refs/heads/main`.

| Tip | Full object ID | `tip` ancestor of local `main` | `main` ancestor of `tip` | `main...tip`, main-only / tip-only |
| --- | --- | --- | --- | --- |
| Local `main` | `2edc9b0417775374af2b60d3f22bc34c08bc5c47` | yes | yes | 0 / 0 |
| Live `github/main` | `2edc9b0417775374af2b60d3f22bc34c08bc5c47` | yes | yes | 0 / 0 |
| Live `cnb/main` | `74581a8a302be9c8f060538d6c8423b1bbc62557` | yes | no | 19 / 0 |
| Live `gitcode/main` | `74581a8a302be9c8f060538d6c8423b1bbc62557` | yes | no | 19 / 0 |
| Live `gitee/main` | `74581a8a302be9c8f060538d6c8423b1bbc62557` | yes | no | 19 / 0 |
| Live `origin/main` (GitLab) | `74581a8a302be9c8f060538d6c8423b1bbc62557` | yes | no | 19 / 0 |

Each live tip passed `git cat-file -e <sha>^{commit}`. **No missing objects.** Each cached `refs/remotes/<remote>/main` and symbolic remote HEAD resolved to the corresponding SHA above and passed `git merge-base --is-ancestor <tip> main`. `refs/heads/main` was the only local branch. Thus no observed local or advertised remote branch requires integration at this snapshot. Ancestry was established by object reachability, not inferred from timestamps or the 19-commit count.

Source publication must explicitly use remote **`github`**. Source **`origin` is GitLab**, with HTTPS fetch and SSH push URLs. Neither the reviewer nor the target may publish to it.

## Destination identity and read-only preflight

Herdr `pane get w6R:p1` identified target Codex in the destination `qflistudio-lua` clone. No agent was started/stopped or prompted to update it by this reviewer. A then-reported Codex 403 and destination Pi `w6R:p2` readiness were historical transport observations only. The November 27 directive requires target Codex acknowledgment; Pi readiness cannot close handoff. Report an unavailable receiving Codex as blocked to p1.

Observed destination facts:

- Independent, non-shallow checkout. Git directory is its own `.git`, with no object alternates.
- Branch `main` tracks `origin/main`. Both were `2edc9b0417775374af2b60d3f22bc34c08bc5c47`.
- Sole remote is `origin`, fetch/push `https://github.com/azurekiln2333/qflistudio-lua.git`. No configured push URL override or URL rewrite was found.
- `git status --porcelain=v1 --untracked-files=all --ignored=matching` returned no entries.
- No `MERGE_HEAD`, `CHERRY_PICK_HEAD`, `REVERT_HEAD`, `REBASE_HEAD`, rebase directory, sequencer or index lock was present.
- Destination root tree was `e535d59be8ee51522ef3f92e760eecbb93d23579`, identical to the source's **committed** baseline tree.

Preflight passes only for a later coordinator-controlled fast-forward update after final cloud acceptance. Matching committed tree IDs do not include source WIP or ignored recovery files. The former allowance for private source-status exceptions is superseded; both final statuses must be empty. Do not recursively copy/hash the two checkout directories as a tree-comparison substitute: both use `core.autocrlf=true`, and local metadata/outputs are outside the Git tree.

## Preservation attestation and protected material

Private-original fingerprints and sizes from the earlier review have been removed from this prospective public report. Do not reread or rehash private originals to reconstruct them. The user/p1 now attests that private OHOS/scratch were preserved byte-for-byte in separate user-only restricted storage, scratch was moved there, and exact independent copies exist for all 51 inventoried recovery-material/journal files. Keep vault paths and digests private. This sanitation worker has not independently certified those bytes.

The public unsigned OHOS profile was generated from the committed baseline without credentials/signing material and committed as `516df06f3df04647bec934cf1ed1852bba60facf`. Prior source-exception language is superseded: both final checkouts must return empty `git status --porcelain --untracked-files=all`, with neither private exception and no status-hiding workaround. This is a final requirement, not a current clean-state observation.

Non-recursive metadata inspection found the explicitly named recovery patches, snapshots and evidence roots in `research/cleanup-inventory.md` still present. This includes the eight named `build/` patch/source files, `build/terminal-polish/`, the named `.dart_tool/content-*` snapshots and patches, `registry_lock_probe.dart`, `web-ui-zh.txt`, `ohpm-lock-repair-20261008/`, historical build/report/package roots and OHOS output/intermediate roots. Dependency/ephemeral roots were not traversed. The nested `build/app-ci/sdk-audit` checkout was not entered.

The retained-path presence observation is historical. p1's later attestation establishes independent verified copies of the 51 inventoried files, not Git/public equivalence for each ignored patch/snapshot. That equivalence remains unproven. Keep old ignored trees in place and do not repeat moves, restoration or backup verification. The 32-entry cleanup inventory is historical reference only, not removal authority. No private signing configuration, key or SDK/cache tree belongs in the candidate or cloud intermediates.

Pre-existing public Git history contains old OHOS signing configuration even though current main is unsigned. Credential validity/revocation is unknown and requires owner security review. Preserve history; do not reproduce/fingerprint the old configuration, rewrite history, contact anyone about credentials or change them.

## Trellis coverage snapshot

Baseline `git ls-files .trellis/tasks` contained **185 tracked task files**. Working-tree inventory additionally contained the two bootstrap files, six installer files and the expanding migration task. At the inspected snapshot the migration had nine files, before this report. Do not use a fixed 199-file initial count as final completeness proof.

Preserve all 12 active task records and four archived task records. The unfinished bootstrap and store-readiness parent/child relationships must remain unfinished. Preserve the archive relationship between the application CI task and its GPL child. Existing active `branch == base_branch == main` records are a documented legacy archival limitation, not permission to complete/archive them.

Baseline portability blockers observed before p4's changes:

1. Root `.gitignore:84-95` excludes `.agents`, Trellis scripts/config/workflow/specs/bootstrap and journals. Only six of 23 local spec files were tracked. The root AGENTS file points to currently unpublished workflow/skills.
2. Tracked `.codex/hooks/inject-workflow-state.py` and `inject-subagent-context.py` import `.trellis/scripts/common/active_task.py`; task/context code has a transitive common-module closure. These inputs are absent from the committed baseline. Preserve a reviewed complete closure, not just the two entry scripts.
3. Active legacy manifests use both `file` and `path`. `10-09-terminal-polish` contains two external `../qfli_studio_core/...` references. The other missing baseline context targets include code-reuse/cross-layer guides, component guidelines and content-import spec. Portable resolution must retain the pinned core contract without copying another checkout.
4. Seven journal sessions exist in the ignored journal. A tracked session-by-session project record must retain decisions, evidence and pending work without runtime identity/private signing paths. Required coverage: September 30 Lua/FFI foundation and device deferral; October 26 offline IDE publication, strict-output mismatches, incomplete umbrella/device gates; October 28 OHOS release and artifact receipt; October 29 Android install/launch receipt and limits; November 17 native CI; GPL alignment; full app CI/signing/browser limits. Preserve historical receipts and distinguish them from current acceptance.
5. Keep nested `.trellis/.gitignore` exclusions for developer identity, session pointers, `.runtime`, agent logs, temp/update files and bytecode when exposing portable tooling. Never stage local journals or whole ignored folders by default.
6. Source tooling still assumed sibling `../qfli_studio_core` at this snapshot. Required portable directory is `../qflistudio-core`, with unchanged Dart package name and core pin `573d1b6eecf1c2b392ad753264a5a09f62f8335e`. Apply consistently to declarations, lockfile, fixtures, helper binding validation, Actions and documentation.

Cloud validation must inventory the candidate Git tree, resolve every required context reference, and exercise the hook/module dependency closure in a clean checkout. Mere local existence or an ignored skill list cannot pass R2. Re-review p4's precise file list and final diff when ready.

## Complete project-test mapping

There are **31** `test/*_test.dart` files. At this snapshot `tools/ci_app_build.py:628-634` explicitly ran only the two Web VM tests and the Chrome test. Thus **28 files had no workflow invocation**. Proposed host validation belongs in Actions only; it is not a local execution request.

Mapping key:

- **VM**: complete Flutter VM/widget suite in desktop Actions after both native runtimes are built. Linux covers POSIX behavior; Windows covers Windows-only behavior. A macOS run adds its loader/process-symbol behavior if included by p3.
- **Web VM**: existing app Web job's model/widget test invocation.
- **Chrome**: existing app Web job's browser invocation. The browser-only test must not be compiled into an explicit VM-file list.

| Test file under `test/` | Required cloud environment | Snapshot mapping / important qualification |
| --- | --- | --- |
| `code_import_service_test.dart` | VM on Linux and Windows | gap; Windows-only case at line 444 |
| `content_import_workflow_test.dart` | VM/widget | gap; optional screenshots are not core acceptance |
| `lua_app_test.dart` | VM with Lua + Script | gap; default runtime constructors |
| `lua_catalog_audit_test.dart` | VM with Lua | gap; honors explicit Lua env in selected probes |
| `lua_code_analyzer_test.dart` | VM with Lua | gap |
| `lua_content_catalog_test.dart` | VM | gap |
| `lua_content_execution_test.dart` | VM with Lua, full content opt-in | gap; missing bridge currently marks tests skipped |
| `lua_content_repository_test.dart` | VM | gap |
| `lua_debugger_page_test.dart` | VM/widget with Lua | gap |
| `lua_debugger_test.dart` | VM with Lua | gap; compile-time `QFLI_LUA_TEST_LIBRARY` |
| `lua_editor_tools_test.dart` | VM with Lua | gap |
| `lua_named_workspace_test.dart` | VM | gap |
| `lua_offline_platform_test.dart` | VM with mocked channel | gap; not an OHOS device result |
| `lua_runner_shell_test.dart` | VM, actual POSIX shell on Linux | gap; explicit shell-unavailable skip on unsupported host |
| `lua_studio_debugger_test.dart` | VM with Lua | gap; compile-time Lua path and Windows path behavior |
| `lua_tempfile_test.dart` | VM with Lua | gap; compile-time Lua path |
| `lua_terminal_commands_test.dart` | VM with Lua | gap; compile-time Lua path |
| `lua_tools_page_test.dart` | VM/widget with Lua | gap; default runtime constructor |
| `lua_tools_test.dart` | VM with Lua | gap; default runtime constructor |
| `product_editor_analysis_test.dart` | VM/widget | gap |
| `product_highlighting_test.dart` | VM/widget | gap |
| `script_acceptance_test.dart` | VM with Lua + Script and full acceptance define | gap; full1282 registration is opt-in |
| `script_code_analyzer_test.dart` | VM with Script | gap |
| `script_report_export_test.dart` | VM on POSIX and Windows | gap; POSIX symlink/`..` case intentionally skips Windows |
| `script_toolchain_test.dart` | VM with Script | gap |
| `script_tools_page_test.dart` | VM/widget with Script | gap |
| `shell_code_analyzer_test.dart` | VM | gap |
| `startup_test.dart` | VM/widget with mocked channel | gap; not device startup acceptance |
| `web_app_test.dart` | Web VM (also portable VM suite) | existing invocation |
| `web_browser_test.dart` | Chrome, `@TestOn('browser')` | existing invocation; source browser, not built release bundle |
| `web_workspace_test.dart` | Web VM (also portable VM suite) | existing invocation |

### Required non-skipping runtime and opt-in conditions

- Set runner environment `LUA_CONTENT_FULL=1` for the authored-content test; otherwise it selects a sample of 12 lessons/examples.
- Supply compile-time `--dart-define=SCRIPT_FULL_ACCEPTANCE=true`; otherwise `script_acceptance_test.dart:530` does not even register the full1282 assertion. Retain authored strict-output mismatch evidence; do not silently rewrite expectations or redefine historical device gates to make the report green.
- Supply explicit paths for tests that consume `QFLI_LUA_LIBRARY`, `QFLI_SCRIPT_LIBRARY` and compile-time `QFLI_LUA_TEST_LIBRARY`.
- **Environment variables alone are insufficient.** `LuaToolchain()` and `ScriptToolchain()` default loaders do not read those environment variables. `lib/lua_toolchain.dart:286-317` searches `native/build/<host>/libqfli_lua.*` before the system loader. `lib/script_toolchain.dart:388-423` also searches `native/build/script-<host>/script/libqfli_script.*`. Stage runner-built libraries into valid default paths or configure the loader so default constructors work.
- Before the suite, require a fail-closed real Lua/Script smoke. A missing bridge must fail acceptance, not yield a successful suite consisting of skipped authored-content tests. Retain test counts and intentional platform skips. Linux must execute POSIX shell/symlink cases; Windows must execute its import regression.

### Other validation entry points

| Entry point / class | Current Actions mapping | Required acceptance evidence |
| --- | --- | --- |
| `tools/test_ci_app_build.py`, `tools/test_ci_app_installers.py` | app matrix `Verify package failure boundaries`, ordinary unittest discovery | add Python `-S` discovery too; each intended runner must execute both modes |
| New intermediate verifier/helper tests | not present in snapshot | explicit unittest discovery and negative cases, normal and `-S` where stdlib-only |
| `native/test/qfli_lua_test.c` | native desktop helper builds `qfli_lua_test`, then CTest | four host entries, JUnit/logs and no empty test pass |
| `native/script/test_native.py` | native desktop helper invokes real-library probes | four host entries; Android/OHOS/iOS remain cross-compiled, not runtime-tested |
| `tools/lua_stdin_smoke.dart` | absent | Actions Dart invocation with real Lua library; retain success record |
| `tool/verify_lua_content.dart` | absent | full authored Lua verifier on runner; no sampling; nonzero mismatch exit |
| `tool/lua_content/audit_original_lua_content.dart` | absent | map as historical diagnostic if still required; never overwrite a tracked research default on a verification run; retain mismatches, do not treat exit 0 alone as exact-output acceptance |
| `script_acceptance_test.dart` full1282 / imported `bin/*` audits | absent | opt-in VM execution plus report gates and known strict-output limits above |
| `tools/inspect_lua_hap.py` | helper imports its binding/ELF/assets routines | distinguish imported routine coverage from complete CLI/device acceptance |
| `tools/build_ohos_audit.ps1`, `tool/lua_device_probe.dart` | no runnable device mapping at snapshot | inventory as device-specific/deferred; keep real device checks unclaimed |
| `actionlint`, Python syntax, `scripts/ste-lint-zh.py`, Flutter analysis | absent at snapshot | explicit Actions commands for changed sources, workflows and documentation; fail on errors |
| `scripts/ste-lint-zh.py --selftest` | absent | map linter regression to Actions if linter behavior is in scope |
| Trellis hook imports / manifest validation | absent | clean runner checkout, complete modules and supported legacy references |
| Generator `tool/generate_lua_content.dart` | not a test | no local execution; do not regenerate authored expectations to hide audit mismatches |

The scope is project-owned tests and validation entry points. Vendored Lua/QuickJS upstream suites are separate from this project's configured CTest/probe contract. Do not claim all upstream conformance tests merely because the native project builds.

## Open acceptance conditions (not the publication gate)

| ID | Owner | Finding and required closure |
| --- | --- | --- |
| B1 | p5 implementation, p1 independent review | Initial p3 audit found 28 unmapped Dart files. New quality workflow/helper/test source maps all 31 files, runtime default loaders, full Lua/SCRIPT opt-ins, normal/`-S` helpers and lint/analysis. This is not self-approved or a run result; p1 review and successful exact-SHA quality Actions evidence must close it. |
| B2 | p3 | Initial uploads lacked compiler intermediates. New producer capture, separate uploads, downstream verifier and negative fixture source are now present and independently reviewed as described below. Actual platform paths, nonzero target payloads, digests and installer behavior still require final-SHA cloud evidence. |
| B3 | p4 source handoff, p1 integration | P4 reports a reviewed portable closure, task/spec/seven-session coverage and pathname/context fixes. P1 owns reviewed commits; Actions at the exact published SHA must establish tracked completeness and fresh-clone behavior. No local pass is claimed. |
| B4 | p1 preservation, p2 public documentation | Record p1's private/51-file backup attestation without public fingerprints or private reads. Both final worktrees must be genuinely clean with no private exceptions. Keep old ignored trees; Git equivalence for each ignored recovery fragment remains unproven. |
| B5 | p1 coordination, orchestrator publication | After reviewed local commits and clean main, submit the exact-HEAD gate. Only the orchestrator pushes. Separately require apps/native/quality and runner-side package/intermediate verification at the published SHA, matching source/GitHub/target identities, both clean statuses and target Codex acknowledgment. Historical runs/Pi readiness cannot close acceptance. |

Signing remains unchanged: Android testing key; unsigned iOS/OHOS; ad-hoc macOS without notarization; Windows unsigned installer. Device acceptance, store readiness and release-bundle browser/file-picker acceptance remain separate. No new credential requirement is introduced by this review.

## Quality-gate implementation handoff (not independently approved)

The new `Source quality` workflow uses the existing SHA-pinned actions and pinned shared core. A source job fetches full application history on its runner, checks the exact 185 baseline task paths plus dynamic migration inventory, compiles tracked Python source in memory, checks p4's portable manifest and seven-session record, runs p4's portability checker in normal/`-S` modes, discovers every `test_ci_*.py` in both modes, and runs actionlint and scoped Chinese lint. Chinese lint gates added/changed Chinese Markdown lines since the migration baseline, retaining unchanged findings as debt without disabling a rule. The source job does not claim an all-history prose cleanup.

Linux and Windows host jobs reuse `ci_app_build.py init/setup-flutter` without building an application package. They compile/test both real runtimes with the unchanged native helper, copy Script into the default runtime search directory, and run explicit native probes plus default-constructor execution before the suite. They run all 30 VM files (28 non-Web files plus two Web VM files), enable full Lua and full Script registration, require mandatory tests in machine-JSON evidence, and fail on unknown skips or missing suites. Linux additionally enables/pre-caches Web, runs Chrome and the complete authored Lua verifier. The original-core Lua audit is diagnostic-only and writes to ignored runner report output, not historical tracked research. An acceptance job requires both source and host matrix results.

The quality helper has an Actions-only CLI guard. It checks minimum tracked runtime/skill/platform entry points, transitive common imports by AST, and both private-path exclusion and nested ignore protection. The minimum agrees with p4's reviewed 25-module closure, nine skill entrypoints and five channel references, without requiring unused local modules. Unit-test source covers the guard, runtime paths, absent/zero-byte libraries, machine-result completeness, at least one visible pass, mandatory registration, unexpected skips, platform-specific skips, missing suites, public/private closure, exact baseline manifest preservation, dynamic migration additions, seven-session fields and Chinese incremental scope. These tests have only been written/read in this review, not executed locally. Their execution belongs on Actions after orchestrator publication of p1's reviewed candidate. The final acceptance set is now **apps, native and quality on the same final SHA**, not the historical two-workflow baseline.

The generated runner-only default smoke was compared to the public Dart return types: Lua `LuaToolResult` and Script `ScriptToolResult` both expose integer `status` and string `output`/`error`; both toolchains expose string `version()`. Script also exposes a diagnostic list. The smoke requires status zero, exact `42\\n`, empty errors/diagnostics, exact Lua 5.4.8 and exact current QuickJS/TypeScript bridge identity. Cloud execution, not this static comparison, decides whether the APIs work together.

p4 dependencies: `.trellis/portable-files.json` schemaVersion 1 with the eight agreed groups, `.trellis/project-progress.json` schemaVersion 1 with sessions 1..7, and `tools/check_clone_portability.py` after the pinned sibling checkout. At quality source creation these three p4 files were still pending, so no portability pass is claimed. The existing report and both JSON manifests must remain coherent as new named records are added.

## Independent p3/p4 follow-up source review

Observation: `2026-11-26T20:45Z` (approximate read window, not a CI run).

p3 source review covered apps/native workflow wiring, `ci_app_build.py` capture ordering, installer orchestration, payload capture/verification and normal/`-S` fixture source. The original OHOS combined-artifact blocker was concrete: the verifier required a nonexistent root `SHA256SUMS`. p3 corrected it to verify the two named ABI directories independently, permitting the existing root setup reports. Added source fixtures cover combined OHOS success, absent ABI and tampered bytes. No local test was run.

Additional findings communicated to p3 and observed as source corrections:

- Fat Mach-O capture now reads every slice header and rejects linked slices presented as native objects; the fixture covers object versus linked slices.
- Intermediate verification inspects actual archived bytes, target architecture union and both Lua/Script bridge objects. Flutter collection now considers target build outputs as well as `.dart_tool/flutter_build`; actual per-runner locations remain a cloud gate.
- The temporary adjacent-statement syntax defect introduced during the fat-slice edit was reported immediately. A later read confirmed `category(...)` and `observed.append(...)` are separate statements.
- Installer evidence now requires platform-specific exact verification/signing/installation triples, not merely nonempty strings. The fixture includes false-signing/read-back rejection and a complete 23-container app artifact set.
- Linux RPM producer now extracts the actual compressed payload with `rpm2cpio | cpio` before comparison. The fake runner accepts the extraction cwd, and the Linux workflow installs `cpio`. A tampered-extraction negative case was requested in addition to existing header/DEB negatives.

Remaining p3 risk is execution, not a source-only platform-pass claim: real AOT/object paths, Windows compiler/runtime provisioning, multi-ABI outputs, downloaded package read-back and the full workflow set must pass on Actions. Native Windows capture's ordinary Bash Python relies on a suitable hosted interpreter unless explicitly provisioned; this was reported for pinning review.

p4 source review covered root AGENTS outside the managed block, narrowed ignore inclusions with nested private exclusions retained, portable pubspec/lock/helper/test paths, the seven-session JSON and the guarded fresh-clone checker. Package identity and core pin remain unchanged. The checker reads/import-loads the common/hook closure on a runner without invoking lifecycle main functions, supports legacy path/file records and restricts external context to the two named pinned-core paths. No other checkout was inspected. The final `.trellis/portable-files.json` and named implementation report were still pending at this read, so the declared closure/inventory cannot yet be finally reviewed. A historical session description that changed 20 assertions into 20 host profiles was returned to p4 for evidence-preserving wording.

The historical review included private comparison metadata; public values are intentionally removed. Do not repeat that operation under the current scope. Use the later sanitized p1 preservation attestation above, while retaining the explicit limit that public/Git equivalence of ignored patches/snapshots is unproven.

## Next review boundary

p1 independently reviews quality source and the named p3/p4 handoffs, without running local helpers. p4's `research/portability-implementation.md` and `.trellis/portable-files.json` now report a 285-input closure including all 13 migration task files; that is source/inventory evidence, not a cloud pass. Both task context manifests must reference the current directive, branch dispositions and portability implementation report. Report actionable source blockers to p1. Any later tracked report edit requires another reviewed commit, clean-source orchestrator publication and new exact-SHA Actions/cutover evidence. Final publication, cloud/package acceptance, both final clean statuses and target Codex acknowledgment remain pending here.

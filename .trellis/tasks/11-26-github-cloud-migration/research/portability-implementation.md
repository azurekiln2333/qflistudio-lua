# Clone portability and project-history implementation

Date: November 27, 2026. Owner: Herdr w5Y:p4. Active task: `.trellis/tasks/11-26-github-cloud-migration`.

## Scope, authority and evidence state

This report describes source edits and a named publication inventory, not a successful validation run. No local build, test, lint, analysis command, dependency installation, generation, packaging, payload download, WSL command or emulator command was run. No staging, commit, push, cleanup, restoration, stash operation or deletion was performed by this worker.

The current authority is `research/directive-20261127.md`. Source Codex w5Y:p1 remains coordinator. The orchestrator alone publishes after p1 submits the exact clean-source gate request. Both final checkouts must be genuinely clean, with no private source-status exceptions. The target Codex must acknowledge the verified receiving state. Historical Pi fallback, direct agent push authority and two-private-exception language are superseded. This worker did not inspect the destination checkout or any sibling repository. Reading the explicitly requested parent policy file did not extend repository ownership.

The source inventory baseline is commit `2edc9b0417775374af2b60d3f22bc34c08bc5c47`, tree `e535d59be8ee51522ef3f92e760eecbb93d23579`. Baseline task paths are retained, not necessarily byte-frozen: owner-reviewed sanitation of private historical content does not authorize dropping a task or erasing its project evidence. Final candidate publication, source quality, hook behavior, dependencies and package/intermediate correctness remain pending GitHub Actions at the actual published SHA.

## Exact named publication closure

`.trellis/portable-files.json` is the machine-readable list of repository-relative paths. It uses `schemaVersion: 1` and exactly eight `groups` arrays. It is a Trellis/context inventory, not a list of every source file in the application or every changed file in the migration. It includes itself as a runtime input and root `.gitignore` as a platform input. All listed inputs must be files in the candidate Git tree; local existence alone is insufficient.

| Group | Named files at this handoff | Contract |
| --- | ---: | --- |
| `baselineTasks` | 185 | Exact path set from the baseline commit's `.trellis/tasks` tree. Retain active/archive histories and relationships. |
| `bootstrapTasks` | 2 | `00-bootstrap-guidelines/{prd.md,task.json}`; bootstrap remains `in_progress`. |
| `installerTasks` | 6 | PRD, design, implementation plan, two context manifests and task record. Installer acceptance remains open. |
| `migrationTasks` | 13 | Six task/planning files and the seven named reports below. Refresh for every later public report. |
| `runtime` | 32 | 25 Python files, workflow, config, nested ignore, both portable JSON records and two agent instructions. |
| `specs` | 23 | Every current Markdown file under `.trellis/spec`; placeholders remain explicitly unfinished. |
| `skills` | 14 | Nine skill entrypoints plus five channel references. |
| `platform` | 10 | Root policy/ignore and eight existing Codex config, hook and agent inputs. |

The inventory currently names 285 files across these disjoint groups. Counts are observation aids, not substitutes for exact path comparison. The migration group is intentionally dynamic. Its seven reports are:

```text
.trellis/tasks/11-26-github-cloud-migration/research/acceptance-review.md
.trellis/tasks/11-26-github-cloud-migration/research/branch-dispositions.md
.trellis/tasks/11-26-github-cloud-migration/research/cleanup-inventory.md
.trellis/tasks/11-26-github-cloud-migration/research/directive-20261127.md
.trellis/tasks/11-26-github-cloud-migration/research/handoff-summary.md
.trellis/tasks/11-26-github-cloud-migration/research/portability-and-actions.md
.trellis/tasks/11-26-github-cloud-migration/research/portability-implementation.md
```

p2 owns the directive and task manifests. Adding this report to those manifests is an ordinary repository-relative context reference; no new external context exception is required. p5's `quality.yml`, `ci_source_checks.py` and `test_ci_source_checks.py`, and p3's CI sources are intentionally outside the runtime group. They remain normal reviewed migration source inputs and are documented by their owners.

### Python and agent dependencies

The six top-level Python inputs are:

```text
.trellis/scripts/__init__.py
.trellis/scripts/add_session.py
.trellis/scripts/get_context.py
.trellis/scripts/get_developer.py
.trellis/scripts/init_developer.py
.trellis/scripts/task.py
```

The 19 common-module inputs are:

```text
.trellis/scripts/common/__init__.py
.trellis/scripts/common/active_task.py
.trellis/scripts/common/config.py
.trellis/scripts/common/developer.py
.trellis/scripts/common/git.py
.trellis/scripts/common/git_context.py
.trellis/scripts/common/io.py
.trellis/scripts/common/log.py
.trellis/scripts/common/packages_context.py
.trellis/scripts/common/paths.py
.trellis/scripts/common/safe_commit.py
.trellis/scripts/common/session_context.py
.trellis/scripts/common/task_context.py
.trellis/scripts/common/task_store.py
.trellis/scripts/common/task_utils.py
.trellis/scripts/common/tasks.py
.trellis/scripts/common/trellis_config.py
.trellis/scripts/common/types.py
.trellis/scripts/common/workflow_phase.py
```

Source inspection followed common imports in the six entrypoints, three hooks and included common modules, including imports inside functions. The Actions check follows these imports by AST and then imports the named common definitions. `safe_commit.py` is a real dependency of task/session code, not approval to commit. `session_auto_commit: false` disables lifecycle auto-commits, and coordinator-only staging/commit authority still applies. No lifecycle command or `main` is invoked by the portability checker.

`common/cli_adapter.py`, `common/task_queue.py` and `scripts/hooks/linear_sync.py` have no import requirement in this chosen closure. They are not published implicitly. Config has no active task hook requiring the optional integration. The built-in minimal YAML parser keeps normal and `-S` imports independent of PyYAML/site packages. Channel guidance is included, but a channel CLI installation, its runtime state and optional integrations are not bundled into the Python closure.

The two portable agent instructions are `.trellis/agents/{check,implement}.md`. Existing `.codex/agents/trellis-{check,implement,research}.toml` files stay tracked as platform inputs. Root policy overrides their generic local-check instructions.

### Skills, specs and local-state exclusions

The nine skills are start, continue, before-dev, brainstorm, check, finish-work, break-loop, update-spec and channel. Only their named `SKILL.md` files are exposed. Channel additionally exposes `references/{command-reference,forum,progress-debugging,workers,workflows}.md`. Other installed skill trees and their optional dependencies remain excluded, rather than copying an ignored directory wholesale.

The 23 specs comprise ten backend, ten frontend and three shared guides. Backend application/native CI specs remain p3-owned. The content-import spec explains the difference between the sibling checkout name and Dart package identity. Bootstrap and scaffold placeholders are retained as unfinished work; this migration does not claim to have populated every generic guideline.

Root `.gitignore` uses named exceptions for scripts, agent docs and skills. `.trellis/.gitignore` retains developer identity, current-task pointers, `.runtime/`, `.ralph-state.json`, `.agents/`, agent/session/plan logs, temporary/update backup files and Python caches. Original `.trellis/workspace/` remains ignored. P5's Actions source gate uses `git check-ignore --no-index` probes for these protections and rejects tracked private/generated inputs. Those probes were not run locally. Neither a clean Git tree nor an ignored pathname establishes that recovery data is disposable.

## Persistent policy

Root `AGENTS.md` contains the full requested parent workspace policy verbatim after `<!-- TRELLIS:END -->`. Lua-specific additions follow it rather than editing the parent text. The additions preserve the pinned sibling/package distinction, the current directive, orchestrator-only push mechanism, clean source/target requirement and target Codex acknowledgment.

The cloud-only section covers local builds/tests through the parent policy and additionally forbids lint, format/type/static checks, generation, packaging, signing, artifact inspection and supposed harmless helper execution. Python `-S` is a runner validation mode, not a local exception. Source reading, text search, read-only Git inspection, editing and coordination remain allowed. Historical green runs are not current acceptance.

Controlled-Chinese rules retain one action per sentence, active voice, one term per concept, no semicolon-joined actions, instruction length at most 25 characters and explanation length at most 40. They remove empty verb constructions, stock phrases, marketing adjectives and vague words without changing modal confidence such as possible/maybe. The original lint entrypoint remains documented but may run only in Actions.

## Shared-core layout and immutable inputs

The required sibling directory is `../qflistudio-core`. The Dart package identifier and asset prefix remain `qfli_studio_core` and `packages/qfli_studio_core/`. The existing shared-core repository URL and vendored editor path `../qflistudio-core/vendor/re_editor` are unchanged. The initial implementation used core `573d1b6eecf1c2b392ad753264a5a09f62f8335e`; the later attempted candidate `476a30acee21dc486ee2849dd8064a7be665e4d5` remains historical evidence.

The November 28 CORE_REF wave selects immutable core `1ae4674a4b153701b0c3b3ff04b1a1b77a318611` and performs the previously deferred final-core bump. The previous coordinator selection under core-last section 3 was `573d1b6eecf1c2b392ad753264a5a09f62f8335e`. Baseline Full applications run `44010859843` completed successfully at Lua `2edc9b0417775374af2b60d3f22bc34c08bc5c47`, whose committed app helper and workflow name that historical core. At Lua `a9e7b89f2974fed3502baae4eecbe21079b7a196`, app run `45990274059` exposed attempted-core `UnicodeV11`, num-to-int and xterm `TargetPlatform.ohos` compatibility failures on Android, both macOS architectures and OHOS. Those core failures motivated the previous selection; independent runner and iOS failures belonged to that historical candidate. Update every active static pin together, publish through the gate, and rerun full app/native/quality acceptance, including actual hook/clone behavior and runner-side package/intermediate verification, on the new Lua SHA. The baseline success is prior compatibility evidence, not acceptance of the new migration candidate. Runtime, per-job, silent, implicit and floating fallback, branches, tags and unapproved commits remain forbidden. Record the selected SHA and fresh run evidence in `done.json`.

The path changes cover `pubspec.yaml`, `pubspec.lock`, three READMEs, filesystem fixtures, the original-content audit default, HAP core binding, legacy terminal context and historical audit sources. Historical report quotations are not blanket-renamed; package names and artifact paths such as `build/qfli_studio_core` are not checkout directory names.

P3 confirmed ownership of app/native/installers and uses checkout directory `qflistudio-core`. Text review found its app workflow pin, builder core/license paths and CI docs coherent with this contract. Native-only CI intentionally does not require core. No p3-owned file was edited by this worker. The portability checker requires the pinned sibling on Actions, including `vendor/re_editor/pubspec.yaml`, but this worker did not inspect or modify that checkout.

Other toolchain pins remain owned by p3. The currently documented Flutter-OH input is release `3.41.9+ohos-1.0.2`, commit `62357a93d653bf844f730bb1f4b7cc9e2139d14e`; this report does not claim a new toolchain build or remote verification.

## Hook and context resolution

The three tracked hooks are SessionStart, workflow-state injection and subagent-context injection. `.codex/hooks.json` currently wires UserPromptSubmit and SubagentStart. Tracking/importing SessionStart does not by itself enable it in every client. Client trust, user-level hook enablement, one-time approval and a real session identity remain host prerequisites; no identity/runtime pointer is published.

SessionStart readiness and task validation/listing now accept `file` or legacy `path`. The subagent reader already normalizes those keys into `file` entries. The terminal-polish implementation manifest retains six entries and legacy keys. Its only two external references are:

```text
../qflistudio-core/lib/editor/terminal_pane.dart
../qflistudio-core/lib/services/studio_profile.dart
```

The checker restricts those exact references to that manifest and the pinned sibling. It rejects other parent traversal or absolute context paths. All ordinary file/directory context targets must resolve to tracked repository inputs. `common.task_context._resolve_context_entry_path` retains archived self-reference remapping: an old task-root reference is rebound only to its matching `.trellis/tasks/archive/YYYY-MM/name` copy, with containment checks. Historical JSONL records are not rewritten to invent new completion evidence.

### Corrective hook materialization handoff

The final source review found that parsed-path and filesystem checks did not prove actual injection: `_read_file_bytes` rejected both approved sibling paths, while other local entries concealed the omission. The corrective change is confined to `.codex/hooks/inject-subagent-context.py`, existing `tools/test_ci_source_checks.py` and this report. No filenames or portable inventory entries are added. The coordinator owns the separate quality-spec/index contract update.

The hook now accepts `_read_file_bytes(base_path: str, file_path: str, *, jsonl_path: str | None = None) -> bytes | None`. Only the exact relative owner `.trellis/tasks/10-09-terminal-polish/implement.jsonl` may load the two exact paths listed above. `_materialize_jsonl_entries` supplies that owner to `_materialize_file`; directory entries and task artifacts receive no sibling authorization. The internal `_read_pinned_core_bytes(base_path: str, file_path: str, jsonl_path: str | None) -> bytes | None` rejects redirected manifest/core/file paths, absent files and a different Git toplevel or HEAD. Read-only Git probes use no optional locks, no replacement objects and a two-second timeout per process. They require selected core `1ae4674a4b153701b0c3b3ff04b1a1b77a318611`, aligned with every active static pin. The authorized CORE_REF wave and historical run/failure evidence are recorded above. Full acceptance must rerun on the newly published Lua SHA; an old successful run cannot certify materialization on the new candidate. Runtime, per-job, silent and implicit fallback remain forbidden. Alias paths, traversal and arbitrary external context remain unauthorized. Existing truncation and total-budget handling still apply.

If an exact approved owner/file pair cannot be verified or loaded, materialization emits `[Trellis: unavailable context — <approved public path>; approved pinned-core input could not be verified or loaded]`. This notice remains visible alongside valid local context. It includes no exception text, resolved machine path or working-file content. Unauthorized paths do not acquire this exception.

Actions-only regressions call real `get_implement_context` against the pinned runner checkout and require both complete committed contents. Runner-only fixtures exercise actual materialization with both legacy `path` and `file`, wrong owners/check manifests, aliases/absolute paths/traversal, directory entries, pin/toplevel mismatches, Git errors/timeouts, missing inputs and manifest/core/file/parent symlink escapes. Exact approved failures require the unavailable notice while local entries remain present. Symlink fixtures must run on POSIX; Windows may report an unavailable symlink privilege explicitly. Existing normal and `-S` `test_ci_*.py` discovery in the app and quality workflows includes these tests. Only source editing and read-back occurred locally. Tests, syntax, pin probes and integration behavior remain unexecuted pending Actions at the reviewed corrective SHA; the original portability checker alone is not materialization evidence.

The only accepted empty historical manifests are `10-08-ohpm-lock-repair/{check,implement}.jsonl`. They remain empty and planning; future subagent work must curate them explicitly. Five baseline in-progress tasks have `branch == base_branch == main`; retain that legacy archival limitation. A missing session pointer does not invalidate this explicitly assigned in-progress migration task.

## Seven-session project journal coverage

The original journal and both indexes were read as local sources and were not modified or copied. The personal index records all seven sessions. `.trellis/project-progress.json` publishes the project decisions, source commits, historical evidence, limitations and outstanding actions, not identity fingerprints, execution-session identifiers, device identifiers, private signing contents or private storage locations.

| Session | Date | Preserved project content and limits |
| --- | --- | --- |
| 1 | 2026-09-30 | Lua 5.4.8/FFI/editor tools, two commits and historical analysis/18 Flutter tests/CTest. Final install/UI unverified; Windows application needed C++ tooling. |
| 2 | 2026-10-26 | Reviewed 216-path foundation publication and README trio, publication/follow-up commits, four receipt hashes under exact-file attributes, 373 pass/1 skip, 20 defined full1282 host assertions passing, 800 retained historical strict-byte differences, OHOS not evaluated and 379 unchanged tested files. Full handoff exceeded 330000 ms at 355967 ms; device work deferred and R1-R14 remain open. No invented 20-host-profile claim remains. |
| 3 | 2026-10-28 | Normal-main OHOS ARM64 release with diagnostics disabled, historical package metadata, byte count and public artifact SHA-256. No new source commit; no current migration/device acceptance inferred. |
| 4 | 2026-10-29 | Historical Android ARM64 release/install/launch without clearing data, public APK size/hash, nondebuggable status and existing test certificate. No production-signing or complete offline-IDE acceptance claim. |
| 5 | 2026-11-17 | Native matrix, four commits, run 43925767369 with nine jobs/artifacts and limits. Old library artifacts do not prove the new compiler-intermediate contract. |
| 6 | 2026-11-17 | GPL-v3 alignment commit, three README declarations and retained third-party notices. No application acceptance inferred from licensing. |
| 7 | 2026-11-17 | Seven-platform/eight-job application work, seven commits, app run 43954515357 and native run 43954515341 at 6cb5aa9, public package/checksum evidence and signing limits. Distribution signing, device startup and release-bundle/file-picker browser acceptance stay separate. |

All twelve active task records remain represented, including the store-readiness parent and three children. Session completion does not complete their umbrella tasks. The current migration remains `in_progress`; final-SHA acceptance must include app, native and quality workflows, not historical runs alone.

## Preservation classification and no-cleanup boundary

The Preservation section of `research/directive-20261127.md` is the public source of the user-provided p1 attestation. It states private OHOS and scratch originals were backed up byte-for-byte in restricted storage, scratch was moved there, the public unsigned OHOS profile was prepared from committed non-signing fields, and p1 backed up 51 recovery-material/journal files and verified hashes. Old ignored trees remain in place.

This worker did not repeat those actions, inspect the vault, reread private bytes, verify backup permissions or reproduce private fingerprints/sizes. The attestation does not prove full Git equivalence or that every ignored source fragment was transferred. Source and destination must end clean without private-status exceptions. P1 owns the profile and preservation; this worker did not touch them.

| Material class | Git equivalence / current disposition |
| --- | --- |
| Reviewed public sources, named tasks/specs/skills and seven-session record | Named candidate inputs. Actual tracked publication and clean-clone behavior await the gate and Actions; not claimed merely because files exist locally. |
| `build/{content-import,content-safety,content-test-harness,core_editor_tools}.patch` and `.dart_tool/content-registry.patch` | Historical recovery inputs. Exact equivalence to current tracked source is unproven. P1's recovery backup is attested; retain old ignored trees. |
| `build/core_editor_*`, `build/editor_page_before_lua_tools.txt`, `.dart_tool/content-{before,fix-before,fix-work,registry-before,registry-work,test-before,test-work,work}/` | Source/test snapshots and recovery records. Preserve without bulk publication or Git-equivalence claims. |
| `build/terminal-polish/`, `.dart_tool/registry_lock_probe.dart`, `.dart_tool/web-ui-zh.txt`, `.dart_tool/ohpm-lock-repair-20261008/` | Mixed diagnostic/recovery inputs. Exact per-file disposition remains outstanding; do not relabel as disposable cache. |
| `build/app-ci/` including its nested checkout marker; audit/report/release/package outputs | Retained historical evidence. Nested checkout not entered. Final cloud payloads do not automatically replace every historical receipt. |
| OHOS output/intermediate roots, SDK/Pub junctions and dependency trees | Preserve. Do not follow external links, delete an ancestor or break retained symbol links. No WSL ownership inferred. |
| Original journals/indexes, identity, runtime/session state and private profile/scratch originals | Not public inputs. Seven-session project content is represented separately. Preservation follows p1's attestation, with no private storage details in this report. |

The earlier 32-entry logical-byte inventory is historical reference only. It is not permission to delete, repeat preservation moves, restore a profile, clean caches or unregister WSL. No reclaimed-space claim is made. Unclassified/private contents stay private until the responsible coordinator makes a separate disposition decision.

## Exact p4 change and inclusion boundary

The following tracked operational files were edited by this worker:

```text
AGENTS.md
.gitignore
.codex/hooks/session-start.py
README.md
README.zh-CN.md
README.zh-TW.md
pubspec.yaml
pubspec.lock
test/content_import_workflow_test.dart
test/lua_catalog_audit_test.dart
test/script_acceptance_test.dart
tool/lua_content/audit_original_lua_content.dart
tools/inspect_lua_hap.py
.trellis/spec/backend/lua-toolchain.md
.trellis/spec/backend/script-toolchain.md
.trellis/spec/frontend/browser-workspace.md
.trellis/spec/frontend/native-startup.md
.trellis/tasks/10-09-terminal-polish/implement.jsonl
.trellis/tasks/10-15-lua-store-readiness/research/_audit1.py
.trellis/tasks/10-15-lua-store-readiness/research/_audit2.py
.trellis/tasks/10-15-lua-store-readiness/research/_audit3.py
.trellis/tasks/10-15-lua-store-readiness/research/_audit4.py
.trellis/tasks/10-15-lua-store-readiness/research/_audit5_boundary.py
.trellis/tasks/10-15-lua-store-readiness/research/verify_lua_content.dart
```

New public records/source authored for this work are `.trellis/portable-files.json`, `.trellis/project-progress.json`, `tools/check_clone_portability.py` and this report. Previously ignored existing inputs edited for publication are `.trellis/.gitignore`, `.trellis/config.yaml`, `.trellis/workflow.md`, `.trellis/scripts/common/task_context.py`, `.trellis/agents/{check,implement}.md`, `.trellis/spec/frontend/content-code-import.md`, and the eight non-channel `SKILL.md` files listed in the skills inventory. Remaining runtime modules, channel guidance, scaffold specs and bootstrap records are reviewed existing inputs exposed by the named allowlist, not newly invented history. The exact inclusion set is the JSON manifest. P2 owns task-report sanitation and p3/p5 own their source changes; this report does not take authorship of those edits.

## Actions-only verification and remaining unknowns

The runner entrypoints are:

```text
python -B tools/check_clone_portability.py
python -B -S tools/check_clone_portability.py
```

The checker uses Python 3.11+ standard library, requires both `GITHUB_ACTIONS=true` and `GITHUB_RUN_ID`, expects full baseline history and the pinned sibling, and emits a compact JSON success summary only after checking named tracked inputs, baseline paths, spec/task inventories, common imports, source-only hook loading, six legacy terminal entries, archive/context resolution, both historical empty manifests, path layout, progress schema and persistent policy. It does not install dependencies, invoke a build or call task/hook lifecycle main functions. It has not been run locally, including under `-S`.

P5 owns the independent minimum-named/AST/private-ignore gate and normal/-S execution wiring. It does not require unused optional common modules. Its quality sources need independent review by the coordinator. Cloud validation still must establish:

1. Every named file is actually committed, no private/generated input slipped in, all final migration reports are inventoried, and p2's sanitized context references resolve.
2. Normal and `-S` imports/hooks and archived/legacy contexts work on a clean runner; user/client hook trust and session identity remain host-specific prerequisites.
3. Pinned core/editor dependency resolution, HAP binding and changed fixtures work in the real Actions layout.
4. App/native/quality workflows, actual compiler payload paths, installer read-back and runner-side download/digest verification pass for the same published full SHA. No historical pass closes this gate.
5. P1 obtains genuine clean source/target status, exact source/GitHub/target commit/tree equality, branch dispositions, gate result, target Codex acknowledgment and no-cleanup handoff. This worker does not certify those external steps.
6. Any remaining ignored-fragment equivalence or recovery disposition is resolved explicitly without publishing private material or deleting old trees.

Any later tracked edit, including a new report, changes the candidate and requires manifest reconciliation, a new clean-source gate publication and exact-SHA cloud evidence. Completion of this source handoff is not completion of the migration task.

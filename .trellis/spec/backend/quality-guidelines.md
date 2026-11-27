# Quality Guidelines

## Scope and trigger

All executable validation runs in GitHub Actions under the tracked root
`AGENTS.md` policy. Local source/Git inspection and approved source edits are
allowed. Do not run tests, lint, analysis, installers or dependency commands in
either developer checkout.

The `Source quality` workflow owns source inventory, portable Trellis closure,
Python helper tests, workflow/prose lint and native-backed Linux/Windows tests.
Application and native delivery contracts are in `application-ci.md` and
`native-ci.md`. Acceptance requires those workflows on the published candidate
SHA; a source review is not an execution pass.

Windows host jobs set `git config --global core.longpaths true` in a `pwsh`
step from `${{ github.workspace }}` before application or sibling checkout.
The runner-global setting also covers Git dependency checkouts performed by
`pub`. Do not rely on the application working directory before it exists or
change the pinned revision to avoid a path-length failure. This prerequisite
applies only on the GitHub-hosted runner, not in local checkouts.

## Signatures

The native Codex context hook is `.codex/hooks/inject-subagent-context.py`.
Its materialization entry points are:

```python
get_implement_context(repo_root: str, task_dir: str) -> str
_materialize_jsonl_entries(base_path: str, jsonl_path: str,
                           limits: dict[str, int], budget: _Budget) -> list[str]
```

Regression discovery uses `tools/test_ci_*.py` on Actions in both ordinary Python
and `python -S`. `tools/test_ci_source_checks.py` contains the hook regressions.
Do not execute the hook or its tests locally as a validation workaround.

## Contracts

Most context inputs must resolve inside the repository or its existing Trellis
root. The only approved external inputs belong to
`.trellis/tasks/10-09-terminal-polish/implement.jsonl`:

- `../qflistudio-core/lib/editor/terminal_pane.dart`
- `../qflistudio-core/lib/services/studio_profile.dart`

Authorize these exact manifest/path pairs, not a sibling-directory prefix.
The November 28 CORE_REF wave selects active core
`1ae4674a4b153701b0c3b3ff04b1a1b77a318611`. The previous coordinator
selection under core-last section 3 was `573d1b6eecf1c2b392ad753264a5a09f62f8335e`.
Baseline Full applications run `44010859843` succeeded at Lua
`2edc9b0417775374af2b60d3f22bc34c08bc5c47` with that historical pin. Attempted core
`476a30acee21dc486ee2849dd8064a7be665e4d5` remains historical evidence: app
run `45990274059` at Lua `a9e7b89f2974fed3502baae4eecbe21079b7a196` exposed
core `UnicodeV11`, num-to-int and xterm `TargetPlatform.ohos` compatibility
failures. Independent runner and iOS failures were separate at that historical candidate.
Require this one exact revision in every checkout, hook, helper and regression
assertion. Update every static pin together, publish through the gate, and rerun
full app, native and quality acceptance, including hook/clone checks and both
package/intermediate verifiers, on the new Lua SHA. The historical passing run
is historical evidence, not current acceptance. This authorized wave performs
the previously deferred final-core bump.
Do not use a floating ref, branch, tag, or runtime, per-job, silent or implicit
fallback. Check real path containment so a symlink, junction or traversal cannot
substitute another external file.
Retain the existing per-file and total context limits and binary handling.
The two approved contents must reach the actual implement-agent context in an
ordinary clean checkout, alongside the local entries and task artifacts.

## Validation and error matrix

| Input | Required result |
| --- | --- |
| Existing repository-local context | Preserve current materialization behavior. |
| Exact owning manifest, approved core file and matching pin | Materialize the file through the normal formatter/budget. |
| Same external path from another task or check manifest | Do not grant the external exception. |
| Unlisted sibling file, directory request or alternate spelling | Do not grant the external exception. |
| Wrong/missing core identity, missing file or escaped real path | Do not inject unverified external bytes. |
| Invalid external input alongside valid local inputs | Do not treat the local inputs as proof that the external input was included. |

No failure may widen the allowlist or read a private fallback. Diagnostics must
distinguish unavailable context from successfully injected content.

## Good, base and bad cases

Good: the terminal task requests both exact files from the pinned sibling, and
`get_implement_context` contains both file contents.

Base: a task uses only repository-local files; its existing content order,
format and budget behavior are preserved.

Bad: a different task requests an approved filename, or an approved path is
redirected outside the pinned sibling. The hook must not inject those bytes.

## Required tests

Exercise the actual hook functions with synthetic checkout fixtures on Actions.
Assert both approved contents appear in `get_implement_context`, rather than
only asserting JSONL names or independent filesystem resolution. Cover the
owning-manifest boundary, pin failure, arbitrary external paths, traversal,
symlink escapes, directory entries and unaffected local inputs. Keep negative
fixtures synthetic and avoid reading private profiles or backups.

The fresh-clone job also loads the portable file inventory, task context and
seven-session history with the pinned core checkout. Those structural checks
complement the hook materialization tests; neither substitutes for the other.

VM tests retain raw parser diagnostics with `dart:io` stderr output rather than
`print` or a lint suppression. The quality helper records both streams in its
runner report; preserve every diagnostic and source-range assertion.

## Wrong and correct

Wrong: accept parsed external JSONL names as proof of injection while the hook
silently drops their bytes and marks the remaining context complete.

Correct: enforce the narrow manifest/path/pin boundary in the hook and assert
that its real materialization path includes both approved contents. Report
runner validation as pending until the candidate's Actions run succeeds.

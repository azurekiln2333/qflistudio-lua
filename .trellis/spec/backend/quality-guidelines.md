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

Every application-repository checkout in `apps.yml`, `native.yml` and
`quality.yml` uses `${{ github.event.pull_request.head.sha || github.sha }}`.
This includes producer jobs, full-history source checks and downstream payload
verifiers. On pull requests, validate the exact candidate head rather than the
synthetic merge commit. On push or manual dispatch, validate the event SHA.
Shared-core checkouts keep the separately approved immutable core pin; the PR
expression must not replace it. The Source quality acceptance job sets
`SOURCE_COMMIT` to the same candidate expression and prints that value in its
step summary. Bind reports and cross-job package verification to the actual
checked-out candidate, not a different event or merge revision.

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
The December 4 consumer selection pins active core
`97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`, authorized by the user's
continuation of the coordinator's proposal for that exact SHA. The November 28
CORE_REF wave selected `8e031313ffc8d531c5a6b4d131f721f35da04c86`;
retain that pin as historical evidence. The previous coordinator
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
is historical evidence, not current acceptance. New exact-head Lua CI for this
pin wave remains pending. The accepted Core source receipt does not establish
Lua OHOS runtime acceptance.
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

### Public Trellis metadata

The December 2 rollout authorizes `.trellis/.version` and
`.trellis/.template-hashes.json` as public source, not session state. Both files
must be tracked, named in the portable inventory's `runtime` group, and required
by the source-quality public closure. The approved version stamp is `0.6.17`.
The template ledger requires exactly `__version: 2` and a nonempty `hashes`
object. Every entry uses a canonical repository-relative POSIX file path and a
lowercase 64-digit SHA-256 value. Reject absolute paths, drive prefixes,
backslashes, empty/root paths, traversal and noncanonical path spellings.

Ledger entries describe installed template provenance; they are not the public
clone inventory or a checksum of the edited project tree. The authorized ledger
includes intentionally excluded platform templates. Do not require those target
files to be tracked or present, open their private/local contents, or compare
current project bytes to the template hashes. The portable inventory separately
names the files that must exist in a clean checkout. Keep all existing runtime,
session, journal, local configuration, signing and generated-output exclusions
and ignore probes in force. Publishing these two metadata files authorizes no
other private state.

`tools/test_ci_portability.py` is a required CI regression module, discovered
with the other `tools/test_ci_*.py` suites in normal Python and `python -S`.
Runner fixtures cover valid metadata with absent ignored templates, wrong
versions/schema/hashes, single-backslash and traversal paths, plus README
inventory and link rules. `tools/test_ci_source_checks.py` covers required
metadata membership in the portable and public-closure inventories. These tests
must not read the excluded templates as fixtures.

### User README and developer-document boundary

Require English `README.md`, Simplified Chinese `docs/README.zh-CN.md`,
Traditional Chinese `docs/README.zh-TW.md`, and `docs/development.md` in the
tracked clone. Do not retain the old root Chinese README paths. Each user README
has 40–100 lines and ends with a literal Markdown link resolving to
`docs/development.md`. The root README uses `docs/development.md`; the two
Chinese files use `development.md` relative to `docs/`.

All three READMEs describe the product for users. Keep sibling core checkout and
vendor-editor instructions out of them. The pinned
`../qflistudio-core/vendor/re_editor` layout belongs in `docs/development.md`.
The clone checker enforces that developer location while preserving the Dart
package name `qfli_studio_core` and the exact core pin in build inputs. Regression
fixtures cover valid Markdown links, broken targets, missing content/inventory,
line limits, legacy locations and misplaced developer checkout instructions.

The hosted Chinese gate explicitly includes both `docs/README.zh-*.md` files
and excludes English `README.md`, including when its language-switch links
contain Chinese labels. Other changed Chinese Markdown retains the existing
migration-baseline added/changed-line policy. Preserve the linter self-test,
hard rules, detailed diagnostics and evidence report; moving the README paths
must not disable rules or exempt other new Chinese prose.

VM tests retain raw parser diagnostics with `dart:io` stderr output rather than
`print` or a lint suppression. The quality helper records both streams in its
runner report; preserve every diagnostic and source-range assertion.

## Wrong and correct

Wrong: accept parsed external JSONL names as proof of injection while the hook
silently drops their bytes and marks the remaining context complete.

Correct: enforce the narrow manifest/path/pin boundary in the hook and assert
that its real materialization path includes both approved contents. Report
runner validation as pending until the candidate's Actions run succeeds.

# Branch dispositions: read-only audit

November 27 coordination note: this is a time-bounded historical branch audit, not a publication or current clean-state certificate. The current directive is `research/directive-20261127.md`: w5Y:p1 leads, the orchestrator alone pushes after reviewed clean main, both final checkouts must be clean, target Codex acknowledgment is mandatory, and no cleanup/deletion is authorized. Personal absolute checkout paths are removed; public commit/ref/ancestry evidence is unchanged.

## Scope and observation window

- Task: `.trellis/tasks/11-26-github-cloud-migration`.
- Checkout: the existing source Lua repository.
- Live remote queries and the worktree snapshot ran from `2026-11-27T00:51:29.7913824Z` to `2026-11-27T00:51:34.0398756Z`.
- Each remote query completed successfully. The remote timestamps below identify the start of each query, not a simultaneous transaction across hosts.
- Current local `refs/heads/main`, before and after the snapshot: `2edc9b0417775374af2b60d3f22bc34c08bc5c47`.
- Main tree: `e535d59be8ee51522ef3f92e760eecbb93d23579`.
- This report is the only file created by this audit. No fetch, stage, commit, push, branch update, checkout, test, lint, build, dependency installation, cleanup or deletion was performed.

## Local branch and worktree

Exactly one local branch and one registered worktree were present.

| Local branch | Exact full tip SHA | Ancestor of current main? | Disposition |
| --- | --- | --- | --- |
| `refs/heads/main` | `2edc9b0417775374af2b60d3f22bc34c08bc5c47` | Yes, identical tip | Retain as the integration branch. Preserve all existing uncommitted work. This audit does not publish that work. |

The registered source worktree is attached to `refs/heads/main` at `2edc9b0417775374af2b60d3f22bc34c08bc5c47`. Its upstream is `refs/remotes/github/main`.

The pre-report `git status --porcelain=v1 --untracked-files=all` snapshot contained 121 entries: 32 modified tracked files and 89 individual untracked files. The index had no staged changes. These counts exclude ignored files and this report, which did not yet exist. No rebase, merge, cherry-pick, revert, sequencer or bisect operation marker was found.

The prior OHOS/scratch source-status exceptions were present in this historical snapshot; their contents were not read or changed for this audit. They are not permitted final exceptions. The later p1 preservation attestation and unsigned public profile commit `516df06f3df04647bec934cf1ed1852bba60facf` are recorded in the current directive. Both final statuses must be empty. Other existing work/recovery materials were left untouched; ignored recovery trees remain protected. This branch audit is not backup-equivalence proof or cleanup approval.

## Configured remotes

These are the configured fetch and push endpoints, not inferred aliases. No endpoint was changed or pushed to.

| Remote | Fetch endpoint | Push endpoint | Role and disposition |
| --- | --- | --- | --- |
| `github` | `https://github.com/azurekiln2333/qflistudio-lua.git` | `https://github.com/azurekiln2333/qflistudio-lua.git` | Canonical publication remote. Retain configuration. No publication in this audit. |
| `cnb` | `https://cnb.cool/azurekiln/qflistudio-lua` | `https://cnb.cool/azurekiln/qflistudio-lua` | Existing mirror. Retain without updating. |
| `gitcode` | `https://gitcode.com/azurekiln/qflistudio-lua.git` | `https://gitcode.com/azurekiln/qflistudio-lua.git` | Existing mirror. Retain without updating. |
| `gitee` | `https://gitee.com/azurekiln/qflistudio-lua.git` | `https://gitee.com/azurekiln/qflistudio-lua.git` | Existing mirror. Retain without updating. |
| `origin` | `https://gitlab.com/azurekiln-team/qflistudio-lua.git` | `git@gitlab.com:azurekiln-team/qflistudio-lua.git` | Existing GitLab remote, not GitHub. Retain without updating. |

## Every advertised remote branch

Read-only `git ls-remote --symref <remote> HEAD 'refs/heads/*'` returned exactly one branch from each remote. All five advertised `HEAD` as a symbolic reference to `refs/heads/main`. Every advertised branch tip already exists as a commit in the local object database.

The two count columns compare each tip with current local main. A tip-only count of zero means the advertised branch has no commit absent from current local main.

| Remote | Query started at UTC | Advertised branch | Exact full tip SHA | Ancestor of current main? | Tip-only commits | Main-only commits | Disposition |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `github` | `2026-11-27T00:51:29.8270433Z` | `refs/heads/main` | `2edc9b0417775374af2b60d3f22bc34c08bc5c47` | Yes, identical tip | 0 | 0 | Already identical to local main. Retain. No merge or ref update is needed for this observed tip. |
| `cnb` | `2026-11-27T00:51:30.9691532Z` | `refs/heads/main` | `74581a8a302be9c8f060538d6c8423b1bbc62557` | Yes, strict ancestor | 0 | 19 | History is already reachable from local main and advertised GitHub main. Retain mirror unchanged. No merge is needed. |
| `gitcode` | `2026-11-27T00:51:31.2850436Z` | `refs/heads/main` | `74581a8a302be9c8f060538d6c8423b1bbc62557` | Yes, strict ancestor | 0 | 19 | History is already reachable from local main and advertised GitHub main. Retain mirror unchanged. No merge is needed. |
| `gitee` | `2026-11-27T00:51:31.8579728Z` | `refs/heads/main` | `74581a8a302be9c8f060538d6c8423b1bbc62557` | Yes, strict ancestor | 0 | 19 | History is already reachable from local main and advertised GitHub main. Retain mirror unchanged. No merge is needed. |
| `origin` | `2026-11-27T00:51:32.4203571Z` | `refs/heads/main` | `74581a8a302be9c8f060538d6c8423b1bbc62557` | Yes, strict ancestor | 0 | 19 | GitLab history is already reachable from local main and advertised GitHub main. Retain remote unchanged. Do not publish to this remote. |

No other `refs/heads/*` branch was advertised by these queries. This statement does not cover hidden server refs, pull-request refs, tags or unadvertised/deleted branches.

## Stored remote-tracking refs

These local refs were inspected without refreshing them. Each stored branch tip matched its corresponding live advertisement. The symbolic HEAD entries below are aliases, not additional branches. Each alias resolved to the full SHA in its row and was therefore also an ancestor of current main.

| Stored branch ref | Exact full tip SHA | Stored symbolic HEAD alias | Ancestor of current main? | Disposition |
| --- | --- | --- | --- | --- |
| `refs/remotes/github/main` | `2edc9b0417775374af2b60d3f22bc34c08bc5c47` | `refs/remotes/github/HEAD` -> `refs/remotes/github/main` | Yes, identical tip | Retain both refs unchanged. |
| `refs/remotes/cnb/main` | `74581a8a302be9c8f060538d6c8423b1bbc62557` | `refs/remotes/cnb/HEAD` -> `refs/remotes/cnb/main` | Yes, strict ancestor | Retain both refs unchanged. |
| `refs/remotes/gitcode/main` | `74581a8a302be9c8f060538d6c8423b1bbc62557` | `refs/remotes/gitcode/HEAD` -> `refs/remotes/gitcode/main` | Yes, strict ancestor | Retain both refs unchanged. |
| `refs/remotes/gitee/main` | `74581a8a302be9c8f060538d6c8423b1bbc62557` | `refs/remotes/gitee/HEAD` -> `refs/remotes/gitee/main` | Yes, strict ancestor | Retain both refs unchanged. |
| `refs/remotes/origin/main` | `74581a8a302be9c8f060538d6c8423b1bbc62557` | `refs/remotes/origin/HEAD` -> `refs/remotes/origin/main` | Yes, strict ancestor | Retain both refs unchanged. |

## Method and limits

The audit used only read-only Git inspection and live ref advertisement:

- `git --no-optional-locks remote -v`.
- `git --no-optional-locks symbolic-ref --short HEAD` and `rev-parse` for HEAD, main, its tree and operation-marker paths.
- `git --no-optional-locks for-each-ref` over `refs/heads`, `refs/remotes` and `refs/replace`.
- `git --no-optional-locks worktree list --porcelain`.
- `git --no-optional-locks status --porcelain=v1 --untracked-files=all` and `diff --cached --name-status --no-renames`.
- For each of the five named remotes: `git --no-optional-locks -c gc.auto=0 -c maintenance.auto=false ls-remote --symref <remote> HEAD 'refs/heads/*'`.
- `git --no-optional-locks cat-file -e <tip>^{commit}` to establish local commit availability.
- `git --no-optional-locks merge-base --is-ancestor <tip> <main>` and `rev-list --left-right --count <main>...<tip>` to inspect graph reachability and differences.
- Additional ancestry inspection used `--no-replace-objects` for both distinct observed tips. Both returned exit code 0. The repository is not shallow, has no `refs/replace` entries and has no `.git/info/grafts` file.

`GIT_OPTIONAL_LOCKS=0` disabled optional locks. Remote queries used noninteractive authentication. No fetch was used, so no remote-tracking refs or FETCH_HEAD were refreshed. No project helper, test, lint or build command was executed. No CI payload was downloaded. Only the requested Markdown report was written.

## Conclusion

At this observation window, all local and advertised remote branch histories are already contained in current local main and the matching advertised GitHub main. No observed branch needs a merge, cherry-pick, force update or deletion. Retain all existing branches, tracking refs, remote configurations and worktree changes.

This result concerns committed branch history only. It does not establish publication of the uncommitted migration work, source quality, portability, installer correctness, cloud acceptance or destination cutover. Live advertisements are time-bounded. Re-audit them before any later publication or cutover if they may have changed.

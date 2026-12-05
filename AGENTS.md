<!-- TRELLIS:START -->
# Trellis Instructions

These instructions are for AI assistants working in this project.

This project is managed by Trellis. The working knowledge you need lives under `.trellis/`:

- `.trellis/workflow.md` — development phases, when to create tasks, skill routing
- `.trellis/spec/` — package- and layer-scoped coding guidelines (read before writing code in a given layer)
- `.trellis/workspace/` — per-developer journals and session traces
- `.trellis/tasks/` — active and archived tasks (PRDs, research, jsonl context)

If a Trellis command is available on your platform (e.g. `/trellis:finish-work`, `/trellis:continue`), prefer it over manual steps. Not every platform exposes every command.

If you're using Codex or another agent-capable tool, additional project-scoped helpers may live in:
- `.agents/skills/` — reusable Trellis skills
- `.codex/agents/` — optional custom subagents

Managed by Trellis. Edits outside this block are preserved; edits inside may be overwritten by a future `trellis update`.

<!-- TRELLIS:END -->

# QFLI product workspace rules

These rules apply to every agent and every repository under this directory.
The user requires all builds and tests to run on GitHub-hosted runners.

- Do not run local builds, tests, benchmarks, emulators, or native compilation.
- Do not run dependency installation, SDK installation, or dependency restore.
- Do not download build artifacts, installers, SDKs, or build caches to this workspace.
- Do not run Flutter, Dart, Gradle, CMake, Ninja, Xcode, Hvigor, or package-manager commands that generate output.
- Read and edit source locally. Inspect Git metadata and text without creating build or test outputs.
- Run validation through the repository's GitHub Actions workflows. Read results through GitHub API or log output.
- Keep artifacts on GitHub. Record immutable source revisions, run IDs, job conclusions, checksums, and signing limitations in Trellis.
- Keep durable Trellis tasks, specs, research, journals, and project instructions in version control. Keep local runtime/session state and secrets ignored.
- Use GitHub as the sole remote for migrated clones. Check both fetch and push URLs.
- Preserve another agent's work. Coordinate repository ownership and handoff through Herdr.
- Do not delete shared WSL distributions or old source workspaces without the owning coordinators' preservation decision.
- Folder names follow GitHub repository names. Shared core is `qflistudio-core`; its Dart package name remains `qfli_studio_core`.

Each repository must also commit these restrictions in its own AGENTS.md or project policy so fresh clones on another PC retain the rules. This parent file is a convenience copy, not a substitute for versioned repository policy.

Initial coordinated writer: SQL coordinator, Herdr w62:p1, 2026-11-26.

## Lua repository additions

Use the sibling checkout path `../qflistudio-core` for operational files and manifests.
Keep the Dart package identifier `qfli_studio_core`.
Keep the selected core commit immutable in every tracked pin, hook, helper and workflow.
The December 4 consumer selection pins `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`.
The user authorized this replacement by continuing the coordinator's proposal for that exact SHA.
The November 28 CORE_REF wave selected `8e031313ffc8d531c5a6b4d131f721f35da04c86`; retain it as historical evidence.
The previous coordinator selection under core-last section 3 was `573d1b6eecf1c2b392ad753264a5a09f62f8335e`.
Baseline Full applications run `44010859843` succeeded at Lua `2edc9b0417775374af2b60d3f22bc34c08bc5c47` with that historical pin.
Attempted core `476a30acee21dc486ee2849dd8064a7be665e4d5` remains historical evidence.
At Lua `a9e7b89f2974fed3502baae4eecbe21079b7a196`, app run `45990274059` exposed its `UnicodeV11`, num-to-int and xterm `TargetPlatform.ohos` compatibility failures.
The previous selection addressed those core failures, not the independent runner or iOS failures at that historical candidate.
Update every active pin together and rerun full app, native and quality acceptance on the new published Lua SHA.
The old passing run is historical evidence, not acceptance of the new core pin.
A later explicit user-authorized selection must replace every active pin consistently.
Do not use a runtime, silent, per-job or floating fallback.
Do not use a branch, tag or unapproved commit.
Earlier commit references stay recorded as historical evidence and are not rewritten.
The current pin wave requires new exact-head Lua CI and does not establish OHOS runtime acceptance.
Do not edit a sibling repository implicitly.
The reviewed inputs are listed in `.trellis/portable-files.json`.
The seven historical sessions are summarized in `.trellis/project-progress.json`.
Keep original journals, runtime state, secrets, private OHOS configuration, scratch files and protected recovery material local.
Keep unfinished tasks unfinished.
Follow the current migration directive in `.trellis/tasks/11-26-github-cloud-migration/research/directive-20261127.md`.
Agents must not run `git push`; publication uses the coordinator's orchestrator gate.
Both final checkouts must be genuinely clean, with no private status exceptions.
Require the destination Codex acknowledgment before declaring the handoff complete.

## Cloud-only execution policy

This repository adds the following restrictions to the parent policy. They apply to every local checkout and override generic skill, agent, workflow, spec and historical task instructions that request local validation.

- Do not run local lint, format checks, type checks, static analysis, code generation, packaging, signing or artifact validation. Do not download or unpack CI payloads locally.
- Do not execute project helpers in a purportedly harmless mode to bypass this rule. This includes Python `-S` passes, Chinese lint, smoke probes, native/compiler checks, browser runs and fresh-clone checks. Configure and run them only in GitHub Actions.
- Local source reading, text search, read-only Git inspection, source/document editing and coordination are allowed. Trellis context and lifecycle operations are allowed only for task bookkeeping. Approval to edit does not authorize staging, commits, pushes or destructive operations.
- Use the Actions run for the exact candidate commit as validation evidence. An older green run, an artifact name or a local source review is not a new pass. Report checks as pending until that run completes.
- Never treat ignored paths as disposable. Preserve private OHOS configuration, scratch originals, journals, runtime pointers and the protected patch/snapshot hold list. Do not clean, restore, stash or delete without a separate explicit scope approval.

## Controlled Chinese

改写中文技术文本时使用受控中文。
一句只写一个动作。
使用主动语态。
同一概念全篇使用同一术语。
不用分号连接动作。
指令不超过 25 字。
说明不超过 40 字。
删除 `进行 / 加以 + 名词` 这类虚动词结构。
删除 `需要注意的是`、`在一定程度上` 等套话。
删除 `无缝`、`强大`、`赋能`、`闭环` 等营销形容词。
删除 `若干`、`一些`、`相关` 等含糊词。
不得改动 `可能`、`也许` 等情态词。
置信度属于内容。
中文机械检查只在 GitHub Actions 运行。
检查入口是 `python <repo>/scripts/ste-lint-zh.py <文件>`。

## 协作规则（用户 2026-12-02 批准）

- 回答先给结论，再给证据（file:line、命令输出、SHA、run ID）。不写防御性、含糊的话。真不知道的事只说一句，并写明用什么检查解决。
- 界面文案直接陈述事实和数据范围，例如"统计从 {date} 开始"。不写"可能未包含……"这类提醒。
- 每完成一处改动就提交。提交信息用 Conventional Commits，英文祈使句。不加 AI 署名。
- 临时 worktree、仓库副本和临时文件只建在 `E:\MyNewProjects\Temp\<仓库>-<用途>-<YYYYMMDD>`。
- 检查通过并合入 main 后，把它们移到 `E:\MyNewProjects\Temp\ARecyclerBin\`。worktree 用 `git worktree move` 移动。不要自行删除任何文件，回收目录由用户清空。
- 不在仓库和工作区目录放临时文件。不提交缓存、日志、下载产物和密钥。
- 本机不跑构建、测试、分析和依赖安装。全部在 GitHub Actions 跑。gh 已登录，直接读 run 状态和日志。
- 每次推送后修到 CI 全绿再汇报。
- 仓库不放签名密钥。正式签名由私有仓 `qflistudio-release` 统一完成。仓库 CI 只产出未签名或 debug 签名的包。
- 改代码或工作流：先推到分支并开 PR。PR 上的 CI 全部 success 后才能合入 main。只改文档和 Trellis 记录可以直接推 main。
- 构建和测试工作流必须有 `pull_request` 触发，保证 PR 上能跑 CI。
- 只保留 `main` 一个分支。分支合入 main 后，删除本地分支和远端分支，把对应的 worktree 移到 `E:\MyNewProjects\Temp\ARecyclerBin\`。
- CI 状态用 gh 读：`gh run list --branch main`。main 最新提交的全部工作流都要是 success。
- 在 Git Bash 里用 herdr 发 `/new`、`/model`、`/thinking` 这类斜杠命令时，先设 `MSYS_NO_PATHCONV=1`，或改用 PowerShell。否则 Git Bash 会把 `/new` 改写成 `D:/ProgramFiles/Git/new`。
- Pi 用 `newapi/gpt-6.1-sol`，thinking 设为 `max`。断流、断开或超过 100 轮时，发 `/new` 后完整重派任务。
- Pi 遇到 429 或并发限制，重派 3 次仍失败时，切到 `newapi/deepseek-v4.1-flash` 再重派。新任务先切回 `newapi/gpt-6.1-sol`。

- README 只写给用户：英文 README.md，简繁中文放 docs/。构建、测试、CI、签名和验收记录写进 docs/development.md。

### December 2 rollout authority

For the user-approved product-rollout task, the December 2 GitHub commit and
PR instructions supersede the November migration-only publication gate.
The coordinator commits each completed change, pushes code/workflow changes
through a PR, and merges only after all PR workflows succeed. Documentation
and Trellis-only changes may publish directly to main. Cloud-only execution,
immutable core pins and preservation requirements remain in force.

Before moving an approved temporary worktree, run `git switch --detach` inside
it, then `git worktree move` to `E:\MyNewProjects\Temp\ARecyclerBin\` and remove
its merged branch refs. Preserve all files for the user to empty the recycler.

## w9X coordination policy (December 6, 2026)

This section applies to the w9X main coordinator and the four existing execution Pi.
It does not authorize new scope, new agents or new panes.

- No local builds or tests of any kind, no analysis, no lint, no dependency install
  or restore, no packaging, no emulators and no compilation.
- Validation runs only in GitHub Actions. Read results through `gh`.
- All temporary files and worktrees stay under `E:/MyNewProjects/Temp` only.
- Preserve the current scope. No new code authorization, no new agents, no new panes.
- Execution models are exactly `w9X:p2=newapi/gpt-6.1-sol` and
  `w9X:p3,w9X:p4,w9X:p5=newapi/deepseek-v4.1-flash`. All four use thinking `max`.
  The watchdog is separate.
- The coordinator selected `gpt-6.1-sol` with thinking `high` and fast mode.
- Operational retry ceiling is 100 attempts. Inspect the outcome before
  resubmitting a mutation.
- Never recursively rebroadcast.

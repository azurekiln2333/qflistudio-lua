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
The November 28 CORE_REF wave selects `1ae4674a4b153701b0c3b3ff04b1a1b77a318611`.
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
This authorized wave performs the previously deferred final core bump.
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
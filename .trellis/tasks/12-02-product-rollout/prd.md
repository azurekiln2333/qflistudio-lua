# Adopt product rollout rules and release artifacts

## Authority and scope

The user approved execution on 2026-12-02 of sections 0, 1 and 2 of
`../qflistudio-next/.trellis/tasks/12-02-product-rollout/prd.md`, including
the b0cd70c amendments. This task applies those requirements only to Lua.
The December authorization permits scoped commits and GitHub publication and
supersedes the November migration-only publication/receiving restrictions for
this task. Historical migration receipts and unfinished tasks remain intact.

## Requirements

- Append the approved collaboration section to AGENTS.md, including PowerShell
  or MSYS_NO_PATHCONV=1 for Herdr slash commands, PR checks, main-only closure,
  central signing, and preservation through ARecyclerBin.
- Review and commit existing Trellis 0.6.17 metadata only after establishing
  provenance. Preserve the user's untracked icon/ source.
- Audit UI/localization for defensive copy. Replace actual findings with
  factual scope/status in matching languages; preserve tutorial facts.
- Produce unsigned OHOS HAP and APP in Actions. Build APP through Hvigor
  assembleApp and retain empty signingConfigs.
- Confirm release APK production and expose Android/OHOS artifacts through
  `.github/release-artifacts.json` using the approved schema.
- Keep the core pin 8e031313ffc8d531c5a6b4d131f721f35da04c86 and OHOS bundle
  com.azurekiln.qfli.script unchanged.
- Ensure build/test workflows run on pull_request. Code/workflow changes use
  a PR and merge only after every PR workflow succeeds. Documentation and
  Trellis-only commits may go directly to main.
- Inspect all branches, worktrees and open PRs. Preserve obsolete unmerged
  work with archive tags before branch deletion. Move eligible temporary
  worktrees into ARecyclerBin after detaching; never delete files.
- Apply the approved section 5 follow-up: English README.md and matched
  Simplified/Traditional Chinese docs/README.zh-CN.md and docs/README.zh-TW.md.
  Use the actual app display name and user-facing features/platforms/onboarding.
  Move build/test/CI/signing/evidence material losslessly to docs/development.md.
  Read ste-zh SKILL.md and writing-rules.md; use the Chinese fluent mode.
  Commit each of the four documentation files separately. Update references
  and hosted Chinese lint targets to the new README paths.

## Acceptance

1. AGENTS contains the approved section and the detach/move sequence, with
   the documented terminology normalization required by hosted Chinese lint.
2. Trellis metadata provenance and UI audit dispositions are recorded.
3. Hosted artifacts contain release APK and unsigned HAP plus APP; runner
   validation covers their contents and failure handling.
4. The release manifest matches actual workflow, artifact names and IDs.
5. PR workflows succeed before merge. Every workflow on final main succeeds.
6. Final local/remote branch inventory contains only main, with no open PRs.
7. Trellis records immutable SHAs, run IDs and actual job conclusions.
8. Three README translations share facts/sections and each contains 40-100
   lines. Developer notes retain relocated details and links.

## Boundaries

All build/test/lint/analysis/install/package execution is hosted. Local work is
source inspection/editing, Git operations and task bookkeeping. No signing
secrets, sibling implementation changes or private material access. Temporary
material uses E:/MyNewProjects/Temp/qflistudio-lua-<purpose>-20261202 and moves
to E:/MyNewProjects/Temp/ARecyclerBin after completion. Preserve prior work.


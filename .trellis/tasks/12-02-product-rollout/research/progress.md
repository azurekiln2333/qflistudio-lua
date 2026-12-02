# Rollout progress

## Published changes

- `cce439d47cc446e72158464cc1d912b399f45c82`: approved collaboration rules.
- `b98ff7043508776679c3773fd232f0dc21e09154`: rollout task and manifests.
- `9a92813e3b743f259d6e375061fd9aaaa8e2edd0`: user README scope.
- `91d65bd`: Pi recovery and fallback instructions.
- `9d3700f`: verified Trellis 0.6.17 version and schema-2 hash ledger.
- `d479e1b`: UI copy audit; no interface edits were warranted.

PR #1 uses `feat/product-rollout-20261202` against `main`. Code and workflow
changes remain in that PR until every required workflow succeeds. CI acceptance
is pending. Earlier green migration runs do not validate this rollout.

## Ownership and preservation

- Main coordinator owns review, serial commits/pushes and final branch state.
- Pi p2 owns user READMEs in the detached worktree
  `E:/MyNewProjects/Temp/qflistudio-lua-readme-20261202`.
- Pi p3 owns OHOS APP packaging, inspection, release manifest and package tests.
- Pi p4 owns clone portability, prose targets and their quality contract.
- Pi p5 owns workflow changes and native source identity. The main coordinator
  owns Actions polling while p5 implements and reviews packaging.

The additional native implementation agent failed with HTTP 429 before editing.
Its portability scope transferred to p4. Pi connection recovery preserves the
same assigned scope and existing edits. All validation runs on GitHub Actions.

The user's `icon/QFLIScript.png`, private OHOS data, runtime/session material,
historical migration receipts and unfinished tasks remain outside this task's
commits. Temporary directories move to ARecyclerBin after validated integration.

## Queued follow-up

The user approved Lua's portion of the sibling task
`../qflistudio-next/.trellis/tasks/12-02-cross-app-toolchains/prd.md` after this
rollout. Implementation waits for the next coordinator `w6D:p1` to announce
the frozen contract. This rollout does not implement that follow-up.

## Editorial disposition

Source quality run `46724631640` reported `synonym-rotation` at AGENTS.md:107
because the copied policy used both `检查` and `校验`. Under the user's
instruction to fix CI, the coordinator normalizes only `校验通过` to
`检查通过`. The check-before-merge condition, worktree move command,
preservation requirement and all other policy requirements remain the same.
This is a documented editorial change to the verbatim source section, not a
claim of byte-identical copying. No lint exemption or rule disable is added.

# Rollout progress

## Published changes

- `cce439d47cc446e72158464cc1d912b399f45c82`: approved collaboration rules.
- `b98ff7043508776679c3773fd232f0dc21e09154`: rollout task and manifests.
- `9a92813e3b743f259d6e375061fd9aaaa8e2edd0`: user README scope.
- `91d65bd`: Pi recovery and fallback instructions.
- `9d3700f`: verified Trellis 0.6.17 version and schema-2 hash ledger.
- `d479e1b`: UI copy audit; no interface edits were warranted.
- `741b6c6497ab24e79ed2848f4a85c8196422f995`: documented policy terminology fix.
- `ebd4aa72a535088d0328647af6f4e9d0363fda01`: public metadata and README
  portability contracts, with required hosted regression coverage.
- `56ccee698cf36d0ee2a6a5ee2353ebc433522290`: English `README.md`.
- `2402f4e0724e1b314c1c06e1999a7dd244de2019`: `docs/README.zh-CN.md`.
- `081a6630b1f89b538e483d81ce12a4f037152d29`: `docs/README.zh-TW.md`.
- `eb9978e2026093a4558b3ac898e344fb83be65dc`: `docs/development.md`.
- `f9ad97d7496ff37ffb5e4d084947a5c58b7efe1c`: immutable candidate checkouts
  and native manifest identity, with hosted regression coverage.
- `5c16307810b1e9aaecaab2418e3be305e8978e3f`: disjoint Android and OHOS
  research for the queued cross-app contract, without implementation.
- `77244ac`: unsigned OHOS HAP/APP packaging, source-bound downstream
  verification, the central release manifest and package rejection tests.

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

## December 2 source reviews

Pi p4 reviewed all four frozen documents before integration. The three user
READMEs use QFLIScript and contain 63/67/67 lines. The development document
retains the original limits, commands and historical evidence. The sibling
main application's OHOS label is QFLIStudioN. Native QFLIScript and Web
QFLIScript Web titles differ; the READMEs follow the approved OHOS label.

An independent Trellis check reviewed the public metadata and portability
change, then the workflow/native identity change. Pi p4 also reviewed policy,
live README references and preservation boundaries across the rollout.
These were source reviews, not local executable validation or cloud passes.

At `f9ad97d7496ff37ffb5e4d084947a5c58b7efe1c`, the observed PR runs are
Source quality `46796154136`, Full applications `46796154156`, and Native
libraries `46796154255`. All were pending/queued at observation. Packaging
integration will create a new candidate and requires its own successful runs.
Earlier Source quality `46789116079` failed because the old clone checker
rejected the now-authorized template ledger. Its Linux and Windows host jobs
succeeded, but the workflow failed. That historical result is not acceptance.

The primary checkout retains the user's untracked `icon/QFLIScript.png`.
Final preservation must report that path rather than claiming an entirely
clean ordinary status. The documentation worktree retains its detached base
and edited files until the accepted integration permits the recycler move.

Pi p5 independently reviewed the production packaging change. Its finding was
fixed: APP-root and embedded-HAP pack.info now require identical SHA-256 values,
in addition to the fixed bundle identity and all other HAP member comparisons.
An independent Trellis check corrected the inner-module negative fixture and
added missing/ambiguous/empty APP, relocated output and tampered payload cases.
The application CI specification records the packer contract and release manifest.
These changes are committed; exact-candidate hosted execution remains pending.
PR #1 is ready for review and must not merge until all three workflows succeed.

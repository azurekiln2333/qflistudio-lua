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

PR #1 merged `e986c1f50e8475a72f82dd4c785d794986135248` into `main`
after all three candidate workflows succeeded. The merge commit is
`c9e8153af89db96ea990de1d20da4eee9347873a`. Both feature branch refs were
removed. [PR evidence](pr-evidence.md) records the exact runs and retry history.

## Historical implementation ownership and preservation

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
rollout. The Next coordinator initially froze the contract at
`8be1e97651bd7a3ebd64e1ef2018bd5328b8ee5c`. Lua acknowledged its Android
and OHOS ownership. A replacement immutable revision is pending for accepted
`stdinPresent`, authentication and artifact-expiry amendments. Shared codec
and receiver integration also requires the approved green Core implementation
SHA. This rollout does not implement that follow-up.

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

At this source review, the primary checkout retained the user's untracked
`icon/QFLIScript.png`. The documentation worktree still held its detached base
and edited files at the original Temp location. The final preservation section
below records the completed recycler move and continued icon preservation.

Pi p5 independently reviewed the production packaging change. Its finding was
fixed: APP-root and embedded-HAP pack.info now require identical SHA-256 values,
in addition to the fixed bundle identity and all other HAP member comparisons.
An independent Trellis check corrected the inner-module negative fixture and
added missing/ambiguous/empty APP, relocated output and tampered payload cases.
The application CI specification records the packer contract and release manifest.
At that review, exact-candidate hosted execution was pending. The subsequent
PR and main acceptance below supersede that pending state.

## Final implementation acceptance

The final PR candidate includes fixture canonicalization in
`648bdc8f4c4fa22256ce65ff9cdf2773822db7fd` and isolated MSYS2 Git in
`e986c1f50e8475a72f82dd4c785d794986135248`. The candidate passed Source
quality `46810976347`, Native libraries `46810976237`, and Full applications
`46810976313` attempt 2. The application retry retained seven successful
producer results and rebuilt Intel macOS after its GitCode DNS failure.

After merge, commit `091c6b4a9ce99352af2bdeff86f96d406cc9adaf` added only
the requested exact `CLAUDE.md`. All three workflows passed at that main SHA:

| Workflow | Run | Final successful job |
| --- | --- | --- |
| Source quality | 46820153381 | 143264287107 |
| Full applications | 46820936202 | 143322061555 |
| Native libraries | 46820947272 | 143318085767 |

The [main evidence](main-evidence.md), [application receipt](main-apps-receipt.md)
and [native receipt](main-native-receipt.md) retain all producer conclusions,
actual downstream byte checks, individual OHOS package hashes and report
artifact identities. Application verification accepted 23 producer roots;
native verification accepted 20. OHOS remains unsigned, Android uses debug
signing, and target-device installation remains not run.

The README and Claude-rules worktrees were detached and moved with
`git worktree move` into `E:/MyNewProjects/Temp/ARecyclerBin/`. Their files
remain preserved. Local and GitHub branch inventories contain only `main`;
PR #1 is merged and no open PR remains. The primary checkout retains the
user's untracked `icon/QFLIScript.png`; it is not an entirely clean checkout.

The coordinator archives only this completed rollout task by moving its
tracked directory. Original journals and runtime/session pointers remain
untouched. The built-in finish/archive commands remove runtime pointers, so
they are not used for this preservation scope. Other unfinished tasks remain
unfinished. Final evidence/spec/archive commits change documentation only;
each new final main SHA still requires its own three successful workflows.
The exact final bookkeeping run receipts are reported externally after that
last push, without treating the runs above as acceptance of a later SHA.

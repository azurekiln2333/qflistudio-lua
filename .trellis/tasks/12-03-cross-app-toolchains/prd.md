# Lua cross-app toolchains

## Objective and authority

Deliver the Lua-owned boundary of the frozen Next contract at
`9e74ae678acf87573700161c38bc83e4aa09334f` (amendment 2), under
`.trellis/tasks/12-02-cross-app-toolchains/`. The December 3 user instruction
authorizes continuing unfinished implementation with parallel Pi assignments.
The product rollout at `b708c83949ab552039a06a1335d512c4b2249162` is complete.

## User outcomes

- Next can discover a separately installed Lua Android toolchain extension.
- Next can execute Lua source and compatible Lua 5.4 bytecode through a real
  native executable under Next's UID. Compile emits reusable Lua bytecode
  without executing the source.
- OHOS uses the authenticated shared Core receiver and truthful Lua actions.
- Explicit empty input differs from absent input. Absent Lua input reads only
  the session project's regular `input.txt`; missing input means EOF.
- Output, timeout, cancellation and cleanup follow the frozen contract.
- Existing Script app behavior, offline permissions and embedded FFI remain.

## Acceptance

- One universal ARM64 and x86_64 extension APK has application ID
  `com.azurekiln.qfli.script.toolchain` and the exact section 13 producer names.
- Executable packaging, both required Next-UID emulator profiles, actual
  advertised actions, input/output and failure boundaries pass hosted gates.
- Core receiver and Next harness use reviewed green immutable implementation
  pins. Their contract documents alone establish no runtime acceptance.
- Candidate, gate and promotion evidence bind the same source, run and attempt.
- Android and OHOS use the same canonical capability document with truthful
  separate platform profiles. No JS, MJS, TS or Shell action is inferred.
- All exact PR-head workflows succeed before merge. All workflows on final main
  succeed, including application and native downloaded-payload verifiers.
- Preserve local user data. Finish with main-only refs, no open PR and approved
  temporary files retained in the recycler. Preserve `icon/` explicitly.

All execution, tests, analysis, dependencies and payload inspection run on
GitHub-hosted runners. Local work consists of source edits and text/Git review.

# Design

Keep the existing eight-platform application workflow and native/quality
workflows. Extend the existing OHOS package builder and byte-verification
contract to include an unsigned APP beside the HAP. Preserve Android release
APK behavior and centralize artifact discovery in the new release manifest.
Maintain fixed dependency identities and all existing package/intermediate gates.

The coordinator owns AGENTS, task records, serial commits and branch/PR state.
Pi p2 owns UI/localization findings, p3 package build/inspection changes,
p4 Trellis metadata provenance, and p5 independent review and cloud evidence.
Ownership transfers explicitly before overlapping edits.

Each coherent change is committed immediately. Documentation/Trellis-only
changes can publish on main; executable/config changes use one temporary
feature branch and PR. All PR workflows must pass before merge. Final main
workflows are dispatched when path filters do not trigger them automatically.

No temporary worktree is needed while owners edit disjoint files. If one is
required, create it only below the approved Temp root, detach it after merge,
and move it with git worktree move into ARecyclerBin. Preserve user icon data
and existing ignored/private/recovery material.

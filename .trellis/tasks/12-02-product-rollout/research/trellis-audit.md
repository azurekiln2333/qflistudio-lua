# Trellis metadata provenance audit

Scope: read-only provenance review for the authorized candidate metadata. This audit changed only this research file. No metadata, root ignore rules, tracked integrations, Git refs/worktrees, or `icon/` files were modified.

## Evidence

### `.trellis/.version`

- The candidate contains `0.6.17` and has SHA-256 `D8AF8F3B3CF781075792BF662BA3A2D6D81DEF4B88D9E3B5160D6C99675EBDB6`.
- The installed `@mindfoldhq/trellis/package.json` reports version `0.6.17`.
- The sibling `qflistudio-next/.trellis/.version` has identical bytes and the same SHA-256.
- The installed CLI's init/update code writes its package `VERSION` to `.trellis/.version` (`dist/commands/init.js:1485-1486`; `dist/commands/update.js:953-955`).
- The local creation/update time is 2026-12-01 03:19:56Z. The timestamp is corroborative only; it does not identify which CLI command ran.

### `.trellis/.template-hashes.json`

- The candidate is an ignored local schema-2 Trellis hash ledger, SHA-256 `F64F9C85055B4FC147BEA9CDD5FACFD80C057917F939A54692F0D13CA1FA147A`.
- Its 92 entries reference platform-template files under `.agents/`, `.claude/`, and `.pi/`. The tracked `.codex/` files are not entries in this ledger.
- The installed CLI's hash implementation defines schema 2, normalizes CRLF to LF before SHA-256 hashing, and excludes `.version` and `.template-hashes.json` from template hashing (`dist/utils/template-hash.js`). Its update implementation refreshes hashes for new, auto-updated, and overwritten files and saves the ledger (`dist/commands/update.js:1998-2020`). Init also writes template hashes.
- A read-only LF-normalized SHA-256 comparison matched all 92 recorded values to the corresponding current checkout files; there were zero mismatches and zero missing paths. This supports that the ledger corresponds to the present Trellis-managed files.
- The local creation/update times are 2026-12-01 03:21:39Z and 03:25:47Z. They do not identify whether `trellis init` or `trellis update` wrote the ledger. The sibling checkout has a different ledger hash, consistent with a per-checkout file-content inventory; its `.version` remains byte-identical.

### `.gitignore`

- Current uncommitted diff removes `/.trellis/.version`, allowing `.version` to be tracked. The base version also ignores `/.trellis/.template-hashes.json`; that exclusion remains in the current file.
- The installed package emits a `.trellis/.gitignore` template, not this repository-root `.gitignore`. Therefore the installed package version and generated metadata do not, by themselves, prove that the root `.gitignore` edit was emitted by `trellis update`.
- To track both authorized metadata candidates, the coordinator must remove the remaining root exclusion for `.trellis/.template-hashes.json` as well as keep the existing `.version` exclusion removal. This is documented evidence only; no ignore-file edits were made here.

## Disposition for coordinator

The `.version` content is directly corroborated by the installed 0.6.17 package and the sibling checkout. The 92-entry hash ledger conforms to the installed CLI's schema and hashing rules, and all recorded digests match this checkout. These findings support treating both candidates as Trellis-generated management metadata, while the available checkout evidence does not establish the exact command invocation that wrote them.

Authorized candidate paths for the coordinator's later staging/commit decision:

- `.trellis/.version`
- `.trellis/.template-hashes.json`
- `.gitignore` (retain the `.version` exclusion removal and remove the `.template-hashes.json` exclusion only after this provenance record is reviewed)
- `.trellis/tasks/12-02-product-rollout/research/trellis-audit.md`

Do not stage or commit from this audit. Preserve untracked `icon/` and all other work.

## Read-only inventory snapshot

At the time of inspection, the checkout was on `feat/product-rollout-20261202`; one worktree was listed at `E:/MyNewProjects/QFLIProjects/qflistudio-lua`. `main` pointed to `b98ff7043508776679c3773fd232f0dc21e09154`; the feature branch pointed to `9a92813e3b743f259d6e375061fd9aaaa8e2edd0`. Open PR #1 targeted `main`. Source quality run `46726753637` for head `9a92813e3b743f259d6e375061fd9aaaa8e2edd0` was queued when queried. An earlier GitHub GraphQL request failed with a socket/network error; a subsequent PR and run inventory query succeeded.

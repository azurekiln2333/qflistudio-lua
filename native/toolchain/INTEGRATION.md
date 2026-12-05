# Lua Android action driver

This directory is governed by the Lua-owned native boundary of Next amendment 5,
`67b384e0be946af43796852ceb920f15ee0b5c42`, design sections 2, 3, 6, 7 and the
package-name rule in section 6.3. Amendments 1–4 remain in force. Amendment 5
defines only the decoded request and echoed lease `packageName` grammar and its
validation stages. Its predecessor amendment 4,
`bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd`, updates token validation, not the
build interface. Amendment 3,
`2ceb001003b4185b01544242116bb7fb0d07e1e4`, retains the canonical capability
and sealed snapshot; amendment 2, `9e74ae678acf87573700161c38bc83e4aa09334f`,
is the parser/snapshot predecessor. The fixed Lua engine `lua-5.4.8` and emitted
artifact ID `lua-bytecode` already satisfy amendment 4's opaque visible-ASCII
token grammar.

Amendment 5 package rule: fullmatch
`[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+` over the complete decoded
value, 3..223 decoded UTF-8 bytes inclusive, after JSON unescaping and before
any comparison. At least two nonempty segments; each starts with an ASCII letter
and continues with ASCII letters, digits or underscore. No trimming, case
folding, normalization or truncation. The ASCII alphabet makes decoded character
and UTF-8 byte counts identical. No lowercase-only rule, keyword blacklist,
DNS-label limit or per-segment cap applies. The platform special case `android`
stays outside this grammar. Slash, backslash, colon, quote, hyphen, plus, dollar,
controls, spaces, DEL and non-ASCII fail. 223 is this protocol's ceiling, distinct
from the unchanged 200-character release `testApk.applicationId` record limit.

Before the amendment 5 correction, the request package validator admitted a
segment-leading underscore and up to 255 bytes. Amendment 5 makes `_a.b` and
224..255-byte names preaccept rejections. Hosted A46 evidence for the correction
remains pending.

Stages stay separate. Request package syntax runs before `accepted`, so a missing,
wrong-type, malformed or over-223-byte name yields no stdout or JSONL, one fixed
raw-stderr diagnostic at most 4096 bytes including LF and exit 2, with no action
side effect. A syntactically valid request name that differs from what Next
selected passes this stage, because the portable envelope carries no independent
expected installed identity; with other correlation fields valid the driver
echoes that exact request lease in `accepted`. Catalog allowlist and host-app
exclusion remain Next prelaunch rejections. Installed discovery, returned-package
and snapshot disagreement remain Next identity rejections before launch or
retarget. A first `accepted` lease differing from the host's registered expected
lease remains a host/Core correlation failure (`protocol_error`) with cleanup and
no success. Later action or owner semantic failures remain correlated structured
errors after `accepted`. No error code is added.

The December 3 component checkpoint below predates Lua's amendment 4 and 5
adoption. It is historical evidence for Lua source
`4bae0e427d3748bc4b6b3b3413d94f4b24bc09ab`, run `47133439307` attempt 1:
Linux product-runtime protocol checks passed, and Android universal extension
build, package and static inspection passed. These do not establish Next-UID
execution or runtime action acceptance. OHOS receiver integration and release
signing/promotion also remain unverified.

## Build and package interface

Configure **this directory**, not `native/`, for the extension driver. The only
executable target is `qfli_toolchain`, output basename `libqfli_toolchain.so`.
It is an `add_executable` PIE, not a renamed shared bridge. There are no ordinary
CLI wrappers in this change: capabilities must retain `commands={}` and
`nestedPath=false`.

`QFLI_LUA_RUNTIME` is a required absolute path to the final `libqfli_lua.so`
extracted from the same-ABI product APK in the **same producer run/attempt**.
The runtime is an imported dynamic dependency. No Lua/vendor/FFI source is
compiled, changed, copied, installed or stripped by this CMake project.
`IMPORTED_NO_SONAME` requests basename lookup instead of embedding a build-host
absolute path. Hosted inspection must require `DT_NEEDED=libqfli_lua.so` and
reject absolute dependencies, RPATH/RUNPATH, text relocations and substitution.

The agreed packaging stage is:

```text
build/toolchain-inputs/jniLibs/arm64-v8a/libqfli_toolchain.so
build/toolchain-inputs/jniLibs/arm64-v8a/libqfli_lua.so
build/toolchain-inputs/jniLibs/x86_64/libqfli_toolchain.so
build/toolchain-inputs/jniLibs/x86_64/libqfli_lua.so
```

Root/CI owns extraction, building the driver and staging. Preserve runtime
bytes after product stripping: **do not restrip the imported runtime**. p3's
isolated extension module consumes this stage. p5's package verifier compares
the final runtime APK members against both same-attempt product APK inputs.
The only permitted external dependencies are Android system `libc.so`,
`libm.so` and `libdl.so`; the only packaged shared dependency is
`libqfli_lua.so`. No C++ runtime, Script engine, JNI or Flutter is used here.

`required-lua-symbols.txt` freezes the 24 Lua API exports referenced by this
driver, including macro expansions. There are no required cancellation hook
exports or new FFI contracts. Linking uses `--no-undefined`. Actions must verify
these exports on each **final extracted runtime**, not just on an unstripped
intermediate. An absent export blocks the build; do not rebuild unrelated Lua
or modify the FFI/vendor/runtime to repair it silently.

CMake selects `-fPIE`, `-pie`, 16 KiB maximum/common page sizes and full RELRO.
Source flags are not ELF evidence. Hosted inspection must prove nonzero
file-backed executable entry, interpreter `/system/bin/linker64`, `DF_1_PIE`,
correct ABI, all `PT_LOAD` alignments >=16384, declared dependency closure,
actual file modes and final APK ZIP alignment. The imported runtime must pass
its own alignment checks unchanged.

## Admission and action semantics

The sole launch grammar is:

```text
<installed native directory>/libqfli_toolchain.so --qfli-request <request.json>
```

The driver opens the request once using no-follow traversal of **every** path
component. It requires a regular, single-linked, caller-UID-owned mode-0600 file
in a caller-UID-owned mode-0700 directory, at most 64 KiB. JSON parsing rejects
malformed UTF-8/Unicode, duplicate keys at any depth, unknown envelope/lease
keys, trailing tokens and noncanonical correlation fields. Parsing is iterative;
node storage and nesting frames are derived from the <=65536 request bytes,
with no lower arbitrary node/depth ceiling. Decoded duplicates include escaped
spellings and NUL-containing keys at every object depth. Valid number tokens,
including fractions, exponents and oversized integers, remain exact tokens.
Integer-only semantic validation rejects noninteger lexical forms after accepted.
Valid escaped NUL survives parsing and is rejected semantically in entry/argv.
Protocol/session/lease NUL remains an uncorrelatable preaccept failure. This
request parser is separate from capability canonicalization and its NUL ban.
The closed lease validates package syntax under the amendment 5 rule above,
canonical positive decimal string version 1..9223372036854775807, an ABI equal
to the compiled driver ABI and lowercase SHA-256. Even the other supported ABI
rejects preaccept. It is echoed in `accepted` without inventing another lease
source or embedded manifest hash.
Next still compares that lease with the installed snapshot before launch.

An untrusted envelope/protocol/session/lease emits **zero stdout**, exactly
`qfli-toolchain: invalid request\n` on raw stderr and exit 2. There are no action
effects. Once correlation is established, `accepted` precedes semantic checks.
Missing or mistyped semantic fields, including missing/nonboolean
`stdinPresent`, return a correlated error. Unsupported actions/languages use
`unsupported_action`/`unsupported_language`. A syntactically valid lease for a
different package uses `manifest_invalid`; compiled-ABI mismatch is preaccept.

Only Lua `run` and `compile` are implemented. `options` is absent or `{}`.
Unknown option keys reject. Compile accepts `.lua`, no argv and no request
stdin (`stdinPresent=false`). Run accepts `.lua` and `.luac`, up to 64 argv
strings, each <=4096 bytes, aggregate <=16384, no NUL. Entry is at most
240 UTF-8 bytes and 64 relative components, with no controls, DEL, colon,
backslash, absolute paths or empty/dot/dot-dot segments. Absolute traversal
has its independent 4096-byte syntax budget: system/session ancestors do not
consume the relative 64-component budget. Intermediates use search-only
`O_PATH|O_DIRECTORY|O_NOFOLLOW`; final file/directory checks remain in force.
Project/assets/output paths are canonical no-follow directories. Output is
caller-owned mode 0700 and outside the input tree.

Next supplies a complete sealed project snapshot, not an original workspace.
The driver inventories <=4096 single-linked owned regular files and <=32 MiB
aggregate bytes, enforcing the same relative path budgets on every member.
Only directories needed for regular files are admitted. Symlinks, special files,
unowned inputs, incomplete reads and detected changes reject. SDK/assets are
separately inventoried by Next and do not consume these project limits. Baseline,
prelaunch and post-worker scans compare paths, file identity/stat and SHA-256.
The actual entry descriptor and consumed bytes must match their recorded path's
identity and digest. This catches an entry replaced before baseline even when
both tree scans observe a stable replacement. Fallback input uses the same
binding, including detecting disappearance after baseline. No schema key or
external manifest source is added. This is observable cooperating-component
integrity checking, not a hostile same-UID sandbox or kernel seal.

The request input pipe is read to EOF before execution, at most 1 MiB. False
requires exactly zero request bytes. Run false snapshots only project-root
regular no-follow `input.txt`, also <=1 MiB and bound to the full snapshot
inventory. Only an input absent from both baseline and actual open means EOF. True uses
request bytes exactly, including explicit empty input, embedded NUL and CR/LF.
Neither mode gives Lua the inherited control/request stdin. There is no TTY.

The parent forks a worker in the **inherited supervisor process group**. It
never calls `setsid` or `setpgid`. Only the worker loads a Lua state. The worker
gets a separate finite-input pipe, stdout/stderr pipes and a close-on-exec
fixed-size result pipe. The parent alone serializes JSONL. Regular Lua files,
`arg[0]`, argv and chunk varargs use the canonical project cwd. Project Lua
module paths are prepended explicitly and inherited Lua environment overrides
are disabled. `os.tmpname` reserves a file exclusively in the lazily created
mode-0700 `outputDir/.qfli-tmp`; `io.tmpfile` closes/removes its own file there.
No project-root, system-temp or inherited TMPDIR fallback exists. Next retains
separate writable HOME/TMPDIR/session storage. This executable exception leaves
the embedded product bridge's project-local temporary policy unchanged.

Run loads text with `luaL_loadbufferx(...,"t")` or actual Lua-signature binary
with `"b"`. The **same imported runtime** validates bytecode version, format,
endianness and numeric/instruction sizes. A `.luac` without a signature rejects.
Source `BOM`/shebang handling does not reopen the path. Lua output and errors
are captured from real OS pipes, not fabricated from a return buffer.

Compile opens no standard libraries and never calls the loaded chunk. It uses
`luaL_loadbufferx` then `lua_dump`, exclusive mode-0600 `program.luac` under
outputDir, at most 32 MiB. Success emits one typed `lua-bytecode` descriptor
with actual byte size, SHA-256, selected ABI and `runMode=vm`. A compile error,
existing output, cancellation or hash/delivery failure never emits a runnable
artifact. Failed partial output stays session-owned for host cleanup; a retry
cannot overwrite or claim it. The host still reopens/verifies before import.

## Output and stopping

Both streams have independent incremental UTF-8 replacement decoders. Chunks
retain split scalars, preserve NUL/CR/LF/final newlines and are <=4096 decoded
UTF-8 bytes before JSON escaping. JSONL has one writer, contiguous sequence
numbers, a matching first lease and one final event. Output retention is a
Unicode-boundary prefix across both streams plus diagnostics, at most 128 KiB;
subsequent text is drained/dropped and `outputTruncated=true`. Frames are
<=64 KiB including LF, transport <=1 MiB, events <=8192. Space is reserved for
artifact/final frames. A broken/partially written transport is not repaired by
appending another purported valid frame. Next must treat it as failure.

The parent counts time from driver ingress, including input preparation,
loading, execution, draining and artifact delivery. Next's earlier preparation
deadline remains authoritative. A latched local deadline returns error
`timeout`/124. SIGTERM/SIGINT returns `cancelled`/130 after bounded worker
cleanup, without asserting stop confirmation.
Ordinary program `os.exit(1)`, `os.exit(124)` or `os.exit(130)` remains a `done`
with that exact code; it is not reclassified from its number. A Lua language
error is `run_failed`/1, a compile error `compile_failed`/1. No error-text
substring is used to guess a timeout. Blocking Lua/native calls are stopped by
terminating the worker, with a short SIGTERM then SIGKILL escalation.

This driver does **not** assert confirmed process-tree cleanup. After stop it
escalates the direct worker at 200 ms and ends drain/reap work at 2000 ms.
Every worker wait is WNOHANG, including the final best-effort reap. If exit
cannot be observed within that budget, the supervisor retains ownership of the
worker as well as descendants; no unbounded wait or confirmedStop is emitted.
A live worker remains in the loop even when both streams close. Before forced
pipe closure both incremental decoders finalize any already-read incomplete
scalar with U+FFFD subject to the existing quotas. Forced closure sets truncation
because unread stream completeness cannot be certified. Only Next's real
supervisor can acknowledge tree exit, descendant reaping and lease release,
including when streams close early or the driver is killed. Driver terminal is
provisional. No token/hook acknowledgement is presented as confirmed stop.

## Hosted validation handoff

All commands below are **GitHub Actions-only**; no local validation is allowed.
Root owns workflows, Git and immutable run/attempt evidence.

1. On a hosted Linux runner, build the existing product native runtime using
   its unmodified native graph. Configure this directory with
   `QFLI_TOOLCHAIN_HOST_TEST=ON` and `QFLI_LUA_RUNTIME=<that exact runtime>`.
   Build and run `qfli_toolchain_protocol` CTest for parser/SHA-256 vectors,
   deterministic retained-entry/fallback descriptor/digest races and syscall
   shims that close the worker's stdout, stderr and result writers, observe all
   three EOFs while its Lua loop is live before the deadline, and require a typed
   timeout. A separate case withholds worker reap confirmation and rejects any
   blocking wait. Both fixtures retain their direct child and perform bounded
   kill/reap cleanup before checking results, including an early-return failure.
   These hosted-only unit fixtures compile the production source with renamed
   main/syscall binding; production has no test hook, flag or extra wire key.
2. Set the hosted process's `LD_LIBRARY_PATH` to only that runtime directory.
   Run `python native/toolchain/test_driver.py --driver <host-built PIE>`.
   The runner guard refuses non-Actions/non-Linux execution. These tests cover
   full pre-accept rejection tuples, accepted semantic errors, finite input,
   argv/raw streams, Unicode/truncation, nonexecuting compile, source-free
   bytecode rerun/version mismatch, no stale artifacts, output-only temp files,
   exact ordinary-exit/timeout/cancel reasons, byte-derived deep/large JSON,
   positive lease bounds/compiled ABI, semantic NUL, UTF-8 entry byte and
   64-component limits, full snapshot byte/file ceilings, separate SDK budget,
   post-run mutation, and non-root search-only ancestors. Lifecycle fixtures
   cover Lua standard-stream close refusals followed by a live-loop timeout,
   descendant-held streams, forced-close UTF-8/quota handling and exited leaders
   with surviving descendants. Actual all-pipe EOF coverage is in the C fixture
   above. Each Python fixture owns a fresh session/PGID and always cleans that
   group independently of leader liveness, with bounded reap; this is test
   isolation, not proof of Next supervision. Compile side effects and readiness
   markers use writable output storage, never the sealed snapshot. Tests do not
   prove Android behavior.
3. Build same-attempt ARM64/x64 product APKs. Extract each final runtime and
   verify all 24 exports before linking this directory with NDK 27 for that
   ABI/API24. Do not substitute a standalone/runtime rebuild. Stage the exact
   final runtime plus the driver for each ABI at the paths above. Run p5
   package checks.
4. Run the **real pinned Next** reusable harness after its green implementation
   pin arrives: both Next-UID installed-native-directory execution profiles,
   API29+ and actual x86_64 16 KiB page device, all advertised actions and tree
   stop/lease gates. Host tests, ELF reports or this document cannot replace it.

The standalone Linux configuration and regression sources are for hosted
protocol coverage only. They are never runtime inputs for the Android package.
Core/Next green pins, all builds/tests and both Android profile receipts remain
pending. Amendment 5 A46 driver coverage is pending. No local tools/helpers were
executed to validate this change.

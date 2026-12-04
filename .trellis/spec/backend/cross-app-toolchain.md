# Lua cross-app toolchain contract

## Scope / Trigger

Read before changing `native/toolchain/`, `android/toolchain/`, `toolchain/`,
or `tools/ci_toolchain_*.py`. The normative Next input is amendment 5 at
`67b384e0be946af43796852ceb920f15ee0b5c42`, under
`.trellis/tasks/12-02-cross-app-toolchains/`. It specifies the decoded Android
lease package grammar and A46 stages. Amendment 4 at
`bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd` retains opaque decoded ASCII
engine/archive/artifact IDs. Amendment 3 at
`2ceb001003b4185b01544242116bb7fb0d07e1e4` retains canonical capability
strings/queryModes and compiled-ABI/semantic-NUL admission. Amendment 2's Android
parser/snapshot rules and amendment 1's OHOS/release rules remain. Read exact Git
objects; a contract commit is not an implementation or acceptance receipt.

## Signatures

- `libqfli_toolchain.so` is a genuine executable PIE, despite its packaging
  suffix. It imports the product's `libqfli_lua.so` and uses the Lua C API.
- `QFLI_LUA_RUNTIME` is the explicit absolute input to `native/toolchain` CMake.
  `QFLI_TOOLCHAIN_HOST_TEST=ON` selects hosted Linux protocol coverage only.
- `gradle --project-dir android/toolchain --no-daemon exportToolchainRelease`
  builds the isolated Android project after both ABI inputs are staged.
- Staging contains `build/toolchain-inputs/jniLibs/<abi>/` with exactly
  `libqfli_toolchain.so` and `libqfli_lua.so`, for ARM64 and x86_64.
- `python -B tools/ci_toolchain_build.py host|android` runs after the current
  app producer succeeds. It binds checkout, run and attempt before importing
  that producer's final runtime bytes.
- `verifyCapabilityCanonicalVectors` checks the shared normative fixture in
  the isolated Gradle project; `exportToolchainRelease` depends on it.
- Pure record checks in `ci_toolchain_records` take explicit trusted context:
  `validate_provenance(wire, *, expected_producer, expected_pins)` and
  `validate_candidate_reference(value, *, provenance, expected_job_id,
  output_run_attempt)`. Both record inputs are canonical immutable bytes.
- `verify_candidate_members(members, *, provenance)` returns validated immutable
  member snapshots. `require_identical_original_members(candidate, final)`
  consumes that validated result and duplicate-preserving final member pairs.

## Contracts

Use the existing unmodified Lua 5.4.8 headers and exact final same-run/attempt
product runtime bytes. Do not rebuild or strip the runtime for the extension.
Check its required strong, defined, default-visible dynamic function exports.
Keep the existing app shared-library inspector unchanged; executable inspection
requires its own entry-point, interpreter, PIE, dependency and alignment gates.
Check the complete `PT_DYNAMIC` memory range within one `PT_LOAD`, its file
extent mapping and `p_filesz <= p_memsz`. Reject every RPATH/RUNPATH. The actual
APK `lib/` inventory must equal the four declared driver/runtime members.

Host validation compares the Linux archive member with the current bundle
runtime before linking. Android validation extracts the two current product
split APK runtimes without stripping. Reports use
`qfli-toolchain-script-validation-<platform>-<run>-<attempt>` outside `app-*`,
with `release_eligible=false` and `next_uid_execution=not_run`. These reports
are not candidate, gate or promotion evidence. Preserve the 23 app roots.

The native-only Android release enables R8 with `isMinifyEnabled=true` to remove
unused AGP-generated classes. `compileReleaseJavaWithJavac NO-SOURCE` alone does
not prove an APK contains no DEX: generated R classes bypass that compilation.
Keep `buildConfig=false`, resource shrinking disabled, `keepDebugSymbols` and
both strict no-DEX inspectors. Require normal R8/package/export success and final
native/data/runtime byte equality. Never remove DEX by rewriting an exported ZIP
or relaxing its inventory checks.

The selected Android actions are Lua run and nonexecuting compile. Commands are
empty and `nestedPath=false`. OHOS actions remain empty until the accepted Core
receiver implementation is integrated. A real implementation and hosted evidence
must precede advertising an additional action, command or platform.

Parse at most 64 KiB of request bytes without imposing smaller arbitrary node
or nesting ceilings. Preserve valid JSON numeric tokens until semantic checks.
Duplicate decoded keys at any depth, unknown envelope/lease keys and invalid
correlation/lease reject before `accepted`. A trusted envelope with invalid
semantic fields receives `accepted` followed by its correlated error.
Valid escaped NUL in entry/argv is semantic invalidity after acceptance; it must
not be rejected by the syntax parser. The lease ABI must equal the compiled
driver ABI before acceptance.

Android request/accepted lease `packageName` uses decoded fullmatch
`[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+`, with 3..223 UTF-8
bytes. Each segment starts with an ASCII letter; digits and underscore are
continuations only. Require at least two segments. Apply no trimming, case
folding, locale classes, keyword blacklist, percent decoding or truncation.
Decode JSON escapes before matching and counting. Invalid syntax uses the
complete preaccept rejection tuple. Valid names are echoed exactly, including
valid different identities: the driver cannot infer installed identity from
its request. Next owns prelaunch catalog/host/installed/snapshot checks, and
host/Core own accepted-event correlation. Keep later semantic errors correlated.
OHOS Want fields and the release test-APK 200-character limit remain separate.

Canonical capability strings use recursive scalar-value key ordering, exact
frozen escaping and literal valid Unicode without normalization. Reject NUL,
unpaired surrogates, duplicate decoded keys and noninteger numbers. Keep array
order, omit BOM and final LF, and use the shared normative vectors in
`toolchain/capability-canonical-vectors.json`. queryModes is required only for
query actions, with nonempty unique statement/script values; Lua run/compile
descriptors forbid it.

Engine, archive ID, artifact ID and exact archive references use decoded
fullmatch `[\x21-\x7e]{1,64}`. Do not trim, normalize, case-fold or require an
alphanumeric first character. IDs such as `../x`, `/`, `\\`, `:` and quotes
remain opaque dictionary keys; never derive filesystem/URI/shell syntax from
them. Keep canonical wire escaping, exact identity uniqueness and separately
validated paths. Fixed Lua engine membership remains `lua-5.4.8`. Other named
grammars, including release runtime-input IDs, are unchanged. Hosted A45 covers
all 94 permitted characters, decoded 64/65 boundaries, escapes, controls,
non-ASCII/type rejection and the independent path gates.

Lease `longVersionCode` is a positive canonical decimal string bounded by
9223372036854775807. Entry paths obey the frozen 240-UTF-8-byte and 64-component
limits and forbidden-character/segment rules. Traverse search-only ancestors
with no-follow semantics and retain the final ownership/type/mode checks.

Next owns the complete sealed input snapshot: at most 32 MiB and 4096 regular
files, with separate SDK/assets inventory. Never expose the original project as
a fallback. Outputs, HOME and TMPDIR use separate writable session storage.
The driver creates temporary Lua files only in its private output-owned
`.qfli-tmp` directory, never inside the sealed project root. These cooperating
component leases do not establish a hostile same-UID sandbox.

`stdinPresent` is a native boolean. True includes explicit empty input; false
supplies no request input and applies Lua's staged regular `input.txt` fallback.
Keep explicit deadline/cancel causes distinct from ordinary script exit codes.
Next owns process-tree supervision and stop confirmation. Worker exit alone is
not proof that every descendant or lease has retired.
Keep direct-worker reaping nonblocking through the drain deadline. On forced
stream closure, EOF-finalize both UTF-8 decoders under the existing output quota
and report truncation. Hosted fixtures own a process group and retire it even
after its leader exits; bound their leader reap as well.

Pure record validation is limited to same-producer runtime inputs: reject every
non-null `runtimeInputs[].producer`. Require explicit expected producer/pins,
closed nested records, canonical bytes and exact main/run/attempt identity.
Validate numeric types before equality, including caller expectations; booleans
are not IDs. Preserve original APK, canonical provenance and `SHA256SUMS` bytes.
Check duplicate member names before constructing maps; compare all three final
members byte-for-byte. Actions ZIP digests are a separate domain and may differ.
The helper establishes declared-context and byte consistency only. Actual
API/job/upload authentication, runtime recipe/source closure, APK contents and
OIDC identity remain external gates. A self-consistent synthetic APK is not a
real accepted candidate.

## Validation & Error Matrix

| Case | Required result |
| --- | --- |
| Malformed syntax, duplicate key or untrusted lease | No stdout; fixed bounded stderr including LF; exit 2 |
| Valid fractional/exponent token in integer-only semantic field | Accepted, then correlated rejection without coercion |
| Valid large/deep unknown semantic option | Accepted, then semantic rejection; no invented parser ceiling |
| Supported lease ABI differs from compiled driver ABI | Reject before accepted |
| Valid escaped NUL in entry/argv | Accepted, then bad_request |
| Absent input versus explicitly empty input | Apply staged fallback only when `stdinPresent=false` |
| Shared library substituted for driver | Executable inspection fails |
| Extension runtime differs from same-attempt product runtime | Package validation fails |
| Missing Core/Next implementation pins | Integration and promotion remain pending |
| Unknown nested record field or boolean ID | Reject before context equality |
| Same source but wrong run, attempt or build job | Reject declared-context binding |
| Duplicate member, stale embedded provenance or changed APK | Reject supplied-member integrity |
| Two identical raw malformed inventories | Reject unvalidated candidate input |
| Package segment starts with digit/underscore, or exceeds 223 decoded bytes | Preaccept rejection; no stdout or action effects |
| Valid package differs from the Lua catalog ID | Echo exact lease; leave independent identity checks to Next |

## Good / Base / Bad Cases

Base: run a Lua source file from the sealed project and preserve output bytes.
Good: compile without side effects, then run the typed bytecode without source.
Bad: rename an FFI library, report packaging as Next-UID execution, or promote
a PR validation artifact using fabricated main provenance.

## Tests Required

Run all tests and inspections on GitHub-hosted runners. Cover the full admission
tuple, decoded duplicate keys at every depth, numeric token semantics, snapshot
inventory/integrity, search-only ancestors, finite input/EOF, UTF-8 output,
typed compile artifacts, timeout/cancel, descendant cleanup and ordinary exits.

Check both Android ABIs, every ELF load alignment, dependency closure, final APK
inventory/metadata and exact product-runtime byte equality. Keep the existing
23 application roots and downloaded verifier intact. Real Next-UID execution on
both frozen emulator profiles remains a separate gate from host protocol tests.
Use equal-length differing runtime bytes to exercise the digest gate. Rebind
archive receipts when testing member rejection, so an earlier archive checksum
failure cannot mask the intended assertion. Preserve pre-export tool evidence
when an export fails, without changing failed/non-promotable report fields.
Malformed ZIP-name fixtures must retain the intended bytes in both local and
central headers. Assert `ZipInfo.orig_filename` before checking rejection;
Windows ZIP writers normalize backslashes before writing the archive.
When adding a tracked spec, update `.trellis/portable-files.json` in the same
change. The source gate requires the complete tracked spec inventory.

Lua 5.4's first `require` returns the module and loader data. Module-output
fixtures must consume the intended return value explicitly. Standard Lua
streams use `io_noclose`; `assert(io.stdout:close())` raises before a timeout
loop. Exercise a live worker with closed pipes through the hosted C syscall
fixture, without changing production Lua semantics or adding wire test keys.

Validate SDK executable aliases against their resolved in-SDK targets, but
invoke the alias path. LLVM selects readelf/readobj output by invocation name.
Keep strong defined/default-visible function checks and cover alias collapse
with a contained symlink fixture. Print complete failed command output in the
hosted job log, so an early Gradle cause survives a long trailing stack trace.
Successful commands may retain bounded console output; keep full saved logs.

Record fixtures must be visibly synthetic. Rebind surrounding hashes when a
negative targets a later member or context check. Cover immutable snapshots,
duplicate-safe inventory, wrong attempt/job, non-null runtime producers and
equal-size altered APK bytes. Keep archive versus member digest domains separate.
Run the discovered `test_ci_toolchain_records.py` suite in ordinary Python and
`-S` on hosted platforms. No pure consistency result authorizes promotion.

A46 driver tests exercise actual request parsing and accepted-event output.
Cover 3/222/223-byte positives and 224/256-byte rejection, escaped decoded
boundaries, letter-leading segments, wrong types and duplicate decoded keys.
Assert no stdout, exact bounded stderr, exit 2 and no action effects for syntax
failures. Valid different package names must echo exactly; later semantic
errors must follow `accepted`. Keep Next identity and host correlation tests
with those owners rather than inventing an expected identity in the driver.

Keep A46 fixtures separate by admission stage. Accepted success and later
semantic cases use `io.write('ran')` without writing the sealed project; a
project write would correctly trigger post-run snapshot-integrity rejection.
Preaccept rejection cases retain an entry that creates `side-effect` before
writing `ran`. Assert that the file remains absent, stdout remains empty and
the output directory stays empty. Reset the entry before later semantic cases.
Do not replace the rejection probe merely because the success fixture must
remain snapshot-stable.

## Wrong vs Correct

- Wrong: use the embedded FFI's project-root temporary files in a sealed input.
  Correct: use separate session-owned writable storage in the cross-app driver.
- Wrong: treat PR validation or source review as release eligibility.
  Correct: require reviewed immutable Core/Next implementation inputs and the
  frozen same-run/attempt candidate, authenticated gate and promotion evidence.

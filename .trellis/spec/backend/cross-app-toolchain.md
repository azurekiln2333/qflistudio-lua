# Lua cross-app toolchain contract

## Scope / Trigger

Read before changing `native/toolchain/`, `android/toolchain/`, `toolchain/`,
or `tools/ci_toolchain_*.py`. The normative Next input is amendment 2 at
`9e74ae678acf87573700161c38bc83e4aa09334f`, under
`.trellis/tasks/12-02-cross-app-toolchains/`. Its Android parser/snapshot rules
supersede amendment 1. OHOS, capabilities and release records retain amendment
1's rules. Read exact Git objects; a contract commit is not an implementation
or acceptance receipt.

## Signatures

- `libqfli_toolchain.so` is a genuine executable PIE, despite its packaging
  suffix. It imports the product's `libqfli_lua.so` and uses the Lua C API.
- `QFLI_LUA_RUNTIME` is the explicit absolute input to `native/toolchain` CMake.
  `QFLI_TOOLCHAIN_HOST_TEST=ON` selects hosted Linux protocol coverage only.
- `gradle --project-dir android/toolchain --no-daemon exportToolchainRelease`
  builds the isolated Android project after both ABI inputs are staged.
- Staging contains `build/toolchain-inputs/jniLibs/<abi>/` with exactly
  `libqfli_toolchain.so` and `libqfli_lua.so`, for ARM64 and x86_64.

## Contracts

Use the existing unmodified Lua 5.4.8 headers and exact final same-run/attempt
product runtime bytes. Do not rebuild or strip the runtime for the extension.
Check its required strong, defined, default-visible dynamic function exports.
Keep the existing app shared-library inspector unchanged; executable inspection
requires its own entry-point, interpreter, PIE, dependency and alignment gates.

The selected Android actions are Lua run and nonexecuting compile. Commands are
empty and `nestedPath=false`. OHOS actions remain empty until the accepted Core
receiver implementation is integrated. A real implementation and hosted evidence
must precede advertising an additional action, command or platform.

Parse at most 64 KiB of request bytes without imposing smaller arbitrary node
or nesting ceilings. Preserve valid JSON numeric tokens until semantic checks.
Duplicate decoded keys at any depth, unknown envelope/lease keys and invalid
correlation/lease reject before `accepted`. A trusted envelope with invalid
semantic fields receives `accepted` followed by its correlated error.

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

## Validation & Error Matrix

| Case | Required result |
| --- | --- |
| Malformed syntax, duplicate key or untrusted lease | No stdout; fixed bounded stderr including LF; exit 2 |
| Valid fractional/exponent token in integer-only semantic field | Accepted, then correlated rejection without coercion |
| Valid large/deep unknown semantic option | Accepted, then semantic rejection; no invented parser ceiling |
| Absent input versus explicitly empty input | Apply staged fallback only when `stdinPresent=false` |
| Shared library substituted for driver | Executable inspection fails |
| Extension runtime differs from same-attempt product runtime | Package validation fails |
| Missing Core/Next implementation pins | Integration and promotion remain pending |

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

## Wrong vs Correct

- Wrong: use the embedded FFI's project-root temporary files in a sealed input.
  Correct: use separate session-owned writable storage in the cross-app driver.
- Wrong: treat PR validation or source review as release eligibility.
  Correct: require reviewed immutable Core/Next implementation inputs and the
  frozen same-run/attempt candidate, authenticated gate and promotion evidence.

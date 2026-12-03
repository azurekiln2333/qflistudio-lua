# Isolated Lua Android toolchain package

This standalone Android Gradle project packages a candidate extension. It does
not evaluate `android/settings.gradle.kts`, apply Flutter, compile Lua, or change
the existing Script application and FFI. Source configuration is not runtime
acceptance. The candidate remains blocked on the hosted package checks and real
Next-UID execution gates.

## Hosted producer interface

Run only on a GitHub-hosted runner with reviewed Gradle 8.14 provisioning,
Android SDK 36, the app's pinned NDK 27.0.12077973 and JDK 17. The repository contains wrapper properties but no
wrapper launcher or wrapper JAR. This module does not install or download tools.
The coordinator must supply the immutable Gradle distribution checksum and
provisioning pin before wiring the producer. Dependency resolution also belongs
to the hosted producer.

From the repository root:

```text
gradle --project-dir android/toolchain --no-daemon exportToolchainRelease
```

The producer must start with a fresh output directory. Export refuses to replace
an existing nonempty export directory and never runs a clean/delete task.

Version comes only from the single top-level `pubspec.yaml` field
`version: <name>+<build-number>`. `<name>` must match the frozen producer version
syntax `[0-9][A-Za-z0-9._-]{0,63}`. The positive decimal build number is the exact
Android versionCode and must not exceed 2100000000. There is no Flutter property,
command-line version override or independently maintained version ledger.

## Native input handoff

The hosted producer stages exactly these regular, non-symlink files:

```text
build/toolchain-inputs/jniLibs/arm64-v8a/libqfli_lua.so
build/toolchain-inputs/jniLibs/arm64-v8a/libqfli_toolchain.so
build/toolchain-inputs/jniLibs/x86_64/libqfli_lua.so
build/toolchain-inputs/jniLibs/x86_64/libqfli_toolchain.so
```

For each ABI, `libqfli_lua.so` is the exact final post-strip member from the
corresponding product APK in the same workflow run and attempt. The native owner
builds the genuine PIE driver against that staged shared library using an
explicit `QFLI_LUA_RUNTIME` input. The module neither rebuilds Lua nor substitutes
an FFI library for the driver. The agreed non-system dependency is only
`libqfli_lua.so`; native verification must confirm the actual closure. No C++,
Script, crypto or ordinary-command payload is selected by this chunk.

AGP `keepDebugSymbols` covers every `.so`, and legacy JNI packaging requests
installer extraction. Export checks the final APK's exact two-ABI native member
set and compares each member's size and SHA-256 with staging. The independent
package verifier must additionally compare both final runtime members directly
with the same-run/attempt product APKs. Source or version labels do not establish
runtime byte equality. Filename, ZIP mode, and `ET_DYN` do not prove an installed
executable or real Android PIE.

## Capability, metadata and assets

`toolchain/capabilities.json` is the single capability input. Its selected
Android candidates are nonexecuting Lua source compile to `lua-bytecode` and
source/compatible-bytecode run. These candidates are not an availability receipt.
Commands remain empty and `nestedPath` remains false. OHOS has empty actions and
commands with `delivery=none` until the actual Core receiver is integrated.
There is no analyze, JS, MJS, TS, Shell, CLI alias or PATH claim.

`generateToolchainReleaseAssets` copies the canonical capability bytes and writes
an installed manifest under
`android/toolchain/build/generated/qfli-toolchain/assets/qfli-toolchain/`.
It inventories both ABIs, records staged native sizes/hashes, embeds the complete
capability document, and includes the GPL and Lua notices as inventoried common
data. No data archives or native layout links are selected.

The Gradle preflight deliberately accepts only this bounded ASCII Lua profile.
It checks canonical bytes and the assigned candidate subset; it is not a generic
Core codec or a substitute for the reviewed Core canonical generator and hosted
cross-platform equality gate. Core's actual green implementation and OHOS
resource destination remain an integration dependency. No OHOS resource is
created by this project.

The source manifest contains no components, permissions, label, icon or resource
references. Its application requests only `hasCode=false` and
`extractNativeLibs=true`, followed by the seven frozen string metadata entries.
Metadata action names derive from the capability input. AGP supplies package,
version and SDK fields. The exported merged manifest comes from
`SingleArtifact.MERGED_MANIFEST`, not a hardcoded AGP intermediates location.

## Stable exports and remaining gates

```text
android/toolchain/build/outputs/qfli-toolchain/qfli-toolchain-script-<name>-android-arm64-x64.apk
android/toolchain/build/outputs/qfli-toolchain/AndroidManifest.xml
```

Export reads the APK through `SingleArtifact.APK`, requires one universal APK,
checks no Dex and compares generated native/data members before copying it.
The candidate is unsigned. This task does not upload or promote it and does not
produce release provenance or fabricate gate receipts.

The CI owner verifies the compiled manifest and merged XML, exact metadata and
capability/installed-manifest agreement, native kinds/dependencies/alignment,
product runtime equality and final ZIP alignment. Next owns actual foreign-native
directory execution from Next's UID on API 29 and an actual 16 KiB x86_64 profile,
including the advertised compile/run cases, I/O, cancellation and cleanup.
Central signing and candidate/gate/promotion remain separately owned. Until those
checks pass on the exact candidate, package availability and official signing
are not established.

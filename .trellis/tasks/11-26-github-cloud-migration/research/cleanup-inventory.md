# Lua cleanup inventory, November 26, 2026

Historical source-only review by Herdr w5Y:p4. Paths below are relative to the source Lua repository; personal absolute roots are omitted. **November 27 directive: keep old ignored trees in place; no cleanup, deletion or further relocation is authorized.** Current authority/preservation attestation is `research/directive-20261127.md`. This inventory is reference-only. The 32 entries below total 2,877,288,080 bytes of logical file length (about 2.680 GiB). NTFS allocation and the drive's free-space change may differ. The earlier 4.1 GiB figure covered four mixed directories and included recovery data.

## Candidate paths

Use literal paths relative to the source root. No wildcard expansion. Candidate 32 is restricted to the six enumerated files. Recheck its children and retain anything new.

```text
.dart_tool/flutter_build/
native/build/
build/.cxx/
build/app/generated/
build/app/intermediates/
build/app/kotlin/
build/app/kotlinToolingMetadata/
build/app/tmp/
build/file_selector_android/.transforms/
build/file_selector_android/generated/
build/file_selector_android/intermediates/
build/file_selector_android/tmp/
build/path_provider_android/.transforms/
build/path_provider_android/generated/
build/path_provider_android/intermediates/
build/path_provider_android/tmp/
build/qfli_studio_core/generated/
build/qfli_studio_core/intermediates/
build/qfli_studio_core/tmp/
build/native_assets/
build/test_cache/
build/unit_test_assets/
ohos/entry/.cxx/
ohos/entry/build/default/cache/
ohos/entry/build/default/generated/
ohos/.hvigor/cache/
ohos/.hvigor/dependencyMap/
android/.gradle/8.14/
android/.gradle/buildOutputCleanup/
android/.gradle/noVersion/
android/.gradle/vcs-1/
tools/__pycache__/
```

Observed bytecode names are `ci_app_build.cpython-313.pyc`, `ci_app_installers.cpython-313.pyc`, `ci_native_build.cpython-313.pyc`, `inspect_lua_hap.cpython-313.pyc`, `test_ci_app_build.cpython-313.pyc` and `test_ci_app_installers.cpython-313.pyc`. The directory name itself is not ignored.

The review found zero tracked files, reparse points or nested Git boundaries in the candidates. See root `.gitignore` lines 4, 36–37 and 70, `android/.gitignore` line 2, `ohos/.gitignore` line 6, `ohos/entry/.gitignore` lines 4–5 and `native/README.md` line 105. Ignore status is one check. The review also found actual tool output such as CMake/Ninja files, native libraries and Python bytecode.

## Hold list

Preserve every unlisted path by default. In particular:

- Under `build/`, protect `content-import.patch`, `content-safety.patch`, `content-test-harness.patch`, `core_editor_tools.patch`, `core_editor_commit.txt`, `core_editor_head.dart`, `core_editor_head.txt`, `editor_page_before_lua_tools.txt` and `terminal-polish/` (source, scripts, notes and screenshots).
- Under `.dart_tool/`, protect `content-before/`, `content-fix-before/`, `content-fix-work/`, `content-registry-before/`, `content-registry-work/`, `content-test-before/`, `content-test-work/`, `content-work/`, `content-registry.patch`, `registry_lock_probe.dart`, `web-ui-zh.txt` and `ohpm-lock-repair-20261008/`. Snapshots contain source and tests.
- Preserve `build/app-ci/` with its nested checkout marker `sdk-audit/.git`. Do not enter that checkout. Hold `build/offline-ide-audit/`, `build/reports/`, `build/native-artifacts/`, `build/native-ci/`, `build/release/`, `build/app/outputs/`, `build/ohos/`, `build/content-screenshots/`, dated releases, signed/unsigned APP/HAP files and other historical evidence.
- Keep `ohos/build/`, `ohos/entry/build/default/outputs/` and `ohos/entry/build/default/intermediates/`. Output symbol junctions refer to the arm64-v8a and x86_64 libraries in intermediates. Its roughly 176.48 MiB is excluded from the candidate total.
- Skip external junctions and dependencies in `ohos/node_modules/`, `ohos/oh_modules/`, `ohos/entry/oh_modules/`, `linux/flutter/ephemeral/` and `windows/flutter/ephemeral/`. Known targets reach the Flutter SDK and global Pub cache. Preserve `ohos/entry/libs/` (two empty ABI directories).
- Keep Android/OHOS local properties, Gradle config.properties, IDE settings, OHOS .clangd and .clang-tidy, package and lock files, Gradle wrappers/JAR, signing files, tracked rawfile/buildinfo.json5 and its parent, native/third_party and native/script/quickjs. Review any essential ignored tool input for clone portability separately.
- Keep Git metadata, all pending edits/tasks, Trellis workspace/tooling/runtime and agent/editor state. The historical scratch/profile exceptions are superseded by p1's private preservation and unsigned public profile, not an instruction to restore them. Never clean ignored paths as a class.

## Current preservation boundary (supersedes the old cleanup sequence)

The user/p1 attests completed byte-for-byte preservation of private OHOS/scratch in separate user-only restricted storage, scratch relocation, and exact-copy verification for all 51 inventoried recovery-material/journal files. The public unsigned profile is committed as `516df06f3df04647bec934cf1ed1852bba60facf`. This worker did not read private bytes, inspect the vault or reproduce private digests. Independent copies exist per that attestation; Git/public equivalent coverage for every ignored patch/snapshot remains unproven.

Keep all old ignored trees and the hold list. Do not repeat preservation moves, restore the private profile/scratch, delete inventory entries from disk, stash originals, clean caches or start/unregister WSL. Do not follow external links or enter the nested checkout. The historical logical-byte total is not reclaimed space.

Both final Git statuses must be empty without private exceptions or status-hiding workarounds. This requirement does not authorize removing ignored trees. A future destructive operation would require a separate explicit scope decision and fresh path/link/ownership/producer review; none is granted here. Report current progress or preservation questions to w5Y:p1.

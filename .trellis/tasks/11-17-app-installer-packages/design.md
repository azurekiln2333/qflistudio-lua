# Design: installer packages for the application workflow

> November 26, 2026: `11-26-github-cloud-migration` supersedes this document's
> old unchanged-workflow boundary. It owns main-branch integration, cloud-only
> checks, native/Flutter intermediate uploads and downstream download verification.
> Package names, payload read-back and protected-file boundaries below remain in force.

## Boundaries

- New: `tools/ci_app_installers.py`, `tools/test_ci_app_installers.py`.
- Changed: `tools/ci_app_build.py` (`collect`, `initialize`, `invalidate_packages`),
  `tools/test_ci_app_build.py`, `.github/workflows/apps.yml`, `docs/APP_CI.zh-CN.md`,
  `.trellis/spec/backend/application-ci.md`.
- Unchanged: Android APK/AAB, OHOS HAP, Web, `native.yml`, runner labels, pinned
  inputs, every signing configuration, existing `tar.gz` packages and their names.
- Never touch `ohos/build-profile.json5` or `.tmp_bytecode_block.txt`.

## Outputs (added next to the existing archive in `packages/`)

| Platform | File | Tool |
| --- | --- | --- |
| windows | `qfliscript-windows-x86_64-setup.exe` | Inno Setup `ISCC` (preinstalled on windows-2025) |
| linux | `qfliscript-linux-x86_64.deb` | `dpkg-deb` |
| linux | `qfliscript-linux-x86_64.rpm` | `rpmbuild` |
| macos | `qfliscript-macos-<arch>.dmg` | `hdiutil` |
| ios | `qfliscript-ios-arm64-unsigned.ipa` | Python `zipfile` |

Identity: name `QFLIScript`, package name `qfliscript`, ID `com.azurekiln.qfli.script`,
publisher `AzureKiln`, URL `https://github.com/azurekiln2333/qflistudio-lua`,
license `GPL-3.0-only`. Version comes from `pubspec.yaml` (`1.0.0+1` -> name `1.0.0`, build `1`).
The constants `SUMMARY` and `DESCRIPTION` restate the Purpose section of `README.md`.
They add no claim that the README does not make.

## Module contract (`ci_app_installers.py`, stdlib only)

```python
INSTALLER_PLATFORMS = ("windows", "linux", "macos", "ios")
def app_version(pubspec) -> {"name": "1.0.0", "build": "1"}   # raise on missing/invalid
def create(*, platform, arch, bundle, staging, reports, work, version, run, root) -> list[dict]
```

- `bundle`: inspected bundle directory. Read only. Never modify it.
- `staging`: package staging directory. Write only finished installer files there.
- `work`: scratch directory outside `packages/`. The caller creates and removes it.
- `run`: `ci_app_build.run`, injected (no circular import; tests pass fakes).
- `root`: repository root (icons, `LICENSE`).
- Returns one dict per installer: `file`, `format`, `verification`, `signing`, tool and
  payload details. Any failure raises; `main()` then invalidates all packages.

Shared verification: `tree_inventory(root)` maps POSIX relative paths to
`{"type": "file", "sha256", "executable"}` or `{"type": "symlink", "target"}` without
following links (a linked directory is one symlink entry). `require_same_tree(expected,
actual, *, modes=True)` raises `RuntimeError` naming at most 20 differences. Every
installer payload is read back from the finished file and compared with the inspected bundle.

## Windows

- Program Files roots: `%ProgramFiles(x86)%`, `%ProgramFiles%`, then both directories
  below `%SystemDrive%`. A POSIX shell can drop the variable whose name holds parentheses.
- Find `ISCC.exe` in `<root>\Inno Setup 6` for each root, then `shutil.which("ISCC")`.
  Raise a clear error if absent.
- Find `msvcp140.dll`, `vcruntime140.dll`, `vcruntime140_1.dll` in the highest
  `<root>\Microsoft Visual Studio\*\*\VC\Redist\MSVC\<version>\x64\Microsoft.VC*.CRT`
  that holds all three files. Fall back to `%SystemRoot%\System32`. Raise if absent.
  The Flutter runner links the dynamic CRT. The installer adds to `{app}` only the files
  that the bundle lacks. Report the source directory and the SHA-256 of each added file.
- Generate the script (UTF-8 with BOM, absolute paths), keep a copy in `reports/`:
  fixed `AppId={{8C1D6B4E-2F7A-4E53-9B0C-5A6D3E9F7B21}`, `AppVersion`, `VersionInfoVersion`
  (`1.0.0.1`), `DefaultDirName={autopf}\QFLIScript`, `PrivilegesRequired=lowest`,
  `PrivilegesRequiredOverridesAllowed=dialog`, `ArchitecturesAllowed=x64compatible`,
  `ArchitecturesInstallIn64BitMode=x64compatible`, `LicenseFile`, `SetupIconFile`
  (`windows/runner/resources/app_icon.ico`), `UninstallDisplayIcon={app}\qfli_lua.exe`,
  `Compression=lzma2`, `SolidCompression=yes`, `WizardStyle=modern`. `[Files]` copies the
  bundle recursively with `ignoreversion recursesubdirs createallsubdirs`. `[Icons]` adds a
  Start menu entry and an optional desktop icon. `[Run]` uses `nowait postinstall skipifsilent`.
  Languages: `Default.isl`; add `Languages\ChineseSimplified.isl` only if that file exists.
- Verify on the runner: run the setup with `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP-
  /CURRENTUSER /DIR=<work>\installed /LOG=<reports file>` (timeout 900 s). `/CURRENTUSER`
  keeps the test installation out of the machine-wide registry. The installed tree must
  equal the bundle plus the added CRT files (`modes=False`, names compared without case).
  Allow only `unins<NNN>.exe|dat|msg` as extra. Then run `unins000.exe /VERYSILENT
  /SUPPRESSMSGBOXES /NORESTART`. The uninstaller returns before its second phase ends, so
  wait up to 120 s until no file remains. Verification:
  `silent_install_payload_matched_and_uninstalled`. Signing: `unsigned_installer`.
- The report field `compiler` holds the engine version line (for example
  `Inno Setup 6.7.1`). The banner line names only the major version.

## Linux

- Payload root in `work`: `opt/qfliscript/` (bundle copy, links and modes preserved),
  `usr/bin/qfliscript` (0755 `sh` wrapper: `exec /opt/qfliscript/qfli_lua "$@"`),
  `usr/share/applications/com.azurekiln.qfli.script.desktop` (`Exec=/usr/bin/qfliscript`,
  `Icon=com.azurekiln.qfli.script`, `StartupWMClass=com.azurekiln.qfli.script`,
  `Categories=Development;IDE;`), hicolor icons 16/32/64/128/256/512 from
  `macos/Runner/Assets.xcassets/AppIcon.appiconset/app_icon_<N>.png` (check the PNG size),
  `usr/share/doc/qfliscript/copyright` (short header + full `LICENSE`).
  Directories 0755; files 0755 if executable in the bundle, else 0644.
- glibc floor: scan every ELF file in the bundle for `GLIBC_<major>.<minor>` and take the
  maximum. Raise if none. Also record the maximum `GLIBCXX_` value in the report.
- RPM first (payload root has no `DEBIAN/`): spec with `AutoReqProv: no`,
  `%define __spec_install_post %{nil}`,
  `%define __os_install_post %{nil}`, `%define debug_package %{nil}`,
  `%define _build_id_links none`, `%define _binary_payload w6.xzdio`,
  `%define _binary_filedigest_algorithm 8`, `Requires: libgtk-3.so.0()(64bit)`,
  `Requires: libstdc++.so.6()(64bit)`, `Requires: libc.so.6(GLIBC_<floor>)(64bit)`,
  `%defattr(-,root,root,-)`. Build with `rpmbuild -bb --target x86_64` and private
  `_topdir`. Verify with `rpm -qp --queryformat` (name, version, arch; per-file
  SHA-256, mode and owner, tab separated) against the bundle. Extract the finished
  RPM with `rpm2cpio | cpio` under `bash -e -o pipefail`, then compare the extracted
  file hashes, modes and symlinks with the inspected bundle. Keep the spec in `reports/`.
- DEB: `DEBIAN/control` (`Package: qfliscript`, `Version: 1.0.0-1`, `Architecture: amd64`,
  `Maintainer: AzureKiln`, `Installed-Size`, `Section: devel`, `Priority: optional`,
  `Homepage`, `Depends: libgtk-3-0t64 | libgtk-3-0, libstdc++6, libc6 (>= <floor>)`).
  Build with `dpkg-deb --build --root-owner-group -Zxz`. Verify with `dpkg-deb --field`
  (package, version, architecture), `--contents` (all `root/root`) and `--extract` + tree
  comparison.
- Install test, only when `GITHUB_ACTIONS == "true"`: `sudo apt-get install -y
  --no-install-recommends <abs .deb>`, check `dpkg-query` status, compare the installed
  `/opt/qfliscript` tree with the bundle, check that `/usr/bin/qfliscript` is executable,
  then `sudo apt-get remove -y qfliscript` and require `/opt/qfliscript` to be gone.
  Otherwise record `not_run_outside_github_actions`.

## macOS

- `ditto` the bundle to `work/dmg-root/QFLIScript.app`; add link `Applications -> /Applications`.
- `hdiutil create -volname QFLIScript -srcfolder <root> -fs HFS+ -format UDZO -ov <dmg>`.
  Retry up to 4 attempts with a growing sleep (hosted runners report `Resource busy`).
  One log per attempt.
- Verify: `hdiutil verify`; attach read-only with `-nobrowse -noautoopen -mountpoint`;
  compare the mounted `.app` with the bundle; check the `Applications` link; run
  `codesign --verify --deep --strict --verbose=2`; always detach (retry with `-force`).
  Signing: `app_ad_hoc_dmg_unsigned_not_notarized`.

## iOS

- ZIP (deflate, `create_system = 3`) with `Payload/Runner.app/...`, sorted entries, Unix
  modes in `external_attr`, symlinks stored as links. Verify by reading it back:
  `testzip()`, entry set, SHA-256, executable bits, link targets. Report the bundle ID,
  version and minimum OS from `Info.plist`.
  Signing: `unsigned_requires_signing_before_device_installation`.

## Integration (`ci_app_build.py`)

- `collect()`: read the version once; set `manifest["application_version"]`.
  Inside the staging block, after the existing loop, call `ci_app_installers.create` for
  `INSTALLER_PLATFORMS` with a `TemporaryDirectory(prefix="app-installer-",
  dir=args.output.parent, ignore_cleanup_errors=True)` as `work`. Add receipts for the new
  files. Write `reports/installer-inspection.json`. Set `manifest["installers"]` to
  `[{"path", "format", "verification"}]`. Android lists its three APK files and OHOS lists
  its HAP with `package_inspected_installation_not_run`. The AAB stays in `packages` only:
  it is a store upload bundle, and a device cannot install it. Web has an empty list.
- `initialize` starts with `installers: []`. `invalidate_packages` resets it.
- Nothing reaches `packages/` unless every installer passed its verification.

## Workflow

- Add both new files to the two `paths:` lists.
- Unit tests: `-p 'test_ci_app_*.py'`.
- Linux tools step: add `rpm`.
- No new action, runner label, secret or permission.

## Tests

Stdlib `unittest`, no network, no real packaging tool, pass on Windows, Linux, macOS and
under `python -S`. A fake `run` stands in for each packaging toolchain, so the Linux,
macOS and Windows orchestration code executes in the unit-test step of every runner.
The flow tests call `create`, so they also cover the dispatcher.
Cover: version parsing; tree comparison (content, missing, extra,
link); IPA round trip and tamper rejection; glibc floor scan; generated control, spec,
desktop entry and Inno Setup script; DMG retry and final failure; missing ISCC and CRT
selection; `collect()` publishes installer receipts, and a failing installer publishes
nothing and resets `installers`.

## Rollback

Revert the commits. The existing archives and their verification are unchanged.

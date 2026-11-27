"""Regression tests for installer creation and payload verification."""

import hashlib
import os
from pathlib import Path
import plistlib
import re
import shutil
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

import ci_app_installers as installers


ROOT = Path(__file__).resolve().parents[1]
VERSION = {"name": "1.2.3", "build": "4"}


def write(path, data=b"fixture"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def forbidden(command, log, **options):
    raise AssertionError(f"Unexpected command: {command}")


def workspace(root):
    """Create the directories that the caller of create() owns."""
    paths = {name: root / name for name in ("staging", "reports", "work")}
    for path in paths.values():
        path.mkdir()
    return paths


def file_entry(value, executable=False):
    return {"type": "file", "sha256": value, "executable": executable}


def link_entry(target):
    return {"type": "symlink", "target": target}


class SharedHelperTests(unittest.TestCase):
    def test_version_comes_from_the_pubspec(self):
        with tempfile.TemporaryDirectory() as directory:
            pubspec = Path(directory) / "pubspec.yaml"
            for text, expected in (("name: app\nversion: 1.2.3+45\n", {"name": "1.2.3", "build": "45"}),
                                   ("version: 10.0.1\nname: app\n", {"name": "10.0.1", "build": "1"})):
                pubspec.write_text(text, encoding="utf-8")
                self.assertEqual(installers.app_version(pubspec), expected)
            for text in ("name: app\n", "version: 1.2\n", "  version: 1.2.3\n", "version: 1.2.3-beta\n"):
                pubspec.write_text(text, encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "pubspec.yaml does not declare"):
                    installers.app_version(pubspec)

    def test_tree_comparison_names_each_kind_of_difference(self):
        expected = {"same": file_entry("a"), "content": file_entry("a"), "mode": file_entry("a", True),
                    "missing": file_entry("a"), "link": link_entry("x"), "kind": link_entry("x")}
        actual = {"same": file_entry("a"), "content": file_entry("b"), "mode": file_entry("a"),
                  "extra": file_entry("a"), "link": link_entry("y"), "kind": file_entry("a")}
        installers.require_same_tree(expected, dict(expected))
        with self.assertRaises(RuntimeError) as caught:
            installers.require_same_tree(expected, actual, label="Fixture payload")
        message = str(caught.exception)
        self.assertTrue(message.startswith("Fixture payload differs from the inspected bundle (6): "))
        for text in ("content differs: content", "executable bit differs: mode", "missing missing",
                     "unexpected extra", "link target differs: link", "type differs: kind"):
            self.assertIn(text, message)
        # Windows does not record the executable bit, so its comparison ignores it.
        with self.assertRaisesRegex(RuntimeError, r"\(5\)") as caught:
            installers.require_same_tree(expected, actual, modes=False)
        self.assertNotIn("executable bit", str(caught.exception))

    def test_tree_comparison_bounds_its_report(self):
        many = {f"file-{index:02}": file_entry("a") for index in range(25)}
        with self.assertRaisesRegex(RuntimeError, r"\(25\)") as caught:
            installers.require_same_tree(many, {})
        self.assertEqual(str(caught.exception).count("missing file-"), 20)

    def test_tree_inventory_lists_files_by_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "app"
            write(root / "bin/tool", b"tool")
            write(root / "data.txt", b"data")
            (root / "empty").mkdir()
            inventory = installers.tree_inventory(root)
            self.assertEqual(sorted(inventory), ["bin/tool", "data.txt"])
            self.assertEqual(inventory["data.txt"]["sha256"], hashlib.sha256(b"data").hexdigest())
            self.assertEqual(installers.prefixed(inventory, "opt/")["opt/bin/tool"], inventory["bin/tool"])

    def test_tree_inventory_records_a_link_without_following_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "app"
            write(root / "bin/tool", b"tool")
            try:
                os.symlink("bin", root / "current")
            except (OSError, NotImplementedError) as error:
                self.skipTest(f"Symbolic links are unavailable: {error}")
            inventory = installers.tree_inventory(root)
            self.assertEqual(inventory["current"], link_entry("bin"))
            self.assertNotIn("current/tool", inventory)

    def test_unknown_platforms_have_no_installer_step(self):
        self.assertEqual(set(installers.INSTALLER_PLATFORMS), set(installers.BUILDERS))
        self.assertEqual(installers.create(platform="web", arch="browser", bundle="bundle", staging="staging",
                                           reports="reports", work="work", version=VERSION,
                                           run=forbidden, root="."), [])

    def test_a_builder_must_produce_the_file_that_it_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = workspace(root)
            with patch.dict(installers.BUILDERS, {"fixture": lambda job: [{"file": "missing.pkg"}]}):
                for content in (None, b""):
                    if content is not None:
                        (paths["staging"] / "missing.pkg").write_bytes(content)
                    with self.assertRaisesRegex(RuntimeError, "did not produce missing.pkg"):
                        installers.create(platform="fixture", arch="x86_64", bundle=root, version=VERSION,
                                          run=forbidden, root=root, **paths)


def ios_bundle(root):
    bundle = root / "build/Runner.app"
    write(bundle / "Info.plist", plistlib.dumps({
        "CFBundleIdentifier": installers.APPLICATION_ID, "CFBundleShortVersionString": "1.2.3",
        "MinimumOSVersion": "13.0"}))
    write(bundle / "Runner", b"\xcf\xfa\xed\xfe machine code").chmod(0o755)
    write(bundle / "Frameworks/App.framework/App", b"application")
    (bundle / "Empty").mkdir()
    return bundle


def stored_archive(path, entries, system=3):
    """Write an archive by hand, so that a test controls every attribute that the reader checks."""
    with zipfile.ZipFile(path, "w") as archive:
        for name, mode, data in entries:
            info = zipfile.ZipInfo(name)
            info.create_system = system
            info.external_attr = mode << 16
            archive.writestr(info, data)


class IosArchiveTests(unittest.TestCase):
    def test_archive_round_trip_keeps_the_bundle_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle = ios_bundle(root)
            destination = root / "app.ipa"
            installers.create_ipa(bundle, destination)
            with zipfile.ZipFile(destination) as archive:
                names = archive.namelist()
                runner = archive.getinfo("Payload/Runner.app/Runner")
                folder = archive.getinfo("Payload/Runner.app/Empty/")
            self.assertEqual(names[:2], ["Payload/", "Payload/Runner.app/"])
            self.assertIn("Payload/Runner.app/Frameworks/App.framework/", names)
            mode = 0o755 if (bundle / "Runner").stat().st_mode & 0o111 else 0o644
            self.assertEqual(runner.external_attr >> 16, stat.S_IFREG | mode)
            self.assertEqual(runner.compress_type, zipfile.ZIP_DEFLATED)
            self.assertEqual(folder.external_attr >> 16, stat.S_IFDIR | 0o755)
            self.assertEqual(installers.ipa_inventory(destination),
                             installers.prefixed(installers.tree_inventory(bundle), "Payload/Runner.app/"))

    def test_reader_reports_links_and_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "app.ipa"
            stored_archive(path, [("Payload/", stat.S_IFDIR | 0o755, b""),
                                  ("Payload/App.app/tool", stat.S_IFREG | 0o755, b"tool"),
                                  ("Payload/App.app/data", stat.S_IFREG | 0o644, b"data"),
                                  ("Payload/App.app/current", stat.S_IFLNK | 0o755, b"tool")])
            self.assertEqual(installers.ipa_inventory(path), {
                "Payload/App.app/tool": file_entry(hashlib.sha256(b"tool").hexdigest(), True),
                "Payload/App.app/data": file_entry(hashlib.sha256(b"data").hexdigest()),
                "Payload/App.app/current": link_entry("tool")})

    def test_reader_rejects_an_archive_that_it_cannot_trust(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "app.ipa"
            stored_archive(path, [("Payload/App.app/data", stat.S_IFREG | 0o644, b"original-payload")])
            path.write_bytes(path.read_bytes().replace(b"original-payload", b"tampered-payload"))
            with self.assertRaisesRegex(RuntimeError, "integrity check: Payload/App.app/data"):
                installers.ipa_inventory(path)
            stored_archive(path, [("Payload/App.app/data", 0, b"data")], system=0)
            with self.assertRaisesRegex(RuntimeError, "lacks Unix attributes: Payload/App.app/data"):
                installers.ipa_inventory(path)

    def test_report_describes_the_unsigned_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            job = SimpleNamespace(arch="arm64", bundle=ios_bundle(root), **workspace(root))
            report, = installers.build_ios(job)
            self.assertEqual(report, {
                "file": "qfliscript-ios-arm64-unsigned.ipa", "format": "ipa",
                "verification": "archive_read_back_and_payload_matched",
                "signing": "unsigned_requires_signing_before_device_installation",
                "installation": "not_run", "entries": 3,
                "bundle_identifier": "com.azurekiln.qfli.script", "bundle_version": "1.2.3",
                "minimum_os": "13.0"})
            self.assertTrue(zipfile.is_zipfile(job.staging / report["file"]))

    def test_archive_that_differs_from_the_bundle_is_rejected(self):
        real = installers.create_ipa

        def altered(bundle, destination):
            copy = bundle.parent / "altered" / bundle.name
            shutil.copytree(bundle, copy)
            write(copy / "Runner", b"different code")
            (copy / "Info.plist").unlink()
            real(copy, destination)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            job = SimpleNamespace(arch="arm64", bundle=ios_bundle(root), **workspace(root))
            with patch.object(installers, "create_ipa", altered):
                with self.assertRaises(RuntimeError) as caught:
                    installers.build_ios(job)
            message = str(caught.exception)
            self.assertTrue(message.startswith("IPA payload differs from the inspected bundle (2): "))
            self.assertIn("missing Payload/Runner.app/Info.plist", message)
            self.assertIn("content differs: Payload/Runner.app/Runner", message)


class Recorder:
    """Stand in for the command runner. Fail the calls whose position is listed."""

    def __init__(self, failures=()):
        self.failures = set(failures)
        self.commands = []
        self.logs = []

    def __call__(self, command, log, **options):
        self.commands.append([str(part) for part in command])
        self.logs.append(Path(log).name)
        if len(self.commands) in self.failures:
            raise RuntimeError(f"Command failed (1); see {Path(log).name}")
        return ""


class MacosTools(Recorder):
    """Stand in for ditto, hdiutil and codesign. Mount a copy of the folder that became the image."""

    def __init__(self, damage=None):
        super().__init__()
        self.damage = damage

    def __call__(self, command, log, **options):
        super().__call__(command, log, **options)
        command = self.commands[-1]
        if command[0] == "ditto":
            shutil.copytree(command[1], command[2], symlinks=True)
        elif command[:2] == ["hdiutil", "create"]:
            self.source = command[command.index("-srcfolder") + 1]
            write(Path(command[-1]), b"fixture image")
        elif command[:2] == ["hdiutil", "attach"]:
            shutil.copytree(self.source, command[-1], symlinks=True, dirs_exist_ok=True)
            if self.damage:
                self.damage(Path(command[-1]))
        return ""


def macos_bundle(root):
    bundle = root / "build/QFLIScript.app"
    write(bundle / "Contents/Info.plist", b"plist")
    write(bundle / "Contents/MacOS/QFLIScript", b"machine code").chmod(0o755)
    write(bundle / "Contents/Frameworks/App.framework/Versions/A/App", b"application")
    os.symlink("Versions/A/App", bundle / "Contents/Frameworks/App.framework/App")
    return bundle


class MacosImageTests(unittest.TestCase):
    def test_image_creation_retries_a_busy_resource(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run, pauses = Recorder(failures={1, 2}), []
            job = SimpleNamespace(run=run, reports=root / "reports")
            destination = write(root / "stale.dmg")
            attempt = installers.create_dmg(job, root / "dmg-root", destination, pause=pauses.append)
            self.assertEqual((attempt, pauses), (3, [5, 10]))
            self.assertEqual(run.logs, ["dmg-create-1.log", "dmg-create-2.log", "dmg-create-3.log"])
            self.assertEqual(run.commands[0], ["hdiutil", "create", "-volname", "QFLIScript", "-srcfolder",
                                               str(root / "dmg-root"), "-fs", "HFS+", "-format", "UDZO",
                                               "-ov", str(destination)])
            # A stale image must not survive into the attempt that replaces it.
            self.assertFalse(destination.exists())

    def test_image_creation_reports_the_last_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run, pauses = Recorder(failures={1, 2}), []
            job = SimpleNamespace(run=run, reports=root / "reports")
            with self.assertRaisesRegex(RuntimeError, "dmg-create-2.log"):
                installers.create_dmg(job, root / "dmg-root", root / "app.dmg", attempts=2,
                                      pause=pauses.append)
            self.assertEqual(pauses, [5])

    def test_detach_forces_only_the_last_attempt(self):
        for failures, count, pauses in ((set(), 1, []), ({1, 2}, 3, [3, 3])):
            run, paused = Recorder(failures), []
            installers.detach_dmg(SimpleNamespace(run=run, reports=Path("reports")), Path("mount"),
                                  pause=paused.append)
            self.assertEqual((len(run.commands), paused), (count, pauses))
            self.assertEqual(run.commands[0], ["hdiutil", "detach", "mount"])
            self.assertEqual(run.commands[-1][3:], ["-force"] if failures else [])
        run, paused = Recorder({1, 2, 3}), []
        with self.assertRaisesRegex(RuntimeError, "dmg-detach-3.log"):
            installers.detach_dmg(SimpleNamespace(run=run, reports=Path("reports")), Path("mount"),
                                  pause=paused.append)
        self.assertEqual(paused, [3, 3])


@unittest.skipIf(os.name == "nt", "The image layout needs POSIX links")
class MacosFlowTests(unittest.TestCase):
    def test_image_is_verified_mounted_compared_and_detached(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run = MacosTools()
            job = SimpleNamespace(arch="arm64", bundle=macos_bundle(root), run=run, **workspace(root))
            report, = installers.build_macos(job)
            self.assertEqual(report, {
                "file": "qfliscript-macos-arm64.dmg", "format": "dmg",
                "verification": "image_verified_mounted_payload_matched_and_signature_checked",
                "signing": "app_ad_hoc_dmg_unsigned_not_notarized", "installation": "not_run",
                "entries": 4, "create_attempts": 1})
            self.assertEqual([command[:2] for command in run.commands],
                             [["ditto", str(job.bundle)], ["hdiutil", "create"], ["hdiutil", "verify"],
                              ["hdiutil", "attach"], ["codesign", "--verify"], ["hdiutil", "detach"]])
            self.assertEqual(os.readlink(root / "work/dmg-root/Applications"), "/Applications")
            self.assertEqual(run.commands[4][-1], str(root / "work/dmg-mount/QFLIScript.app"))

    def test_mounted_payload_that_differs_is_rejected_after_detaching(self):
        def alter(mount):
            write(mount / "QFLIScript.app/Contents/MacOS/QFLIScript", b"different code")

        def unlink(mount):
            (mount / "Applications").unlink()

        for damage, message in ((alter, "DMG payload differs.*content differs: Contents/MacOS/QFLIScript"),
                                (unlink, "DMG lacks the Applications link")):
            with self.subTest(message=message), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                run = MacosTools(damage)
                job = SimpleNamespace(arch="arm64", bundle=macos_bundle(root), run=run, **workspace(root))
                with self.assertRaisesRegex(RuntimeError, message):
                    installers.build_macos(job)
                self.assertEqual([command[:2] for command in run.commands][-2:],
                                 [["hdiutil", "attach"], ["hdiutil", "detach"]])


def png(width, height):
    """Return the header that png_size reads. Packaging copies an icon without decoding it."""
    return (b"\x89PNG\r\n\x1a\n" + (13).to_bytes(4, "big") + b"IHDR"
            + width.to_bytes(4, "big") + height.to_bytes(4, "big") + b"\x08\x06\x00\x00\x00")


class LinuxMetadataTests(unittest.TestCase):
    def test_image_size_comes_from_the_png_header(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(installers.png_size(write(root / "icon.png", png(64, 32))), (64, 32))
            for name, data in (("icon.gif", b"GIF89a" + bytes(32)), ("short.png", png(64, 64)[:20])):
                with self.assertRaisesRegex(RuntimeError, f"{name} is not a PNG image"):
                    installers.png_size(write(root / name, data))

    def test_repository_supplies_every_packaging_input(self):
        for size in installers.ICON_SIZES:
            icon = ROOT / f"macos/Runner/Assets.xcassets/AppIcon.appiconset/app_icon_{size}.png"
            self.assertEqual(installers.png_size(icon), (size, size))
        for name in ("LICENSE", "windows/runner/resources/app_icon.ico"):
            self.assertTrue((ROOT / name).is_file(), name)
        self.assertRegex(installers.app_version(ROOT / "pubspec.yaml")["build"], r"^\d+$")

    def test_glibc_floor_is_the_highest_version_that_an_elf_file_references(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory)
            write(bundle / "qfli_lua",
                  b"\x7fELF\0GLIBC_2.17\0GLIBC_2.4\0GLIBC_2.34\0GLIBC_2.3.4\0GLIBC_PRIVATE\0")
            write(bundle / "lib/libapp.so",
                  b"\x7fELF\0GLIBCXX_3.4.30\0GLIBCXX_3.4.9\0MYGLIBC_2.99\0GLIBC_2.2.5\0")
            write(bundle / "data/notes.txt", b"GLIBC_9.99 GLIBCXX_9.9.9")
            # 2.34 is newer than 2.4. A text comparison would choose the wrong one.
            self.assertEqual(installers.symbol_floor(bundle, "GLIBC"), "2.34")
            self.assertEqual(installers.symbol_floor(bundle, "GLIBCXX"), "3.4.30")
            self.assertIsNone(installers.symbol_floor(bundle / "data", "GLIBC"))

    def test_desktop_entry_starts_the_installed_launcher(self):
        lines = installers.desktop_entry().split("\n")
        self.assertEqual((lines[0], lines[-1]), ("[Desktop Entry]", ""))
        for line in ("Type=Application", "Name=QFLIScript", "Exec=/usr/bin/qfliscript",
                     "Icon=com.azurekiln.qfli.script", "StartupWMClass=com.azurekiln.qfli.script"):
            self.assertIn(line, lines)

    def test_deb_control_declares_identity_and_runtime_packages(self):
        control = installers.deb_control(VERSION, "2.34", 1234)
        self.assertEqual(control.split("\n")[:3],
                         ["Package: qfliscript", "Version: 1.2.3-4", "Architecture: amd64"])
        self.assertIn("\nInstalled-Size: 1234\n", control)
        self.assertIn("\nDepends: libgtk-3-0t64 | libgtk-3-0, libstdc++6, libc6 (>= 2.34)\n", control)
        # A blank line would end the control stanza before the description.
        self.assertNotIn("\n\n", control)
        self.assertTrue(control.endswith(
            f"\nDescription: {installers.SUMMARY}\n {installers.DESCRIPTION}\n"))

    def test_rpm_spec_packages_the_payload_without_rewriting_it(self):
        lines = installers.rpm_spec(VERSION, "2.34", ["/opt/qfliscript", "/usr/bin/qfliscript"]).split("\n")
        for line in ("%define __os_install_post %{nil}", "%define debug_package %{nil}",
                     "Name: qfliscript", "Version: 1.2.3", "Release: 4", "AutoReqProv: no",
                     "Requires: libgtk-3.so.0()(64bit)", "Requires: libc.so.6(GLIBC_2.34)(64bit)",
                     'cp -a "%{qfli_payload}/." "%{buildroot}/"'):
            self.assertIn(line, lines)
        self.assertEqual(lines[lines.index("%files"):],
                         ["%files", "%defattr(-,root,root,-)", "/opt/qfliscript", "/usr/bin/qfliscript", ""])

    def test_rpm_listing_becomes_a_comparable_inventory(self):
        listing = "\n".join(["warning: fixture line",
                             "/opt/qfliscript\t\t\t40755\troot\troot",
                             "/opt/qfliscript/qfli_lua\taa\t\t100755\troot\troot",
                             "/opt/qfliscript/data.txt\tbb\t\t100644\troot\troot ",
                             "/opt/qfliscript/lib/current\t\tlibapp.so.1\t120777\tbuild\tusers", ""])
        entries, owners = installers.rpm_inventory(listing)
        self.assertEqual(entries, {"opt/qfliscript/qfli_lua": file_entry("aa", True),
                                   "opt/qfliscript/data.txt": file_entry("bb"),
                                   "opt/qfliscript/lib/current": link_entry("libapp.so.1")})
        self.assertEqual(owners, {"root/root", "build/users"})


ICON = "usr/share/icons/hicolor/{0}x{0}/apps/com.azurekiln.qfli.script.png"


def linux_job(root, run=forbidden, arch="x86_64"):
    """Build a job whose repository root holds the packaging inputs."""
    source = root / "repository"
    for size in installers.ICON_SIZES:
        write(source / f"macos/Runner/Assets.xcassets/AppIcon.appiconset/app_icon_{size}.png", png(size, size))
    write(source / "LICENSE", b"Fixture license\n")
    bundle = root / "build/bundle"
    write(bundle / "qfli_lua", b"\x7fELF\0GLIBC_2.34\0GLIBCXX_3.4.30\0").chmod(0o755)
    write(bundle / "lib/libapp.so", b"\x7fELF\0GLIBC_2.17\0")
    write(bundle / "data/flutter_assets/AssetManifest.json", b"{}")
    return SimpleNamespace(arch=arch, bundle=bundle, root=source, version=VERSION, run=run, **workspace(root))


class LinuxPayloadTests(unittest.TestCase):
    def test_payload_has_the_installed_layout(self):
        with tempfile.TemporaryDirectory() as directory:
            job = linux_job(Path(directory))
            payload = installers.linux_payload(job)
            expected = installers.linux_expected(job, payload)
            self.assertEqual(payload, job.work / "linux-root")
            self.assertEqual(set(expected), {
                "opt/qfliscript/qfli_lua", "opt/qfliscript/lib/libapp.so",
                "opt/qfliscript/data/flutter_assets/AssetManifest.json", "usr/bin/qfliscript",
                "usr/share/applications/com.azurekiln.qfli.script.desktop",
                "usr/share/doc/qfliscript/copyright",
                *(ICON.format(size) for size in installers.ICON_SIZES)})
            self.assertEqual((payload / "usr/bin/qfliscript").read_bytes(),
                             b'#!/bin/sh\nexec /opt/qfliscript/qfli_lua "$@"\n')
            self.assertEqual(
                (payload / "usr/share/applications/com.azurekiln.qfli.script.desktop").read_bytes(),
                installers.desktop_entry().encode("utf-8"))
            self.assertEqual((payload / ICON.format(64)).read_bytes(), png(64, 64))
            self.assertEqual((payload / "usr/share/doc/qfliscript/copyright").read_bytes(),
                             b"QFLIScript\nSource: https://github.com/azurekiln2333/qflistudio-lua\n"
                             b"License: GPL-3.0-only\n\nFixture license\n")
            if os.name == "posix":
                self.assertEqual([name for name, entry in expected.items() if entry["executable"]],
                                 ["opt/qfliscript/qfli_lua", "usr/bin/qfliscript"])
                # A package manager installs each directory with the mode that the payload records.
                self.assertEqual({stat.S_IMODE(path.stat().st_mode)
                                  for _, path, kind in installers.walk(payload) if kind == "directory"},
                                 {0o755})

    def test_icon_with_the_wrong_size_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            job = linux_job(Path(directory))
            write(job.root / "macos/Runner/Assets.xcassets/AppIcon.appiconset/app_icon_64.png", png(64, 48))
            with self.assertRaisesRegex(RuntimeError, "app_icon_64.png is not a 64x64 image"):
                installers.linux_payload(job)

    def test_payload_that_differs_from_the_bundle_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            job = linux_job(Path(directory))
            payload = installers.linux_payload(job)
            write(payload / "opt/qfliscript/lib/libapp.so", b"different library")
            write(payload / "opt/qfliscript/lib/extra.so", b"extra library")
            (payload / "opt/qfliscript/data/flutter_assets/AssetManifest.json").unlink()
            with self.assertRaises(RuntimeError) as caught:
                installers.linux_expected(job, payload)
            message = str(caught.exception)
            self.assertTrue(message.startswith("Linux package payload differs from the inspected bundle (3): "))
            for text in ("content differs: opt/qfliscript/lib/libapp.so",
                         "unexpected opt/qfliscript/lib/extra.so",
                         "missing opt/qfliscript/data/flutter_assets/AssetManifest.json"):
                self.assertIn(text, message)


class LinuxTools(Recorder):
    """Stand in for rpmbuild, rpm and dpkg-deb. Answer each query from the payload that was packaged."""

    def __init__(self, changes=None):
        super().__init__()
        self.changes = changes or {}

    def __call__(self, command, log, **options):
        super().__call__(command, log, **options)
        command, step = self.commands[-1], Path(log).stem
        self.command_options = options
        reply = getattr(self, step.replace("-", "_"))(command)
        return self.changes.get(step, lambda text, command: text)(reply, command)

    def rpm_build(self, command):
        defines = dict(command[index + 1].split(" ", 1)
                       for index, part in enumerate(command) if part == "--define")
        self.payload = Path(defines["qfli_payload"])
        self.control_in_rpm = (self.payload / "DEBIAN").exists()
        write(Path(defines["_rpmdir"]) / defines["_rpmfilename"], b"fixture rpm")
        return ""

    def rpm_header(self, command):
        return "qfliscript\t1.2.3\t4\tx86_64\n"

    def rpm_requires(self, command):
        return "\n".join([*installers.rpm_requires("2.34"), "rpmlib(PayloadIsXz) <= 5.2-1", ""])

    def rpm_files(self, command):
        lines = ["/opt/qfliscript\t\t\t40755\troot\troot"]
        for name, entry in installers.tree_inventory(self.payload).items():
            if entry["type"] == "symlink":
                fields = ["", entry["target"], "120777"]
            else:
                fields = [entry["sha256"], "", "100755" if entry["executable"] else "100644"]
            lines.append("\t".join([f"/{name}", *fields, "root", "root"]))
        return "\n".join([*lines, ""])

    def rpm_extract(self, command):
        shutil.copytree(self.payload, self.command_options["cwd"], symlinks=True, dirs_exist_ok=True)
        return ""

    def deb_build(self, command):
        write(Path(command[-1]), b"fixture deb")
        return ""

    def deb_fields(self, command):
        return "Package: qfliscript\nVersion: 1.2.3-4\nArchitecture: amd64\n"

    def deb_contents(self, command):
        return ("drwxr-xr-x root/root         0 2026-11-17 00:00 ./\n"
                "-rwxr-xr-x root/root        44 2026-11-17 00:00 ./usr/bin/qfliscript\n")

    def deb_extract(self, command):
        shutil.copytree(self.payload, command[-1], symlinks=True, ignore=shutil.ignore_patterns("DEBIAN"))
        return ""


class LinuxFlowTests(unittest.TestCase):
    def packages(self, job):
        # A hosted runner sets GITHUB_ACTIONS. The installation test would then need apt and root.
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
            return installers.create(platform="linux", **vars(job))

    def test_both_packages_are_built_queried_and_compared(self):
        with tempfile.TemporaryDirectory() as directory:
            run = LinuxTools()
            job = linux_job(Path(directory), run)
            rpm, deb = self.packages(job)
            self.assertEqual(run.logs, [name + ".log" for name in (
                "rpm-build", "rpm-header", "rpm-requires", "rpm-files", "rpm-extract",
                "deb-build", "deb-fields", "deb-contents", "deb-extract")])
            # The RPM payload root must not hold the DEB control directory.
            self.assertFalse(run.control_in_rpm)
            self.assertIn(f"qfli_payload {job.work / 'linux-root'}", run.commands[0])
            self.assertEqual(run.commands[4][:5], ["bash", "-e", "-o", "pipefail", "-c"])
            self.assertEqual(run.commands[5][:4], ["dpkg-deb", "--build", "--root-owner-group", "-Zxz"])
            shared = {"signing": "unsigned_package", "glibc_floor": "2.34", "glibcxx_floor": "3.4.30",
                      "entries": 12}
            self.assertEqual(rpm, {"file": "qfliscript-linux-x86_64.rpm", "format": "rpm",
                                   "verification": "package_queried_extracted_and_payload_matched",
                                   "installation": "not_run",
                                   "requires": installers.rpm_requires("2.34"), **shared})
            self.assertEqual(deb, {"file": "qfliscript-linux-x86_64.deb", "format": "deb",
                                   "verification": "package_extracted_and_payload_matched",
                                   "installation": "not_run_outside_github_actions",
                                   "depends": installers.deb_depends("2.34"), **shared})
            spec = (job.reports / "linux-installer.spec").read_text(encoding="utf-8").split("\n")
            self.assertEqual(spec[spec.index("%files") + 2:][:3],
                             ["/opt/qfliscript", "/usr/share/doc/qfliscript", "/usr/bin/qfliscript"])
            control = (job.reports / "linux-installer.control").read_text(encoding="utf-8")
            self.assertIn("\nVersion: 1.2.3-4\n", control)
            # A payload below one kibibyte still occupies one.
            self.assertIn("\nInstalled-Size: 1\n", control)

    def test_package_that_fails_a_check_is_rejected(self):
        manifest = hashlib.sha256(b"{}").hexdigest()

        def alter_extraction(text, command):
            write(Path(command[-1]) / "usr/bin/qfliscript", b"#!/bin/sh\nexit 1\n")
            return text

        def alter_rpm_extraction(text, command):
            # Header inventory remains correct; only finished-package extraction changes.
            # The shell argument is the staging RPM, not the extraction cwd.
            # LinuxTools records the cwd in command_options for the injected callback.
            write(current_run.command_options["cwd"] / "opt/qfliscript/lib/libapp.so", b"tampered ELF")
            return text

        cases = (
            ("rpm-header", lambda text, command: text.replace("1.2.3", "1.2.2"), "RPM header differs"),
            ("rpm-requires", lambda text, command: text.replace("libstdc++", "libother"),
             r"RPM lacks runtime requirements: libstdc\+\+\.so\.6"),
            ("rpm-files", lambda text, command: text.replace("\troot\troot", "\tbuild\tusers", 1),
             "RPM files are not owned by root"),
            ("rpm-files", lambda text, command: text.replace(manifest, "0" * 64),
             "RPM payload differs.*content differs: opt/qfliscript/data/flutter_assets/AssetManifest.json"),
            ("rpm-extract", alter_rpm_extraction, "RPM extracted payload differs.*content differs: opt/qfliscript/lib/libapp.so"),
            ("deb-fields", lambda text, command: text.replace("amd64", "arm64"),
             "DEB control data lacks 'Architecture: amd64'"),
            ("deb-contents", lambda text, command: text.replace("root/root", "build/users", 1),
             "DEB files are not owned by root"),
            ("deb-extract", alter_extraction, "DEB payload differs.*content differs: usr/bin/qfliscript"),
        )
        for step, change, message in cases:
            with self.subTest(message=message), tempfile.TemporaryDirectory() as directory:
                current_run = LinuxTools({step: change})
                job = linux_job(Path(directory), current_run)
                with self.assertRaisesRegex(RuntimeError, message):
                    self.packages(job)

    def test_unsupported_bundle_is_rejected_before_any_tool_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            job = linux_job(Path(directory), arch="arm64")
            with self.assertRaisesRegex(RuntimeError, "x86_64 only, not arm64"):
                self.packages(job)
            job.arch = "x86_64"
            for name in ("qfli_lua", "lib/libapp.so"):
                write(job.bundle / name, b"#!/bin/sh\n")
            with self.assertRaisesRegex(RuntimeError, "references no versioned glibc symbol"):
                self.packages(job)


def windows_job(root, run=forbidden, arch="x86_64"):
    bundle = root / "build/Release"
    write(bundle / "qfli_lua.exe", b"MZ application")
    write(bundle / "flutter_windows.dll", b"MZ engine")
    write(bundle / "data/app.so", b"snapshot")
    # A bundle can already carry a runtime file. The setup program must not add that file again.
    write(bundle / "msvcp140.dll", b"MZ bundled runtime")
    return SimpleNamespace(arch=arch, bundle=bundle, root=root / "repository", version=VERSION, run=run,
                           **workspace(root))


class WindowsLookupTests(unittest.TestCase):
    def test_program_files_lists_each_directory_once(self):
        both = {"ProgramFiles(x86)": "C:\\Program Files (x86)", "ProgramFiles": "C:\\Program Files",
                "SystemDrive": "C:"}
        self.assertEqual(installers.program_files(both),
                         [Path("C:\\Program Files (x86)"), Path("C:\\Program Files")])
        # A POSIX shell can drop the variable whose name holds parentheses.
        del both["ProgramFiles(x86)"]
        self.assertEqual(installers.program_files(both),
                         [Path("C:\\Program Files"), Path("C:\\Program Files (x86)")])
        self.assertEqual(installers.program_files({}), [])

    def test_compiler_comes_from_program_files_or_the_search_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            environ = {"ProgramFiles(x86)": str(root / "x86"), "ProgramFiles": str(root / "x64")}
            with self.assertRaisesRegex(RuntimeError, "ISCC.exe.* is unavailable"):
                installers.find_iscc(environ, which=lambda name: None)
            self.assertEqual(installers.find_iscc(environ, which=lambda name: "tools/ISCC.exe"),
                             Path("tools/ISCC.exe"))
            compiler = write(root / "x64/Inno Setup 6/ISCC.exe")
            # The search path is not consulted when the installation directory holds the compiler.
            self.assertEqual(installers.find_iscc(environ, which=None), compiler)

    def test_runtime_comes_from_the_newest_complete_redistributable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            environ = {"ProgramFiles": str(root / "pf"), "SystemRoot": str(root / "Windows")}
            with self.assertRaisesRegex(RuntimeError, "runtime redistributable is unavailable"):
                installers.find_vc_runtime(environ)
            for name in installers.VC_RUNTIME:
                write(root / "Windows/System32" / name)
            self.assertEqual(installers.find_vc_runtime(environ), root / "Windows/System32")
            redist = root / "pf/Microsoft Visual Studio/2022/Enterprise/VC/Redist/MSVC"
            for version, names in (("14.9.1", installers.VC_RUNTIME), ("14.44.35208", installers.VC_RUNTIME),
                                   ("14.50.0", installers.VC_RUNTIME[:2])):
                for name in names:
                    write(redist / version / "x64/Microsoft.VC143.CRT" / name)
            # 14.44 is newer than 14.9. The 14.50 directory lacks one file.
            self.assertEqual(installers.find_vc_runtime(environ),
                             redist / "14.44.35208/x64/Microsoft.VC143.CRT")

    def test_script_path_rejects_a_character_that_ends_its_value(self):
        self.assertEqual(installers.inno_path(Path("work") / "app"), str(Path("work") / "app"))
        for text in ("work/{app}", 'work/"app"', "work/app\nName"):
            with self.assertRaisesRegex(RuntimeError, "Unsupported character in an installer path"):
                installers.inno_path(text)


class WindowsScriptTests(unittest.TestCase):
    def test_script_installs_the_bundle_and_the_runtime_that_it_lacks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            job = windows_job(root)
            runtime = [root / "crt/vcruntime140.dll", root / "crt/vcruntime140_1.dll"]
            script = installers.inno_script(job, runtime, root / "compiler", "qfliscript-setup")
            # Inno Setup reads a Windows text file. Each line must end with a carriage return and a line feed.
            self.assertFalse(set(script.replace("\r\n", "")) & {"\r", "\n"})
            lines = script.split("\r\n")
            self.assertEqual([line for line in lines if line.startswith("[")],
                             ["[Setup]", "[Languages]", "[Tasks]", "[Files]", "[Icons]", "[Run]"])
            for line in ("AppId={{8C1D6B4E-2F7A-4E53-9B0C-5A6D3E9F7B21}", "AppVersion=1.2.3",
                         "VersionInfoVersion=1.2.3.4", "PrivilegesRequired=lowest",
                         "PrivilegesRequiredOverridesAllowed=dialog", "ArchitecturesAllowed=x64compatible",
                         "OutputBaseFilename=qfliscript-setup", f"OutputDir={job.staging}",
                         f"LicenseFile={job.root / 'LICENSE'}",
                         f'Source: "{job.bundle}\\*"; DestDir: "{{app}}"; '
                         "Flags: ignoreversion recursesubdirs createallsubdirs",
                         *(f'Source: "{path}"; DestDir: "{{app}}"; Flags: ignoreversion' for path in runtime)):
                self.assertIn(line, lines)
            self.assertEqual(len([line for line in lines if line.startswith("Source: ")]), 3)
            self.assertNotIn("chinesesimplified", script)
            write(root / "compiler/Languages/ChineseSimplified.isl")
            self.assertIn('Name: "chinesesimplified"; MessagesFile: "compiler:Languages\\ChineseSimplified.isl"',
                          installers.inno_script(job, [], root / "compiler", "setup").split("\r\n"))

    def test_version_resource_keeps_each_field_in_range(self):
        job = SimpleNamespace(version={"name": "1.2.3", "build": "70000"}, root=Path("repository"),
                              staging=Path("staging"), bundle=Path("bundle"))
        # A Windows version field holds 16 bits. It cannot record a larger build number.
        self.assertIn("VersionInfoVersion=1.2.3.0",
                      installers.inno_script(job, [], Path("compiler"), "setup").split("\r\n"))


class WindowsRemovalTests(unittest.TestCase):
    def test_installed_names_compare_without_case(self):
        self.assertEqual(installers.windows_names({"Data/App.SO": file_entry("a")}),
                         {"data/app.so": file_entry("a")})
        for name in ("unins000.exe", "unins001.dat", "unins000.msg"):
            self.assertTrue(installers.UNINSTALLER.fullmatch(name), name)
        # Only the files that the setup program adds beside the application are ignored.
        for name in ("unins000.exe.bak", "data/unins000.exe", "uninstall.exe"):
            self.assertFalse(installers.UNINSTALLER.fullmatch(name), name)

    def test_wait_ends_when_the_uninstaller_has_removed_every_file(self):
        with tempfile.TemporaryDirectory() as directory:
            installed = Path(directory) / "installed"
            # A directory that is already absent needs no pause.
            installers.wait_until_removed(installed, pause=None)
            write(installed / "unins000.exe")
            write(installed / "data/app.so")
            pauses = []

            def pause(seconds):
                pauses.append(seconds)
                if len(pauses) == 2:
                    shutil.rmtree(installed / "data")
                    (installed / "unins000.exe").unlink()

            installers.wait_until_removed(installed, pause=pause)
            self.assertEqual(pauses, [1, 1])

    def test_wait_reports_the_files_that_remain(self):
        with tempfile.TemporaryDirectory() as directory:
            installed = Path(directory) / "installed"
            write(installed / "data/app.so")
            pauses = []
            with self.assertRaisesRegex(RuntimeError, "left files behind: .*app.so"):
                installers.wait_until_removed(installed, seconds=2, pause=pauses.append)
            self.assertEqual(pauses, [1, 1])


class WindowsTools(Recorder):
    """Stand in for the compiler, the setup program and the uninstaller. Install what the script lists."""

    def __init__(self, produce=True, damage=None):
        super().__init__()
        self.produce, self.damage = produce, damage

    def __call__(self, command, log, **options):
        super().__call__(command, log, **options)
        return getattr(self, Path(log).stem.replace("-", "_"))(self.commands[-1])

    def windows_installer_compile(self, command):
        text = Path(command[1]).read_text(encoding="utf-8-sig")
        setup = dict(re.findall(r"(?m)^(Output\w+)=(.*)$", text))
        self.sources = re.findall(r'(?m)^Source: "([^"]+)"', text)
        if self.produce:
            write(Path(setup["OutputDir"]) / (setup["OutputBaseFilename"] + ".exe"), b"MZ setup")
        return "Inno Setup 6 Command-Line Compiler\n\nCompiler engine version: Inno Setup 6.7.1\n"

    def windows_installer_run(self, command):
        target = Path(next(part for part in command if part.startswith("/DIR="))[5:])
        for source in self.sources:
            if source.endswith("\\*"):
                # The setup program can change the case of a file name.
                for name, path, kind in installers.walk(source[:-2]):
                    if kind == "file":
                        shutil.copyfile(path, write(target / name.upper()))
            else:
                shutil.copyfile(source, write(target / Path(source).name))
        write(target / "unins000.exe", b"MZ uninstaller")
        write(target / "unins000.dat")
        if self.damage:
            self.damage(target)
        return ""

    def windows_uninstaller_run(self, command):
        shutil.rmtree(Path(command[0]).parent)
        return ""


class WindowsFlowTests(unittest.TestCase):
    def setup_program(self, root, run, **options):
        job = windows_job(root, run, **options)
        for name in installers.VC_RUNTIME:
            write(root / "crt" / name, b"MZ " + name.encode("ascii"))
        with patch.object(installers, "find_iscc", lambda: root / "Inno Setup 6/ISCC.exe"), \
                patch.object(installers, "find_vc_runtime", lambda: root / "crt"):
            return installers.create(platform="windows", **vars(job))

    def test_setup_is_compiled_installed_compared_and_uninstalled(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run = WindowsTools()
            report, = self.setup_program(root, run)
            self.assertEqual(report, {
                "file": "qfliscript-windows-x86_64-setup.exe", "format": "exe",
                "verification": "silent_install_payload_matched_and_uninstalled",
                "signing": "unsigned_installer",
                "installation": "installed_payload_matched_and_uninstalled",
                "entries": 6, "compiler": "Inno Setup 6.7.1", "runtime_source": str(root / "crt"),
                "bundled_runtime": [
                    {"file": name, "sha256": hashlib.sha256(b"MZ " + name.encode("ascii")).hexdigest()}
                    for name in ("vcruntime140.dll", "vcruntime140_1.dll")]})
            self.assertEqual(run.logs, ["windows-installer-compile.log", "windows-installer-run.log",
                                        "windows-uninstaller-run.log"])
            installed = root / "work/installed"
            self.assertEqual(run.commands[0], [str(root / "Inno Setup 6/ISCC.exe"),
                                               str(root / "reports/windows-installer.iss")])
            self.assertEqual(run.commands[1][:7], [
                str(root / "staging" / report["file"]), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                "/SP-", "/CURRENTUSER", f"/DIR={installed}"])
            self.assertEqual(run.commands[2][:4], [str(installed / "unins000.exe"), "/VERYSILENT",
                                                   "/SUPPRESSMSGBOXES", "/NORESTART"])
            self.assertFalse(installed.exists())
            # Inno Setup needs the byte order mark to read the script as UTF-8.
            self.assertTrue((root / "reports/windows-installer.iss").read_bytes()
                            .startswith(b"\xef\xbb\xbf[Setup]\r\n"))

    def test_installation_that_differs_from_the_bundle_is_rejected(self):
        cases = ((lambda target: (target / "DATA/APP.SO").unlink(),
                  "Installed Windows payload differs.*missing data/app.so"),
                 (lambda target: write(target / "FLUTTER_WINDOWS.DLL", b"MZ other engine"),
                  "Installed Windows payload differs.*content differs: flutter_windows.dll"),
                 (lambda target: write(target / "plugin.dll"), "unexpected plugin.dll"),
                 (lambda target: (target / "unins000.exe").unlink(), "installation lacks its uninstaller"))
        for damage, message in cases:
            with self.subTest(message=message), tempfile.TemporaryDirectory() as directory:
                with self.assertRaisesRegex(RuntimeError, message):
                    self.setup_program(Path(directory), WindowsTools(damage=damage))

    def test_setup_program_is_required_before_the_installation_test(self):
        with tempfile.TemporaryDirectory() as directory:
            run = WindowsTools(produce=False)
            with self.assertRaisesRegex(RuntimeError, "did not produce the setup program"):
                self.setup_program(Path(directory), run)
            self.assertEqual(run.logs, ["windows-installer-compile.log"])
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, "x86_64 only, not arm64"):
                self.setup_program(Path(directory), forbidden, arch="arm64")


if __name__ == "__main__":
    unittest.main()

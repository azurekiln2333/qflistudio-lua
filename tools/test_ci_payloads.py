"""Stdlib regression tests; execute normal and -S discovery only on Actions."""

import fnmatch
import hashlib
import io
import json
import plistlib
import re
import struct
from pathlib import Path
import tarfile
import tempfile
import unittest
import zipfile
from unittest.mock import patch

import ci_payloads as ci
from ci_toolchain_package import canonical_json, capability_document
from inspect_lua_hap import OHOS_CAPABILITIES_MEMBER


SOURCE = "a" * 40
RUN = "123"
_SOURCE_CAPABILITIES = object()


def ohos_capability_bytes():
    source = Path(__file__).resolve().parents[1] / "toolchain/capabilities.json"
    return canonical_json(capability_document(source.read_bytes()))


def elf(machine=62, kind=1):
    data = bytearray(64)
    data[:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<HH", data, 16, kind, machine)
    return bytes(data)


def put(root, name, data):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def ohos_hap_bytes(*, bundle_name=ci.OHOS_BUNDLE_NAME, module_name="entry",
                   pack_info_module="entry", payload=b"flutter payload",
                   capabilities=_SOURCE_CAPABILITIES):
    if capabilities is _SOURCE_CAPABILITIES:
        capabilities = ohos_capability_bytes()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("module.json", json.dumps({"app": {"bundleName": bundle_name}}))
        archive.writestr("pack.info", json.dumps({"summary": {"app": {
            "bundleName": bundle_name, "moduleName": pack_info_module}}}))
        archive.writestr("entry/resources/payload.bin", payload)
        if capabilities is not None:
            archive.writestr(OHOS_CAPABILITIES_MEMBER, capabilities)
    return buffer.getvalue()


def ohos_app_bytes(embedded_hap, *, bundle_name=ci.OHOS_BUNDLE_NAME):
    with zipfile.ZipFile(io.BytesIO(embedded_hap)) as embedded:
        metadata = json.loads(embedded.read("pack.info"))
    metadata["summary"]["app"]["bundleName"] = bundle_name
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("pack.info", json.dumps(metadata))
        archive.writestr("entry-default-unsigned.hap", embedded_hap)
    return buffer.getvalue()


class PayloadTests(unittest.TestCase):
    def capture(self, root, **overrides):
        root = root.resolve()
        files = [put(root, f"build/host/CMakeFiles/qfli_{runtime}_engine.dir/qfli_{runtime}.c.o", elf())
                 for runtime in ("lua", "script")]
        options = dict(kind="native", platform="linux", arch="x86_64", source=SOURCE,
                       run_id=RUN, toolchain={"compiler": "fixture"})
        options.update(overrides)
        output = root / "upload"
        ci.collect_payload(root, files, output, **options)
        return output

    def verify(self, output, **overrides):
        options = dict(kind="native", platform="linux", arch="x86_64", source=SOURCE, run_id=RUN)
        options.update(overrides)
        return ci.verify_payload(output, **options)

    def test_real_objects_round_trip_and_hash_receipts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = self.capture(root)
            report = self.verify(output)
            self.assertEqual(report["files"], 2)
            self.assertEqual(report["bytes"], 128)
            manifest = json.loads((output / "manifest.json").read_text())
            self.assertTrue(all(row["category"] == "native_object" for row in manifest["files"]))
            with tarfile.open(output / "payload.tar.gz") as archive:
                self.assertEqual(set(archive.getnames()), {row["path"] for row in manifest["files"]})
            self.assertEqual(report["archive_sha256"], ci.sha256(output / "payload.tar.gz"))

    def test_mutated_download_fails_before_receipts_can_be_trusted(self):
        with tempfile.TemporaryDirectory() as directory:
            output = self.capture(Path(directory))
            with (output / "payload.tar.gz").open("ab") as stream:
                stream.write(b"tampered")
            with self.assertRaisesRegex(RuntimeError, "checksum/file set mismatch"):
                self.verify(output)

    def test_rehashed_wrong_target_or_bytes_still_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = self.capture(root)
            manifest = json.loads((output / "manifest.json").read_text())
            # Replace the archive, update its hash, but keep original per-object receipts.
            source = root / manifest["files"][0]["path"]
            source.write_bytes(elf(machine=183))
            with tarfile.open(output / "payload.tar.gz", "w:gz") as archive:
                for row in manifest["files"]:
                    archive.add(root / row["path"], arcname=row["path"], recursive=False)
            manifest["archive"].update(bytes=(output / "payload.tar.gz").stat().st_size,
                                       sha256=ci.sha256(output / "payload.tar.gz"))
            ci.write_json(output / "manifest.json", manifest)
            (output / "SHA256SUMS").write_text(
                f"{ci.sha256(output / 'payload.tar.gz')}  payload.tar.gz\n"
                f"{ci.sha256(output / 'manifest.json')}  manifest.json\n")
            with self.assertRaisesRegex(RuntimeError, "Wrong target architecture"):
                self.verify(output)

    def test_source_run_and_target_identity_are_required(self):
        with tempfile.TemporaryDirectory() as directory:
            output = self.capture(Path(directory))
            for changed in ({"source": "b" * 40}, {"run_id": "124"}, {"arch": "arm64"},
                            {"kind": "flutter"}, {"platform": "android"}):
                with self.subTest(changed=changed), self.assertRaisesRegex(RuntimeError, "identity/schema"):
                    self.verify(output, **changed)

    def test_empty_payload_missing_bridge_and_wrong_headers_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            options = dict(kind="native", platform="linux", arch="x86_64", source=SOURCE,
                           run_id=RUN, toolchain={"compiler": "fixture"})
            with self.assertRaisesRegex(RuntimeError, "nonempty compiler outputs"):
                ci.collect_payload(root, [], root / "empty", **options)
            path = put(root, "qfli_lua.c.o", elf())
            with self.assertRaisesRegex(RuntimeError, "Missing Lua/Script"):
                ci.collect_payload(root, [path], root / "missing", **options)
            path.write_bytes(b"not an object")
            with self.assertRaisesRegex(RuntimeError, "supported target header"):
                ci.collect_payload(root, [path], root / "invalid", **options)

    def test_object_scanner_excludes_unrelated_sdk_and_plugin_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lua = put(root, "CMakeFiles/qfli_lua_engine.dir/src/qfli_lua.c.o", elf())
            script = put(root, "script/CMakeFiles/qfli_script_engine.dir/qfli_script.c.o", elf())
            put(root, "plugin/CMakeFiles/plugin.dir/plugin.c.o", elf())
            put(root, "sdk/tool.o", elf())
            self.assertEqual(set(ci.project_objects([root])), {lua, script})

    def test_flutter_kernel_web_and_aot_have_distinct_categories(self):
        self.assertEqual(ci.category("app.dill", b"\x90\xab\xcd\xefkernel"), ("dart_kernel", set()))
        self.assertEqual(ci.category("main.dart.js", b"// generated code\n"), ("web_javascript", set()))
        self.assertEqual(ci.category("app.so", elf(kind=3)), ("flutter_aot", {"x86_64"}))
        with self.assertRaisesRegex(RuntimeError, "Dart kernel"):
            ci.category("app.dill", b"invented")
        with self.assertRaisesRegex(RuntimeError, "JavaScript"):
            ci.category("main.dart.js", b"\x00binary")

    def test_desktop_and_web_capture_require_actual_flutter_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root = root.resolve()
            manifest = {"source_commit": SOURCE, "github_run_id": RUN, "flutter": {"commit": "fixture"}}
            with self.assertRaisesRegex(RuntimeError, "nonempty"):
                ci.capture_app(root, "web", "browser", manifest)
            source = put(root, ".dart_tool/flutter_build/hash/main.dart.js", b"// compiled JS\n")
            outputs = ci.capture_app(root, "web", "browser", manifest)
            self.assertEqual(set(outputs), {"flutter"})
            result = ci.verify_payload(root / outputs["flutter"], kind="flutter", platform="web",
                                       arch="browser", source=SOURCE, run_id=RUN)
            self.assertEqual(result["files"], 1)
            self.assertTrue(source.is_file())

    def test_ios_capture_uses_project_local_xcode_objects_and_keeps_bridge_checks(self):
        for condition in ("complete", "missing-script", "wrong-architecture"):
            with self.subTest(condition=condition), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                manifest = {"source_commit": SOURCE, "github_run_id": RUN,
                            "flutter": {"commit": "pinned fixture"}}
                for runtime in ("lua", "script"):
                    if condition == "missing-script" and runtime == "script":
                        continue
                    data = bytearray(64)
                    data[:4] = b"\xcf\xfa\xed\xfe"
                    cpu = 0x1000007 if condition == "wrong-architecture" else 0x100000C
                    struct.pack_into("<III", data, 4, cpu, 0, 1)
                    put(root, "build/ios/Intermediates.noindex/Runner.build/Release-iphoneos/"
                        f"Runner.build/Objects-normal/arm64/qfli_{runtime}.o", data)
                # Plugin objects and host DerivedData are not eligible replacements.
                put(root, "build/ios/Intermediates.noindex/Pods.build/plugin.o", elf())
                linked = bytearray(64)
                linked[:4] = b"\xcf\xfa\xed\xfe"
                struct.pack_into("<III", linked, 4, 0x100000C, 0, 6)
                put(root, "build/ios/iphoneos/Runner.app/Frameworks/App.framework/App", linked)
                if condition != "complete":
                    expected = "Missing Lua/Script" if condition == "missing-script" else "Wrong target architecture"
                    with self.assertRaisesRegex(RuntimeError, expected):
                        ci.capture_app(root, "ios", "arm64", manifest)
                    continue
                outputs = ci.capture_app(root, "ios", "arm64", manifest)
                self.assertEqual(set(outputs), {"native", "flutter"})
                for kind, count in (("native", 2), ("flutter", 1)):
                    report = ci.verify_payload(root / outputs[kind], kind=kind, platform="ios",
                                               arch="arm64", source=SOURCE, run_id=RUN)
                    self.assertEqual(report["files"], count)
                    self.assertEqual(report["architecture_coverage"], ["arm64"])

    def test_path_traversal_and_duplicate_receipts_are_rejected(self):
        for value in ("../private", "/etc/passwd", "C:/private", "a\\b", "a//b", ""):
            with self.subTest(value=value), self.assertRaisesRegex(RuntimeError, "Unsafe"):
                ci.safe_name(value)
        entry = {"path": "qfli_lua.c.o", "bytes": 64, "category": "native_object",
                 "architectures": ["x86_64"]}
        with self.assertRaisesRegex(RuntimeError, "Duplicate"):
            ci.validate_categories([entry, entry], "native", "linux", "x86_64")

    def test_matrix_keeps_existing_packages_and_adds_exact_installers(self):
        self.assertEqual(ci.expected_packages("linux", "x86_64"), {
            "qfliscript-linux-x86_64.tar.gz", "qfliscript-linux-x86_64.deb",
            "qfliscript-linux-x86_64.rpm"})
        self.assertEqual(ci.expected_packages("ios", "arm64"), {
            "qfliscript-ios-arm64.tar.gz", "qfliscript-ios-arm64-unsigned.ipa"})
        self.assertEqual(len(ci.expected_packages("android", "universal")), 4)
        self.assertEqual(ci.expected_packages("web", "browser"), {"qfliscript-web-browser.tar.gz"})

    def test_kernel_cannot_hide_missing_aot_architectures(self):
        kernel = {"path": "app.dill", "bytes": 100, "category": "dart_kernel", "architectures": []}
        aot = {"path": "arm64/app.so", "bytes": 100, "category": "flutter_aot",
               "architectures": ["arm64"]}
        with self.assertRaisesRegex(RuntimeError, "AOT coverage differs"):
            ci.validate_categories([kernel, aot], "flutter", "android", "universal")
        rows = [kernel] + [{**aot, "path": arch + "/app.so", "architectures": [arch]}
                           for arch in ("arm64", "arm", "x86_64")]
        ci.validate_categories(rows, "flutter", "android", "universal")

    def test_capture_refuses_a_symlink_ancestor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            real = put(root, "real/qfli_lua.c.o", elf())
            link = root / "alias"
            try:
                link.symlink_to(real.parent, target_is_directory=True)
            except (OSError, NotImplementedError) as error:
                self.skipTest(f"Directory symlinks unavailable: {error}")
            with self.assertRaisesRegex(RuntimeError, "link/reparse"):
                ci.regular_project_file(root, link / real.name)

    def test_capture_refuses_a_reparse_ancestor_without_a_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            path = put(root, "objects/qfli_lua.c.o", elf())
            original = Path.lstat

            def attributes(candidate, *args, **kwargs):
                result = original(candidate, *args, **kwargs)
                if candidate == path.parent:
                    from types import SimpleNamespace
                    return SimpleNamespace(st_mode=result.st_mode, st_file_attributes=0x400)
                return result

            with patch.object(Path, "lstat", attributes):
                with self.assertRaisesRegex(RuntimeError, "link/reparse"):
                    ci.regular_project_file(root, path)

    def test_download_rejects_duplicate_and_nonregular_tar_members(self):
        for duplicate in (True, False):
            with self.subTest(duplicate=duplicate), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                output = self.capture(root)
                manifest = json.loads((output / "manifest.json").read_text())
                archive = output / "payload.tar.gz"
                with tarfile.open(archive, "w:gz") as package:
                    for row in manifest["files"]:
                        package.add(root / row["path"], arcname=row["path"], recursive=False)
                    member = tarfile.TarInfo(manifest["files"][0]["path"])
                    if duplicate:
                        member.size = len(elf())
                        package.addfile(member, io.BytesIO(elf()))
                    else:
                        member.type = tarfile.SYMTYPE
                        member.linkname = "../../private"
                        package.addfile(member)
                manifest["archive"].update(bytes=archive.stat().st_size, sha256=ci.sha256(archive))
                ci.write_json(output / "manifest.json", manifest)
                (output / "SHA256SUMS").write_text(
                    f"{ci.sha256(archive)}  payload.tar.gz\n"
                    f"{ci.sha256(output / 'manifest.json')}  manifest.json\n")
                with self.assertRaisesRegex(RuntimeError, "Duplicate|nonregular"):
                    self.verify(output)

    def test_download_rejects_wrong_per_file_size_and_hash(self):
        for key, value in (("bytes", 1), ("sha256", "0" * 64)):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as directory:
                output = self.capture(Path(directory).resolve())
                manifest = json.loads((output / "manifest.json").read_text())
                manifest["files"][0][key] = value
                ci.write_json(output / "manifest.json", manifest)
                (output / "SHA256SUMS").write_text(
                    f"{ci.sha256(output / 'payload.tar.gz')}  payload.tar.gz\n"
                    f"{ci.sha256(output / 'manifest.json')}  manifest.json\n")
                with self.assertRaisesRegex(RuntimeError, "bytes/categories differ"):
                    self.verify(output)

    def combined_ohos(self, root):
        for abi in ("arm64-v8a", "x86_64"):
            directory = root / abi
            put(directory, "lib/libqfli_lua.so", b"fixture lua library")
            put(directory, "lib/libqfli_script.so", b"fixture script library")
            ci.write_json(directory / "manifest.json", {
                "status": "passed", "source_commit": SOURCE, "github_run_id": RUN,
                "platform": "ohos", "architecture": abi})
            (directory / "SHA256SUMS").write_text("".join(
                f"{ci.sha256(path)}  {path.relative_to(directory).as_posix()}\n"
                for path in sorted(directory.rglob("*")) if path.is_file()))
        put(root, "reports/setup.log", b"SDK checksum verified")
        return root

    def test_combined_ohos_verifies_each_abi_without_root_checksums(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.combined_ohos(Path(directory) / "native-ohos")
            self.assertFalse((root / "SHA256SUMS").exists())
            report = ci.verify_native_artifact(root, SOURCE, RUN)
            self.assertEqual(report["manifests"], 2)

    def test_combined_ohos_missing_abi_or_tampered_bytes_fail(self):
        for missing in (True, False):
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as directory:
                root = self.combined_ohos(Path(directory) / "native-ohos")
                if missing:
                    (root / "x86_64").rename(root / "wrong-abi")
                    expected = "exact two ABI"
                else:
                    (root / "x86_64/lib/libqfli_lua.so").write_bytes(b"changed library")
                    expected = "checksum/file set mismatch"
                with self.assertRaisesRegex(RuntimeError, expected):
                    ci.verify_native_artifact(root, SOURCE, RUN)

    def test_fat_macho_cannot_disguise_a_linked_binary_as_an_object(self):
        for filetype in (1, 6):
            header = bytearray(4096)
            header[:4] = b"\xca\xfe\xba\xbe"
            struct.pack_into(">I", header, 4, 2)
            for index, cpu in enumerate((0x1000007, 0x100000C)):
                offset = 1024 * (index + 1)
                struct.pack_into(">IIIII", header, 8 + index * 20, cpu, 0, offset, 16, 0)
                header[offset:offset + 4] = b"\xcf\xfa\xed\xfe"
                struct.pack_into("<III", header, offset + 4, cpu, 0, filetype)
            reader = lambda offset, size: bytes(header[offset:offset + size])
            if filetype == 1:
                self.assertEqual(ci.category("universal.o", header[:512], reader),
                                 ("native_object", {"arm64", "x86_64"}))
            else:
                with self.assertRaisesRegex(RuntimeError, "relocatable compiler object"):
                    ci.category("disguised.o", header[:512], reader)

    def test_windows_aot_can_be_a_linked_pe_image_but_not_a_native_object(self):
        image = bytearray(2048)
        image[:2] = b"MZ"
        struct.pack_into("<I", image, 60, 1024)
        image[1024:1028] = b"PE\0\0"
        struct.pack_into("<H", image, 1028, 0x8664)
        struct.pack_into("<HHH", image, 1044, 240, 0x0002, 0x20B)
        reader = lambda offset, size: bytes(image[offset:offset + size])
        self.assertEqual(ci.category("app.so", image[:512], reader), ("flutter_aot", {"x86_64"}))
        with self.assertRaisesRegex(RuntimeError, "relocatable compiler object"):
            ci.category("disguised.obj", image[:512], reader)
        image[1024:1028] = b"BAD!"
        with self.assertRaisesRegex(RuntimeError, "PE compiler output signature"):
            ci.category("app.so", image[:512], reader)

    def checksums(self, root):
        (root / "SHA256SUMS").write_text("".join(
            f"{ci.sha256(path)}  {path.relative_to(root).as_posix()}\n"
            for path in sorted(root.rglob("*")) if path.is_file() and path.name != "SHA256SUMS"))

    def app_fixture(self, parent, platform, arch):
        root = parent / f"app-{platform}-{arch}"
        receipts, reports = [], []
        for name in sorted(ci.expected_packages(platform, arch)):
            path = root / "packages" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if name.endswith(".tar.gz"):
                with tarfile.open(path, "w:gz") as archive:
                    member = tarfile.TarInfo("bundle/application")
                    member.size = 7
                    archive.addfile(member, io.BytesIO(b"payload"))
            elif path.suffix in (".apk", ".aab", ".hap", ".app", ".ipa"):
                with zipfile.ZipFile(path, "w") as archive:
                    if platform == "ohos":
                        if path.suffix == ".hap":
                            archive.writestr("module.json", json.dumps({"app": {
                                "bundleName": ci.OHOS_BUNDLE_NAME}}))
                            archive.writestr("pack.info", json.dumps({"summary": {"app": {
                                "bundleName": ci.OHOS_BUNDLE_NAME, "moduleName": "entry"}}}))
                            archive.writestr("entry/resources/payload.bin", b"fixture payload")
                            archive.writestr(OHOS_CAPABILITIES_MEMBER, ohos_capability_bytes())
                        else:
                            archive.writestr("pack.info", json.dumps({"summary": {"app": {
                                "bundleName": ci.OHOS_BUNDLE_NAME, "moduleName": "entry"}}}))
                            archive.writestr("entry-default-unsigned.hap",
                                             ohos_hap_bytes(payload=b"fixture payload"))
                    else:
                        entry = "Payload/Runner.app/Info.plist" if path.suffix == ".ipa" else "application"
                        archive.writestr(entry, plistlib.dumps({"CFBundleIdentifier": "fixture"}))
            elif path.suffix == ".dmg":
                path.write_bytes(b"image" + b"koly" + bytes(508))
            else:
                path.write_bytes({".exe": b"MZ", ".deb": b"!<arch>\n", ".rpm": b"\xed\xab\xee\xdb"}[path.suffix]
                                 + b"fixture package")
            receipts.append({"path": "packages/" + name, "bytes": path.stat().st_size,
                             "sha256": ci.sha256(path)})
            if path.suffix[1:] in ci.INSTALLER_EVIDENCE:
                verification, signing, installation = ci.INSTALLER_EVIDENCE[path.suffix[1:]]
                reports.append({"file": name, "format": path.suffix[1:], "verification": verification,
                                "signing": signing, "installation": installation})
        manifest = {"platform": platform, "architecture": arch, "source_commit": SOURCE,
                    "github_run_id": RUN, "status": "passed", "application_package": True,
                    "verification": "release_compiled_and_package_inspected", "signing": ci.SIGNING[platform],
                    "packages": receipts, "installers": [{"path": "packages/" + row["file"],
                        "format": row["format"], "verification": row["verification"]} for row in reports]}
        ci.write_json(root / "manifest.json", manifest)
        ci.write_json(root / "reports/installer-inspection.json", reports)
        self.checksums(root)
        return root

    def test_complete_app_artifact_set_round_trip_and_missing_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            # Keep fixture inputs outside the downloaded artifact directory.
            root = Path(directory).resolve()
            downloaded = root / "downloaded"
            for platform, arch in ci.APP_TARGETS:
                self.app_fixture(downloaded, platform, arch)
                for kind in (("flutter",) if platform == "web" else ("native", "flutter")):
                    inputs = root / "inputs" / f"{platform}-{arch}-{kind}"
                    files = []
                    for architecture in sorted(ci.target_arches(arch)):
                        if kind == "native":
                            for runtime in ("lua", "script"):
                                files.append(put(inputs, f"{architecture}/qfli_{runtime}.c.o",
                                    elf({"arm64": 183, "arm": 40, "x86_64": 62}[architecture])))
                        elif platform == "web":
                            files.append(put(inputs, "main.dart.js", b"// generated fixture JS"))
                        else:
                            files.append(put(inputs, f"{architecture}/app.so",
                                elf({"arm64": 183, "arm": 40, "x86_64": 62}[architecture], kind=3)))
                    ci.collect_payload(inputs, files, downloaded / f"app-{kind}-{platform}-{arch}",
                        kind=kind, platform=platform, arch=arch, source=SOURCE, run_id=RUN,
                        toolchain={"compiler": "fixture"})
            report = ci.verify_set(downloaded, "apps", SOURCE, RUN)
            ohos = next(row for row in report["artifacts"] if row["platform"] == "ohos")
            self.assertEqual(ohos["packages"], [
                "entry-default-unsigned.hap", "ohos-default-unsigned.app"])
            self.assertTrue(ohos["ohos_app"]["embedded_hap_payload_matches"])
            hap = downloaded / "app-ohos-arm64-v8a/packages/entry-default-unsigned.hap"
            with zipfile.ZipFile(hap) as archive:
                resource = archive.read(OHOS_CAPABILITIES_MEMBER)
            self.assertEqual(resource, ohos_capability_bytes())
            self.assertEqual(ohos["ohos_app"]["capabilities_sha256"], hashlib.sha256(resource).hexdigest())
            self.assertTrue(ohos["ohos_app"]["app_pack_info_matches_embedded_hap"])
            self.assertEqual(ohos["ohos_app"]["payload_comparison"],
                             "all_hap_member_sha256_except_root_pack.info")
            self.assertEqual(len(report["artifacts"]), 23)
            self.assertTrue(all(row.get("downstream_installation", "not_run") == "not_run"
                                for row in report["artifacts"]))
            (downloaded / "app-web-browser").rename(root / "missing-app")
            with self.assertRaises((RuntimeError, FileNotFoundError)):
                ci.verify_set(downloaded, "apps", SOURCE, RUN)

    def test_ohos_download_verifier_rejects_matching_invalid_capability_resources(self):
        canonical = ohos_capability_bytes()
        document = capability_document(canonical)
        wrong = canonical_json({**document, "revision": document["revision"] + 1})
        cases = (
            ("missing", None, "OHOS HAP is missing resources/rawfile/qfli-toolchain/capabilities.json"),
            ("trailing-lf", canonical + b"\n", "capability resource is not the canonical source document"),
            ("pretty", json.dumps(document, indent=2).encode("utf-8"),
             "capability resource is not the canonical source document"),
            ("wrong-revision", wrong, "capability resource is not the canonical source document"),
            ("invalid-json", b"{}", "capability resource is not the canonical source document"),
        )
        for label, capabilities, error in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = self.app_fixture(Path(directory), "ohos", "arm64-v8a")
                hap = ohos_hap_bytes(payload=b"fixture payload", capabilities=capabilities)
                put(root, "packages/entry-default-unsigned.hap", hap)
                put(root, "packages/ohos-default-unsigned.app", ohos_app_bytes(hap))
                # Rebind outer receipts so the resource check, not a stale hash, rejects.
                manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
                for receipt in manifest["packages"]:
                    path = root / receipt["path"]
                    receipt.update(bytes=path.stat().st_size, sha256=ci.sha256(path))
                ci.write_json(root / "manifest.json", manifest)
                self.checksums(root)
                with self.assertRaisesRegex(RuntimeError, error):
                    ci.verify_app(root, "ohos", "arm64-v8a", SOURCE, RUN)

    def test_complete_native_artifact_set_includes_combined_ohos_and_ios(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            downloaded = root / "downloaded"
            for platform, arch in ci.NATIVE_TARGETS:
                inputs = root / "inputs" / f"{platform}-{arch}"
                files = [put(inputs, f"{architecture}/qfli_{runtime}.c.o",
                             elf({"arm64": 183, "arm": 40, "x86_64": 62}[architecture]))
                         for architecture in sorted(ci.target_arches(arch)) for runtime in ("lua", "script")]
                ci.collect_payload(inputs, files, downloaded / f"native-intermediate-{platform}-{arch}",
                    kind="native", platform=platform, arch=arch, source=SOURCE, run_id=RUN,
                    toolchain={"compiler": "fixture"})
                artifact = downloaded / (f"native-{platform}" if platform in ("ohos", "ios")
                                         else f"native-{platform}-{arch}")
                output = artifact / arch if platform in ("ohos", "ios") else artifact
                for runtime in ("lua", "script"):
                    put(output, f"lib/libqfli_{runtime}.a" if platform == "ios"
                        else f"lib/libqfli_{runtime}.so", b"fixture library")
                ci.write_json(output / "manifest.json", {"status": "passed", "platform": platform,
                    "architecture": arch, "source_commit": SOURCE, "github_run_id": RUN})
                self.checksums(output)
            for runtime in ("lua", "script"):
                framework = downloaded / "native-ios" / f"qfli_{runtime}.xcframework"
                put(framework, "Info.plist", plistlib.dumps({"AvailableLibraries": []}))
                put(framework, f"ios-arm64/libqfli_{runtime}.a", b"fixture device archive")
            self.checksums(downloaded / "native-ios")
            put(downloaded / "native-ohos", "reports/setup.log", b"SDK verified")
            report = ci.verify_set(downloaded, "native", SOURCE, RUN)
            self.assertEqual(len(report["artifacts"]), 20)
            ci.write_json(downloaded / "native-ohos/x86_64/manifest.json", {
                "status": "passed", "platform": "ohos", "architecture": "arm64-v8a",
                "source_commit": SOURCE, "github_run_id": RUN})
            self.checksums(downloaded / "native-ohos/x86_64")
            with self.assertRaisesRegex(RuntimeError, "source/run/status/target"):
                ci.verify_set(downloaded, "native", SOURCE, RUN)

    def test_app_evidence_rejects_false_signing_and_readback_claims(self):
        for field in ("signing", "verification", "installation"):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                root = self.app_fixture(Path(directory), "linux", "x86_64")
                path = root / "reports/installer-inspection.json"
                reports = json.loads(path.read_text())
                reports[0][field] = "store_ready_without_verification"
                ci.write_json(path, reports)
                self.checksums(root)
                with self.assertRaisesRegex(RuntimeError, "exact verification/signing contract"):
                    ci.verify_app(root, "linux", "x86_64", SOURCE, RUN)

    def test_download_verification_evidence_is_outside_producer_globs(self):
        for workflow in ("apps", "native"):
            with self.subTest(workflow=workflow):
                text = (ci.ROOT / f".github/workflows/{workflow}.yml").read_text(encoding="utf-8")
                job = text.split("  verify-downloads:\n", 1)[1]
                pattern = re.search(r"(?m)^ {10}pattern: (\S+)$", job)
                evidence = re.findall(r"(?m)^ {10}name: (\S+)$", job)
                self.assertIsNotNone(pattern)
                self.assertEqual(len(evidence), 1)
                # Rerunning this job can see a report from its previous attempt.
                self.assertFalse(fnmatch.fnmatchcase(evidence[0], pattern.group(1)))
                self.assertIn("          overwrite: true\n", job)

    def test_app_verifier_runs_after_producer_failure_and_keeps_its_report(self):
        workflow = (ci.ROOT / ".github/workflows/apps.yml").read_text(encoding="utf-8")
        job = workflow.split("  verify-downloads:\n", 1)[1]
        self.assertIn("    needs: build\n    if: ${{ !cancelled() }}\n", job)
        verify = job.split("      - name: Verify actual package and compiler bytes against the target matrix\n", 1)[1]
        self.assertTrue(verify.startswith("        if: always()\n"))
        self.assertIn("      - name: Retain downstream acceptance evidence\n        if: always()\n", job)

    def test_workflow_checkouts_bind_application_to_pr_head_and_core_to_fixed_pin(self):
        head_ref = "${{ github.event.pull_request.head.sha || github.sha }}"
        expected_core = "97cad7ed134f6f9f3f1dae00a1a4a51586b4a524"
        for workflow in ("apps", "native"):
            with self.subTest(workflow=workflow):
                text = (ci.ROOT / f".github/workflows/{workflow}.yml").read_text(encoding="utf-8")
                lines = text.splitlines()
                blocks = []
                for index, line in enumerate(lines):
                    if "uses: actions/checkout@" not in line:
                        continue
                    start = index
                    while start > 0 and not lines[start].startswith("      - "):
                        start -= 1
                    end = index + 1
                    while end < len(lines) and not lines[end].startswith("      - "):
                        end += 1
                    blocks.append("\n".join(lines[start:end]))
                self.assertTrue(blocks, f"{workflow} has no source checkout")
                app_checkouts = [block for block in blocks
                                 if "repository: azurekiln2333/qflistudio-core" not in block]
                core_checkouts = [block for block in blocks
                                  if "repository: azurekiln2333/qflistudio-core" in block]
                self.assertTrue(app_checkouts)
                if workflow == "apps":
                    self.assertTrue(core_checkouts)
                else:
                    self.assertFalse(core_checkouts)
                for block in app_checkouts:
                    self.assertEqual(re.findall(r"(?m)^          ref: (.+)$", block), [head_ref])
                for block in core_checkouts:
                    self.assertEqual(re.findall(r"(?m)^          ref: (.+)$", block), [expected_core])

    def test_release_artifact_manifest_matches_real_application_jobs(self):
        manifest = json.loads((ci.ROOT / ".github/release-artifacts.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema"], 1)
        self.assertEqual(manifest["branch"], "main")
        self.assertEqual(manifest["android"], {
            "workflow": "apps.yml", "artifact": "app-android-universal",
            "files": ["*.apk"], "applicationId": "com.azurekiln.qfli.script"})
        self.assertEqual(manifest["ohos"], {
            "workflow": "apps.yml", "artifact": "app-ohos-arm64-v8a",
            "bundleName": "com.azurekiln.qfli.script",
            "hap": ["*.hap"], "app": ["*.app"]})
        workflow = (ci.ROOT / ".github/workflows/apps.yml").read_text(encoding="utf-8")
        self.assertIn("name: app-${{ matrix.platform }}-${{ matrix.arch }}", workflow)
        self.assertIn("{platform: android, arch: universal", workflow)
        self.assertIn("{platform: ohos, arch: arm64-v8a", workflow)

    def test_download_verification_source_is_checked_out_head_not_event_merge_sha(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            downloaded, report, summary = root / "downloaded", root / "report.json", root / "summary.md"
            downloaded.mkdir()
            merge_sha = "b" * 40
            environment = {"GITHUB_ACTIONS": "true", "GITHUB_SHA": merge_sha,
                           "GITHUB_RUN_ID": RUN, "GITHUB_STEP_SUMMARY": str(summary)}
            with patch.object(ci, "ROOT", root), \
                    patch.object(ci.subprocess, "check_output", return_value=SOURCE) as check_output, \
                    patch.dict("os.environ", environment, clear=True), patch("sys.argv", [
                        "ci_payloads.py", "verify-set", "--workflow", "apps",
                        "--directory", str(downloaded), "--report", str(report)]):
                with self.assertRaises(FileNotFoundError):
                    ci.main()
            check_output.assert_called_once_with(["git", "rev-parse", "--verify", "HEAD"],
                                                 cwd=root, text=True)
            evidence = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(evidence["source_commit"], SOURCE)
            self.assertNotEqual(evidence["source_commit"], merge_sha)

    def test_cli_verification_failure_retains_source_bound_evidence_and_raises(self):
        for workflow in ("apps", "native"):
            with self.subTest(workflow=workflow), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                downloaded, report, summary = root / "downloaded", root / "report.json", root / "summary.md"
                downloaded.mkdir()
                merge_sha = "b" * 40
                environment = {"GITHUB_ACTIONS": "true", "GITHUB_SHA": merge_sha,
                               "GITHUB_RUN_ID": RUN, "GITHUB_STEP_SUMMARY": str(summary)}
                with patch.object(ci, "ROOT", root), \
                        patch.object(ci.subprocess, "check_output", return_value=SOURCE), \
                        patch.dict("os.environ", environment, clear=True), patch("sys.argv", [
                        "ci_payloads.py", "verify-set", "--workflow", workflow,
                        "--directory", str(downloaded), "--report", str(report)]):
                    with self.assertRaises(FileNotFoundError):
                        ci.main()
                evidence = json.loads(report.read_text(encoding="utf-8"))
                self.assertEqual(evidence["source_commit"], SOURCE)
                self.assertNotEqual(evidence["source_commit"], merge_sha)
                self.assertEqual(evidence["github_run_id"], RUN)
                self.assertEqual(evidence["workflow"], workflow)
                self.assertEqual(evidence["verification"], "failed")
                self.assertEqual(evidence["error_type"], "FileNotFoundError")
                text = summary.read_text(encoding="utf-8")
                self.assertIn("Verification: `failed`.", text)
                self.assertNotIn("Verified ", text)

    def test_cli_success_preserves_payload_report_and_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report, summary = root / "report.json", root / "summary.md"
            expected = {"schema": ci.SCHEMA, "workflow": "native", "source_commit": SOURCE,
                        "github_run_id": RUN, "verification": "passed", "artifacts": [{"files": 39}]}
            environment = {"GITHUB_ACTIONS": "true", "GITHUB_SHA": SOURCE,
                           "GITHUB_RUN_ID": RUN, "GITHUB_STEP_SUMMARY": str(summary)}
            with patch.dict("os.environ", environment, clear=True), patch("sys.argv", [
                    "ci_payloads.py", "verify-set", "--workflow", "native", "--directory", str(root),
                    "--report", str(report)]), patch.object(ci, "checkout_source_commit", return_value=SOURCE), \
                    patch.object(ci, "verify_set", return_value=expected) as verify:
                ci.main()
            verify.assert_called_once_with(root, "native", SOURCE, RUN)
            self.assertEqual(json.loads(report.read_text(encoding="utf-8")), expected)
            self.assertIn("Verified 1 downloaded artifact payloads.", summary.read_text(encoding="utf-8"))

    def test_cli_refuses_non_actions_execution(self):
        with patch.dict("os.environ", {}, clear=True), patch("sys.argv", [
                "ci_payloads.py", "verify-set", "--workflow", "apps", "--directory", "not-read",
                "--report", "not-written"]):
            with self.assertRaises(SystemExit) as caught:
                ci.main()
        self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()

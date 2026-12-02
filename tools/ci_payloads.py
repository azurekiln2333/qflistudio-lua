"""Capture real CI compiler outputs and verify downloaded artifacts on a runner.

Only project object files and Flutter compiler outputs enter intermediate archives.
SDKs, global caches, signing configuration and entire build trees are never copied.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import subprocess
import tarfile
import zipfile

from inspect_lua_hap import OHOS_BUNDLE_NAME, inspect_ohos_app


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = 1
APP_TARGETS = (("windows", "x86_64"), ("linux", "x86_64"), ("macos", "arm64"),
               ("macos", "x86_64"), ("android", "universal"), ("ios", "arm64"),
               ("ohos", "arm64-v8a"), ("web", "browser"))
NATIVE_TARGETS = (("windows", "x86_64"), ("linux", "x86_64"), ("macos", "arm64"),
                  ("macos", "x86_64"), ("android", "arm64-v8a"),
                  ("android", "armeabi-v7a"), ("android", "x86_64"),
                  ("ohos", "arm64-v8a"), ("ohos", "x86_64"),
                  ("ios", "device-arm64"), ("ios", "simulator-universal"))
ELF_ARCHES = {62: "x86_64", 183: "arm64", 40: "arm"}
MACH_ARCHES = {0x1000007: "x86_64", 0x100000C: "arm64"}
SIGNING = {
    "android": "debug_key_for_testing_not_store_release",
    "ios": "unsigned_requires_signing_before_device_installation",
    "ohos": "unsigned_requires_signing_before_device_installation",
    "macos": "ad_hoc_not_notarized", "linux": "not_applicable",
    "windows": "unsigned_executable", "web": "not_applicable",
}
INSTALLER_EVIDENCE = {
    "exe": ("silent_install_payload_matched_and_uninstalled", "unsigned_installer",
            "installed_payload_matched_and_uninstalled"),
    "rpm": ("package_queried_extracted_and_payload_matched", "unsigned_package", "not_run"),
    "deb": ("package_extracted_and_payload_matched", "unsigned_package",
            "installed_payload_matched_and_removed"),
    "dmg": ("image_verified_mounted_payload_matched_and_signature_checked",
            "app_ad_hoc_dmg_unsigned_not_notarized", "not_run"),
    "ipa": ("archive_read_back_and_payload_matched",
            "unsigned_requires_signing_before_device_installation", "not_run"),
    "apk": ("package_inspected_installation_not_run", SIGNING["android"], "not_run"),
    "hap": ("package_inspected_installation_not_run", SIGNING["ohos"], "not_run"),
    "app": ("package_inspected_installation_not_run", SIGNING["ohos"], "not_run"),
}
NATIVE_ROOTS = {
    "windows": ("build/windows", "native/build/script-windows"),
    "linux": ("build/linux",), "macos": ("build/macos",), "ios": ("build/ios",),
    "android": ("android/app/.cxx", "android/.cxx", "build/app/intermediates/cxx", "build/.cxx"),
    "ohos": ("ohos/entry/.cxx", "ohos/entry/build", "ohos/.cxx", "build/ohos"),
}


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def safe_name(value):
    path = PurePosixPath(value)
    if (not value or path.is_absolute() or ".." in path.parts or "\\" in value
            or ":" in value or str(path) != value):
        raise RuntimeError(f"Unsafe artifact path: {value!r}")
    return value


def regular_project_file(root, path):
    """Reject link/reparse traversal in every component, including the repo root."""
    root, path = Path(os.path.abspath(root)), Path(os.path.abspath(path))
    if not path.is_relative_to(root):
        raise RuntimeError(f"Intermediate escapes the project root: {path}")
    for candidate in (path, *path.parents):
        info = candidate.lstat()
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & 0x400):
            raise RuntimeError(f"Intermediate path traverses a link/reparse point: {candidate}")
    if not stat.S_ISREG(path.lstat().st_mode):
        raise RuntimeError(f"Intermediate is not a regular project output: {path}")
    return path


def target_arches(arch):
    if arch == "universal":
        return {"arm64", "arm", "x86_64"}
    if arch == "simulator-universal":
        return {"arm64", "x86_64"}
    normalized = {"arm64-v8a": "arm64", "armeabi-v7a": "arm",
                  "device-arm64": "arm64"}.get(arch, arch)
    return {normalized}


def binary_identity(header, read_at=None):
    """Inspect ELF/PE/COFF/Mach-O headers, including every universal slice."""
    if header[:2] == b"MZ":
        # PE/COFF specification: DOS+0x3c points to signature and COFF header.
        if len(header) < 64:
            raise RuntimeError("Truncated DOS header in PE compiler output")
        offset = struct.unpack_from("<I", header, 60)[0]
        image = read_at(offset, 26) if read_at else header[offset:offset + 26]
        if len(image) != 26 or image[:4] != b"PE\0\0":
            raise RuntimeError("Invalid PE compiler output signature/header")
        machine = struct.unpack_from("<H", image, 4)[0]
        optional_size, flags = struct.unpack_from("<HH", image, 20)
        if optional_size < 2 or not flags & 0x0002 or struct.unpack_from("<H", image, 24)[0] != 0x20B:
            raise RuntimeError("PE compiler output is not a linked PE32+ image")
        return "linked", {{0x8664: "x86_64", 0xAA64: "arm64"}.get(machine, "unknown")}
    if header[:4] == b"\x7fELF" and len(header) >= 20 and header[5] == 1:
        kind, machine = struct.unpack_from("<HH", header, 16)
        return ("object" if kind == 1 else "linked", {ELF_ARCHES.get(machine, "unknown")})
    if len(header) >= 20 and header[:2] in (b"\x64\x86", b"\x64\xaa"):
        return "object", {"x86_64" if header[:2] == b"\x64\x86" else "arm64"}
    if len(header) >= 16 and header[:4] in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe"):
        cpu, _, kind = struct.unpack_from("<III", header, 4)
        return ("object" if kind == 1 else "linked", {MACH_ARCHES.get(cpu, "unknown")})
    if len(header) >= 8 and header[:4] in (b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"):
        count = struct.unpack_from(">I", header, 4)[0]
        width = 32 if header[:4] == b"\xca\xfe\xba\xbf" else 20
        if not 1 <= count <= 8 or len(header) < 8 + count * width:
            raise RuntimeError("Invalid universal Mach-O header")
        if read_at is None:
            raise RuntimeError("Universal Mach-O requires inspection of every slice header")
        kinds, arches = set(), set()
        for index in range(count):
            start = 8 + index * width
            cpu = struct.unpack_from(">I", header, start)[0]
            offset = struct.unpack_from(">Q" if width == 32 else ">I", header, start + 8)[0]
            if offset < 8 + count * width:
                raise RuntimeError("Invalid universal Mach-O slice offset")
            thin = read_at(offset, 16)
            if len(thin) != 16:
                raise RuntimeError("Truncated universal Mach-O slice header")
            kind, values = binary_identity(thin)
            if values != {MACH_ARCHES.get(cpu, "unknown")}:
                raise RuntimeError("Universal Mach-O slice architecture differs from its table")
            kinds.add(kind)
            arches.update(values)
        if len(kinds) != 1:
            raise RuntimeError("Universal Mach-O mixes object and linked slices")
        return kinds.pop(), arches
    raise RuntimeError("Compiler output has no supported target header")


def category(path, header, read_at=None):
    name = Path(path).name
    if name.endswith((".o", ".obj")):
        kind, arches = binary_identity(header, read_at)
        if kind != "object":
            raise RuntimeError(f"Not a relocatable compiler object: {path}")
        return "native_object", arches
    if name in ("app.dill", "kernel_blob.bin"):
        if header[:4] != b"\x90\xab\xcd\xef":
            raise RuntimeError(f"Not a Dart kernel intermediate: {path}")
        return "dart_kernel", set()
    if name in ("main.dart.js", "main.dart.wasm"):
        if name.endswith(".wasm"):
            if header[:4] != b"\x00asm":
                raise RuntimeError("Invalid WebAssembly compiler output")
            return "web_wasm", set()
        if not header.strip() or b"\x00" in header:
            raise RuntimeError("Invalid JavaScript compiler output")
        header.decode("utf-8", errors="ignore")  # A prefix can end inside a valid UTF-8 sequence.
        return "web_javascript", set()
    if name in ("app.so", "App"):
        kind, arches = binary_identity(header, read_at)
        if kind != "linked":
            raise RuntimeError(f"Not a linked Flutter AOT intermediate: {path}")
        return "flutter_aot", arches
    raise RuntimeError(f"Unsupported intermediate category: {path}")


def bridge_name(path):
    name = Path(path).name.lower()
    for runtime in ("lua", "script"):
        if name in (f"qfli_{runtime}.o", f"qfli_{runtime}.obj",
                    f"qfli_{runtime}.c.o", f"qfli_{runtime}.c.obj"):
            return runtime
    return None


def validate_categories(entries, kind, platform, arch):
    if not entries or any(item["bytes"] <= 0 for item in entries):
        raise RuntimeError("Intermediate payload must contain nonempty compiler outputs")
    allowed = target_arches(arch)
    seen = set()
    bridges = {"lua": set(), "script": set()}
    for item in entries:
        safe_name(item["path"])
        if item["path"] in seen:
            raise RuntimeError("Duplicate intermediate path")
        seen.add(item["path"])
        arches = set(item["architectures"])
        if arches and not arches <= allowed:
            raise RuntimeError(f"Wrong target architecture in {item['path']}: {sorted(arches)}")
        if kind == "native":
            if item["category"] != "native_object" or not arches:
                raise RuntimeError("Native payload requires target object files")
            bridge = bridge_name(item["path"])
            if bridge:
                bridges[bridge].update(arches)
        elif item["category"] not in {"dart_kernel", "flutter_aot", "web_javascript", "web_wasm"}:
            raise RuntimeError("Flutter payload contains a non-Flutter category")
    if kind == "native" and any(value != allowed for value in bridges.values()):
        raise RuntimeError(f"Missing Lua/Script compiler objects for {sorted(allowed)}: {bridges}")
    if kind == "flutter":
        categories = {item["category"] for item in entries}
        if platform == "web":
            if not categories & {"web_javascript", "web_wasm"}:
                raise RuntimeError("Web payload lacks its actual compiler output")
        elif "dart_kernel" not in categories and "flutter_aot" not in categories:
            raise RuntimeError("Flutter payload lacks kernel/AOT compiler output")
        else:
            coverage = {value for item in entries if item["category"] == "flutter_aot"
                        for value in item["architectures"]}
            if coverage != allowed:
                raise RuntimeError(f"Flutter AOT coverage differs from {sorted(allowed)}: {sorted(coverage)}")


def collect_payload(root, paths, output, *, kind, platform, arch, source, run_id, toolchain):
    root, output = Path(os.path.abspath(root)), Path(output)
    if output.exists():
        raise RuntimeError(f"Refusing to reuse intermediate payload: {output}")
    files, entries = [], []
    for path in sorted(set(Path(path) for path in paths)):
        path = regular_project_file(root, path)
        name = safe_name(path.relative_to(root).as_posix())
        with path.open("rb") as stream:
            label, arches = category(name, stream.read(512),
                                     lambda offset, size: (stream.seek(offset), stream.read(size))[1])
        entries.append({"path": name, "bytes": path.stat().st_size, "sha256": sha256(path),
                        "category": label, "architectures": sorted(arches)})
        files.append(path)
    validate_categories(entries, kind, platform, arch)
    output.mkdir(parents=True)
    archive = output / "payload.tar.gz"
    with tarfile.open(archive, "w:gz", dereference=False) as package:
        for path in files:
            package.add(path, arcname=path.relative_to(root).as_posix(), recursive=False)
    manifest = {"schema": SCHEMA, "kind": kind, "platform": platform, "architecture": arch,
                "build_mode": "release", "source_commit": source, "github_run_id": str(run_id),
                "toolchain": toolchain, "files": entries,
                "architecture_coverage": sorted({value for item in entries
                                                  for value in item["architectures"]}),
                "archive": {"path": archive.name, "bytes": archive.stat().st_size,
                            "sha256": sha256(archive)}}
    write_json(output / "manifest.json", manifest)
    (output / "SHA256SUMS").write_text(
        f"{sha256(archive)}  payload.tar.gz\n{sha256(output / 'manifest.json')}  manifest.json\n",
        encoding="utf-8")
    return manifest


def project_objects(roots):
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if path.suffix.lower() not in (".o", ".obj") or path.is_symlink():
                continue
            name = path.as_posix()
            if (bridge_name(path) or "qfli_lua_native/" in name
                    or "/qfli_lua_engine.dir/" in name or "/qfli_script_engine.dir/" in name):
                yield path


def capture_app_native(root, platform, arch, manifest, *, phase):
    root = Path(os.path.abspath(root))
    output = root / f"build/intermediate-artifacts/app-native-{platform}-{arch}"
    collect_payload(root, project_objects([root / name for name in NATIVE_ROOTS[platform]]),
                    output, kind="native", platform=platform, arch=arch,
                    source=manifest["source_commit"], run_id=manifest["github_run_id"],
                    toolchain={**manifest["flutter"], "capture_phase": phase})
    return output.relative_to(root).as_posix()


def capture_app(root, platform, arch, manifest):
    """Called before installer scratch cleanup and before app packages are staged."""
    root = Path(os.path.abspath(root))
    common = {"platform": platform, "arch": arch, "source": manifest["source_commit"],
              "run_id": manifest["github_run_id"], "toolchain": manifest["flutter"]}
    outputs = {}
    if platform != "web":
        # APK's per-ABI object trees can be replaced by the subsequent AAB build.
        previous = manifest.get("intermediate_payloads", {}).get("native")
        if previous:
            verify_payload(root / previous, kind="native", platform=platform, arch=arch,
                           source=common["source"], run_id=common["run_id"])
            outputs["native"] = previous
        else:
            outputs["native"] = capture_app_native(root, platform, arch, manifest, phase="release_build_complete")
    compiler_roots = [root / ".dart_tool/flutter_build", root / "build/app/intermediates/flutter",
                      root / "build/windows", root / "build/linux", root / "build/macos",
                      root / "build/ios", root / "build/web"]
    names = {"app.dill", "kernel_blob.bin", "app.so", "App", "main.dart.js", "main.dart.wasm"}
    files = [path for compiler in compiler_roots if compiler.is_dir()
             for path in compiler.rglob("*")
             if path.name in names and path.is_file() and not path.is_symlink()]
    output = root / f"build/intermediate-artifacts/app-flutter-{platform}-{arch}"
    collect_payload(root, files, output, kind="flutter", **common)
    outputs["flutter"] = output.relative_to(root).as_posix()
    return outputs


def verify_checksums(root):
    root = Path(root)
    expected = {}
    for line in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        value, name = line.split("  ", 1)
        safe_name(name)
        if name in expected or len(value) != 64:
            raise RuntimeError("Invalid or duplicate checksum receipt")
        expected[name] = value
    actual = {path.relative_to(root).as_posix(): sha256(path) for path in root.rglob("*")
              if path.is_file() and path.name != "SHA256SUMS"}
    if actual != expected or not actual:
        raise RuntimeError(f"Downloaded artifact checksum/file set mismatch: {root.name}")


def verify_payload(root, *, kind, platform, arch, source, run_id):
    root = Path(root)
    verify_checksums(root)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    expected = {"schema": SCHEMA, "kind": kind, "platform": platform, "architecture": arch,
                "build_mode": "release", "source_commit": source, "github_run_id": str(run_id)}
    if any(manifest.get(key) != value for key, value in expected.items()) or not manifest.get("toolchain"):
        raise RuntimeError(f"Intermediate identity/schema mismatch: {root.name}")
    receipt = manifest["archive"]
    if receipt["path"] != "payload.tar.gz":
        raise RuntimeError("Unexpected payload archive path")
    archive = root / receipt["path"]
    if receipt["bytes"] != archive.stat().st_size or receipt["sha256"] != sha256(archive):
        raise RuntimeError("Payload archive receipt mismatch")
    wanted = {item["path"]: item for item in manifest["files"]}
    if len(wanted) != len(manifest["files"]):
        raise RuntimeError("Duplicate intermediate receipt")
    observed = []
    with tarfile.open(archive, "r:gz") as package:
        for member in package:
            safe_name(member.name)
            if not member.isfile() or member.name not in wanted:
                raise RuntimeError("Unexpected/nonregular intermediate archive member")
            stream = package.extractfile(member)
            header = stream.read(512)
            value = hashlib.sha256(header)
            for block in iter(lambda: stream.read(1 << 20), b""):
                value.update(block)
            label, arches = category(member.name, header,
                                     lambda offset, size: (stream.seek(offset), stream.read(size))[1])
            observed.append({"path": member.name, "bytes": member.size, "sha256": value.hexdigest(),
                             "category": label, "architectures": sorted(arches)})
    validate_categories(observed, kind, platform, arch)
    coverage = sorted({value for item in observed for value in item["architectures"]})
    if coverage != manifest.get("architecture_coverage"):
        raise RuntimeError("Intermediate architecture coverage receipt mismatch")
    if sorted(observed, key=lambda row: row["path"]) != sorted(manifest["files"], key=lambda row: row["path"]):
        raise RuntimeError("Downloaded payload bytes/categories differ from manifest")
    return {"artifact": root.name, "kind": kind, "platform": platform, "architecture": arch,
            "files": len(observed), "bytes": sum(item["bytes"] for item in observed),
            "archive_sha256": sha256(archive), "architecture_coverage": coverage,
            "verification": "downloaded_bytes_target_and_categories_verified"}


def expected_packages(platform, arch):
    stem = f"qfliscript-{platform}-{arch}"
    if platform == "android":
        return {*(f"app-{abi}-release.apk" for abi in ("arm64-v8a", "armeabi-v7a", "x86_64")),
                "app-release.aab"}
    if platform == "ohos":
        return {"entry-default-unsigned.hap", "ohos-default-unsigned.app"}
    names = {stem + ".tar.gz"}
    names.update({"windows": {stem + "-setup.exe"}, "linux": {stem + ".deb", stem + ".rpm"},
                  "macos": {stem + ".dmg"}, "ios": {stem + "-unsigned.ipa"}, "web": set()}[platform])
    return names


def inspect_package(path):
    with path.open("rb") as stream:
        head = stream.read(512)
        if path.name.endswith(".dmg"):
            stream.seek(-512, 2)
            if stream.read(4) != b"koly":
                raise RuntimeError("Downloaded DMG lacks its image trailer")
    if path.name.endswith(".tar.gz"):
        with tarfile.open(path, "r:gz") as archive:
            members = archive.getmembers()
            if not any(item.isfile() and item.size > 0 for item in members):
                raise RuntimeError("Empty application archive")
            for member in members:
                safe_name(member.name)
    elif path.suffix in (".apk", ".aab", ".hap", ".app", ".ipa"):
        with zipfile.ZipFile(path) as archive:
            if not archive.namelist() or archive.testzip():
                raise RuntimeError("Downloaded application ZIP failed integrity check")
            for name in archive.namelist():
                safe_name(name.rstrip("/"))
            if path.suffix == ".ipa" and not any(name.startswith("Payload/") and name.endswith(".app/Info.plist")
                                                  for name in archive.namelist()):
                raise RuntimeError("IPA lacks Payload app metadata")
    elif path.suffix == ".exe" and head[:2] != b"MZ":
        raise RuntimeError("Downloaded Windows installer is not PE")
    elif path.suffix == ".deb" and head[:8] != b"!<arch>\n":
        raise RuntimeError("Downloaded DEB is not an ar package")
    elif path.suffix == ".rpm" and head[:4] != b"\xed\xab\xee\xdb":
        raise RuntimeError("Downloaded RPM has no package lead")


def verify_app(root, platform, arch, source, run_id):
    verify_checksums(root)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    expected = {"status": "passed", "application_package": True, "platform": platform,
                "architecture": arch, "source_commit": source, "github_run_id": str(run_id),
                "verification": "release_compiled_and_package_inspected", "signing": SIGNING[platform]}
    if any(manifest.get(key) != value for key, value in expected.items()):
        raise RuntimeError(f"Application package identity/status mismatch: {root.name}")
    wanted = expected_packages(platform, arch)
    files = {path.name for path in (root / "packages").iterdir() if path.is_file()}
    receipts = manifest["packages"]
    if files != wanted or {row["path"] for row in receipts} != {"packages/" + name for name in wanted}:
        raise RuntimeError(f"Missing or unexpected application packages: {root.name}")
    for receipt in receipts:
        path = root / safe_name(receipt["path"])
        if not receipt["bytes"] or receipt["bytes"] != path.stat().st_size or receipt["sha256"] != sha256(path):
            raise RuntimeError("Downloaded application package receipt mismatch")
        inspect_package(path)
    ohos_app = None
    if platform == "ohos":
        by_name = {Path(row["path"]).name: root / safe_name(row["path"]) for row in receipts}
        ohos_app = inspect_ohos_app(by_name["ohos-default-unsigned.app"],
                                    by_name["entry-default-unsigned.hap"], OHOS_BUNDLE_NAME)
    reports = json.loads((root / "reports/installer-inspection.json").read_text(encoding="utf-8"))
    installer_names = wanted - {name for name in wanted if name.endswith((".tar.gz", ".aab"))}
    if (len(reports) != len(installer_names) or {row["file"] for row in reports} != installer_names
            or len(manifest["installers"]) != len(installer_names)
            or {row["path"] for row in manifest["installers"]} != {"packages/" + name for name in installer_names}):
        raise RuntimeError("Missing installer read-back/signing evidence")
    for report in reports:
        suffix = Path(report["file"]).suffix[1:]
        expected_evidence = INSTALLER_EVIDENCE[suffix]
        if (report.get("format") != suffix or tuple(report.get(key) for key in
                ("verification", "signing", "installation")) != expected_evidence):
            raise RuntimeError("Installer evidence differs from its exact verification/signing contract")
        receipt = next(row for row in manifest["installers"] if row["path"] == "packages/" + report["file"])
        if receipt.get("format") != suffix or receipt.get("verification") != expected_evidence[0]:
            raise RuntimeError("Installer manifest differs from producer read-back evidence")
    return {"artifact": root.name, "platform": platform, "architecture": arch,
            "packages": sorted(wanted), "signing": manifest["signing"],
            "ohos_app": ohos_app,
            "producer_installer_readback": reports, "downstream_installation": "not_run",
            "verification": "downloaded_package_bytes_checksums_and_producer_evidence_verified"}


def verify_native_artifact(root, source, run_id):
    root = Path(root)
    if root.name == "native-ohos":
        # OHOS intentionally uploads two independent build outputs plus setup reports.
        targets = [(root / abi, "ohos", abi) for abi in ("arm64-v8a", "x86_64")]
        if ({path.name for path in root.iterdir()} - {"reports"}
                != {"arm64-v8a", "x86_64"}):
            raise RuntimeError("Combined OHOS artifact lacks its exact two ABI directories")
    elif root.name == "native-ios":
        verify_checksums(root)  # Covers XCFrameworks and aggregate packaging reports.
        targets = [(root / abi, "ios", abi) for abi in ("device-arm64", "simulator-universal")]
        for runtime in ("lua", "script"):
            framework = root / f"qfli_{runtime}.xcframework"
            if not (framework / "Info.plist").is_file() or not any(framework.rglob(f"libqfli_{runtime}.a")):
                raise RuntimeError("Downloaded iOS artifact lacks a complete XCFramework")
    else:
        matches = [(platform, arch) for platform, arch in NATIVE_TARGETS
                   if root.name == f"native-{platform}-{arch}"]
        if len(matches) != 1:
            raise RuntimeError("Unknown native library target artifact")
        targets = [(root, *matches[0])]
    expected_manifests = {directory / "manifest.json" for directory, _, _ in targets}
    if set(root.rglob("manifest.json")) != expected_manifests:
        raise RuntimeError("Native artifact contains missing or unexpected target manifests")
    for directory, platform, arch in targets:
        verify_checksums(directory)
        data = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        if (data.get("status") != "passed" or data.get("source_commit") != source
                or str(data.get("github_run_id")) != str(run_id)
                or data.get("platform") != platform or data.get("architecture") != arch):
            raise RuntimeError("Native library manifest failed source/run/status/target check")
        for runtime in ("lua", "script"):
            files = list((directory / "lib").glob(f"libqfli_{runtime}.*"))
            if len(files) != 1 or files[0].stat().st_size <= 0:
                raise RuntimeError("Native runtime library is missing/empty")
    return {"artifact": root.name, "manifests": len(targets),
            "verification": "downloaded_native_libraries_and_checksums_verified"}


def verify_set(directory, workflow, source, run_id):
    directory = Path(directory)
    results, expected = [], set()
    if workflow == "apps":
        for platform, arch in APP_TARGETS:
            name = f"app-{platform}-{arch}"
            expected.add(name)
            results.append(verify_app(directory / name, platform, arch, source, run_id))
            for kind in (("flutter",) if platform == "web" else ("native", "flutter")):
                name = f"app-{kind}-{platform}-{arch}"
                expected.add(name)
                results.append(verify_payload(directory / name, kind=kind, platform=platform,
                                              arch=arch, source=source, run_id=run_id))
    else:
        for platform, arch in NATIVE_TARGETS:
            name = f"native-intermediate-{platform}-{arch}"
            expected.add(name)
            results.append(verify_payload(directory / name, kind="native", platform=platform,
                                          arch=arch, source=source, run_id=run_id))
        names = ("native-windows-x86_64", "native-linux-x86_64", "native-macos-arm64",
                 "native-macos-x86_64", "native-android-arm64-v8a", "native-android-armeabi-v7a",
                 "native-android-x86_64", "native-ohos", "native-ios")
        for name in names:
            expected.add(name)
            results.append(verify_native_artifact(directory / name, source, run_id))
    if {path.name for path in directory.iterdir()} != expected:
        raise RuntimeError("Downloaded artifact set differs from the target matrix")
    return {"schema": SCHEMA, "workflow": workflow, "source_commit": source,
            "github_run_id": str(run_id), "verification": "passed", "artifacts": results}


def checkout_source_commit():
    """Bind downloaded-artifact checks to checked-out source, not event merge context."""
    source = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"],
                                     cwd=ROOT, text=True).strip()
    if not re.fullmatch(r"[0-9a-f]{40}", source):
        raise RuntimeError("Application checkout did not resolve to a full Git commit")
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("capture-native")
    capture.add_argument("--platform", required=True)
    capture.add_argument("--arch", required=True)
    capture.add_argument("--build-dir", type=Path, required=True)
    capture.add_argument("--output-dir", type=Path, required=True)
    capture.add_argument("--build-manifest", type=Path, required=True)
    verify = commands.add_parser("verify-set")
    verify.add_argument("--workflow", choices=("apps", "native"), required=True)
    verify.add_argument("--directory", type=Path, required=True)
    verify.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get("GITHUB_ACTIONS") != "true":
        parser.error("CI payload capture/download verification runs only in GitHub Actions")
    if args.command == "capture-native":
        identity = json.loads(args.build_manifest.read_text(encoding="utf-8"))
        if identity.get("status") != "passed":
            raise RuntimeError("Cannot capture a failed native build as accepted intermediates")
        reports = args.build_manifest.parent / "reports"
        cmake = (reports / "cmake-version.txt").read_text(encoding="utf-8")
        collect_payload(ROOT, project_objects([Path(os.path.abspath(args.build_dir))]), args.output_dir,
                        kind="native", platform=args.platform, arch=args.arch,
                        source=identity["source_commit"], run_id=identity["github_run_id"],
                        toolchain={"cmake": cmake, "verification": identity["verification"],
                                   "configure_log_sha256": sha256(reports / "configure.log")})
    else:
        report = {"schema": SCHEMA, "workflow": args.workflow,
                  "source_commit": None,
                  "github_run_id": os.environ["GITHUB_RUN_ID"], "verification": "failed"}
        try:
            report["source_commit"] = checkout_source_commit()
            report = verify_set(args.directory, args.workflow, report["source_commit"],
                                report["github_run_id"])
        except Exception as error:
            # Missing/failed producer payloads must fail the job and leave a
            # source-bound report for the workflow's always-upload evidence step.
            report.update(error=str(error), error_type=type(error).__name__)
            raise
        finally:
            write_json(args.report, report)
            print(json.dumps(report, indent=2))
            if os.environ.get("GITHUB_STEP_SUMMARY"):
                with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
                    stream.write(f"## Download verification: {args.workflow}\n\n"
                                 f"Source: `{report['source_commit']}`; run `{report['github_run_id']}`.\n\n"
                                 f"Verification: `{report['verification']}`.\n\n")
                    if report["verification"] == "passed":
                        stream.write(f"Verified {len(report['artifacts'])} downloaded artifact payloads.\n\n")
                    stream.write("```json\n" + json.dumps(report, indent=2) + "\n```\n")


if __name__ == "__main__":
    main()

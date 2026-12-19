"""Synthetic package regressions; run ordinary and -S discovery only in Actions.

These fixtures are deliberately not executable programs, signed APKs or device
receipts. Tests exercise the real byte parsers and rejection paths without a
compiler, SDK, emulator, downloads or project/private input fixtures.
"""

from contextlib import contextmanager
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import xml.etree.ElementTree as ET
import zipfile

import ci_toolchain_package as ci


def digest(data):
    return hashlib.sha256(data).hexdigest()


def elf(abi="x86_64", *, kind="pie", entry=None, interpreter=b"/system/bin/linker64\0",
        alignment=16384, needed=("libc.so", "libqfli_lua.so"), extra=(), flags=5,
        rpath=None, runpath=None):
    """A bounded structural ELF fixture, never a compiled/launchable binary."""
    data = bytearray(2048)
    data[:7] = b"\x7fELF\x02\x01\x01"
    strings = bytearray(b"\0")
    indices = []
    for name in needed:
        indices.append(len(strings))
        strings.extend(name.encode("ascii") + b"\0")
    search_indices = {}
    for tag, value in ((15, rpath), (29, runpath)):
        if value is not None:
            search_indices[tag] = len(strings)
            strings.extend(value.encode("ascii") + b"\0")
    tags = [(1, index) for index in indices] + [(5, 1024), (10, len(strings))]
    tags.extend(search_indices.items())
    if kind == "pie":
        tags.append((0x6FFFFFFB, 0x08000000))
    tags += list(extra) + [(0, 0)]
    dynamic = b"".join(struct.pack("<qQ", *row) for row in tags)
    struct.pack_into("<HHIQQQIHHHHHH", data, 16, 3, ci.MACHINES[abi], 1,
                     (768 if kind == "pie" else 0) if entry is None else entry,
                     64, 0, 0, 64, 56, 3 if kind == "pie" else 2, 0, 0, 0)
    struct.pack_into("<IIQQQQQQ", data, 64, 1, flags, 0, 0, 0, len(data), len(data), alignment)
    struct.pack_into("<IIQQQQQQ", data, 120, 2, 4, 512, 512, 512, len(dynamic), len(dynamic), 8)
    if kind == "pie":
        struct.pack_into("<IIQQQQQQ", data, 176, 3, 4, 900, 900, 900,
                         len(interpreter), len(interpreter), 1)
        data[900:900 + len(interpreter)] = interpreter
    data[512:512 + len(dynamic)] = dynamic
    data[1024:1024 + len(strings)] = strings
    return bytes(data)


def capabilities(*, commands=False, ohos=False):
    aliases = {"lua": {"file": "libqfli_lua_command.so", "kind": "pie"}} if commands else {}
    actions = [
        {"action": "compile", "languages": ["lua"], "engine": "lua-5.4.8", "mode": "artifact",
         "inputs": ["source"], "outputs": ["lua-bytecode"], "stdinPolicy": "none",
         "acceptedExtensions": [".lua"], "commands": []},
        {"action": "run", "languages": ["lua"], "engine": "lua-5.4.8", "mode": "vm",
         "inputs": ["source", "lua-bytecode"], "outputs": [],
         "stdinPolicy": "request-preferred-project-input-file-fallback",
         "acceptedExtensions": [".lua", ".luac"], "commands": ["lua"] if commands else []},
    ]
    return {"schema": 1, "protocol": "qfli-toolchain/1", "revision": 1,
            "language": "lua", "languages": ["lua"], "platforms": {
                "android": {"actions": actions, "commands": aliases, "delivery": "jsonl",
                            "presentation": "caller", "nestedPath": False},
                "ohos": {"actions": copy.deepcopy(actions) if ohos else [], "commands": {},
                         "delivery": "final" if ohos else "none",
                         "presentation": "receiver", "nestedPath": False}}}


def asset_zip(fixture, archive_id, entries, *, abi="common"):
    """Declare one real asset ZIP; the caller adds the matching file rows."""
    data = zip_bytes(entries)
    fixture["entries"]["assets/qfli-toolchain/data/lua.zip"] = data
    fixture["manifest"]["assets"]["archives"] = [{
        "id": archive_id, "assetPath": "qfli-toolchain/data/lua.zip", "abi": abi,
        "size": len(data), "sha256": digest(data)}]


def archive_reference_rows(archives, payload=b"Lua documentation"):
    """One exact-reference file row per declared archive, for identity checks."""
    return [{"path": f"doc/{index}/lua.txt", "abi": "common", "size": len(payload),
             "sha256": digest(payload), "source": {"archive": name, "entry": "doc/lua.txt"}}
            for index, name in enumerate(archives)]


def escaped_wire(token):
    """Spell every character as a JSON \\u escape: identical decoded identity."""
    return "".join("\\u%04x" % ord(character) for character in token)


def metadata(caps):
    profile = caps["platforms"]["android"]
    return {"protocol": "qfli-toolchain/1", "language": "lua", "version": "1.0.0",
            "actions": ci.canonical_json([row["action"] for row in profile["actions"]]).decode(),
            "commands": ci.canonical_json({name: row["file"] for name, row in profile["commands"].items()}).decode(),
            "assetsVersion": "lua-5.4.8", "manifest": "qfli-toolchain/manifest.json"}


def xml_manifest(meta=None, *, package=ci.APPLICATION_ID):
    android = lambda key: "{" + ci.ANDROID_NS + "}" + key
    root = ET.Element("manifest", {"package": package, android("versionCode"): "1",
                                   android("versionName"): "1.0.0"})
    ET.SubElement(root, "uses-sdk", {android("minSdkVersion"): "24", android("targetSdkVersion"): "35"})
    app = ET.SubElement(root, "application", {android("hasCode"): "false",
                                             android("extractNativeLibs"): "true"})
    for name, value in (meta or {}).items():
        ET.SubElement(app, "meta-data", {android("name"): ci.META_PREFIX + name, android("value"): value})
    return root


def axml(root, *, utf8=True):
    """Encode fixture XML as real chunked AXML, independent of the decoder."""
    strings = []

    def add(value):
        if value not in strings:
            strings.append(value)
        return strings.index(value)

    def split(value):
        return value[1:].split("}", 1) if value.startswith("{") else (None, value)

    def collect(node):
        add(node.tag)
        for key, value in node.attrib.items():
            namespace, name = split(key)
            if namespace:
                add(namespace)
            add(name)
            add(value)
        for child in node:
            collect(child)

    collect(root)

    def length(value, wide=False):
        if wide:
            return struct.pack("<H", value) if value < 32768 else struct.pack("<HH", 0x8000 | (value >> 16), value & 65535)
        return bytes([value]) if value < 128 else bytes([0x80 | (value >> 8), value & 255])

    payload, offsets = bytearray(), []
    for value in strings:
        offsets.append(len(payload))
        units = len(value.encode("utf-16-le")) // 2
        if utf8:
            encoded = value.encode("utf-8")
            payload.extend(length(units) + length(len(encoded)) + encoded + b"\0")
        else:
            payload.extend(length(units, True) + value.encode("utf-16-le") + b"\0\0")
    payload.extend(bytes((-len(payload)) % 4))
    start = 28 + 4 * len(strings)
    pool = struct.pack("<HHIIIIII", 1, 28, start + len(payload), len(strings), 0,
                       0x100 if utf8 else 0, start, 0)
    pool += b"".join(struct.pack("<I", value) for value in offsets) + payload
    resources = [ci.ANDROID_ATTRIBUTE_IDS.get(value, 0) for value in strings]
    resource_chunk = struct.pack("<HHI", 0x180, 8, 8 + 4 * len(resources))
    resource_chunk += b"".join(struct.pack("<I", value) for value in resources)

    def encode(node):
        attrs = []
        for key, value in node.attrib.items():
            namespace, name = split(key)
            index = add(value)
            if namespace == ci.ANDROID_NS and name in ("hasCode", "extractNativeLibs", "debuggable", "testOnly"):
                typed, actual = 0x12, int(value == "true")
            elif namespace == ci.ANDROID_NS and name in ("versionCode", "minSdkVersion", "targetSdkVersion"):
                typed, actual = 0x10, int(value)
            elif (node.tag == "meta-data" and name == "value"
                  and node.get("{" + ci.ANDROID_NS + "}name") == "ordinary.product.flag"):
                typed, actual = 0x12, int(value == "true")
            else:
                typed, actual = 3, index
            attrs.append(struct.pack("<IIIHBBI", add(namespace) if namespace else 0xFFFFFFFF,
                                     add(name), index, 8, 0, typed, actual))
        chunk = struct.pack("<HHIII", 0x102, 16, 36 + 20 * len(attrs), 1, 0xFFFFFFFF)
        chunk += struct.pack("<IIHHHHHH", 0xFFFFFFFF, add(node.tag), 20, 20, len(attrs), 0, 0, 0)
        chunk += b"".join(attrs)
        chunk += b"".join(encode(child) for child in node)
        chunk += struct.pack("<HHIIIII", 0x103, 16, 24, 1, 0xFFFFFFFF, 0xFFFFFFFF, add(node.tag))
        return chunk

    body = pool + resource_chunk + encode(root)
    return struct.pack("<HHI", 3, 8, 8 + len(body)) + body


def zip_bytes(entries):
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return result.getvalue()


def zip_bytes_with_raw_name(name, payload=b"fixture"):
    """Patch equal-width local/central names after zipfile normalizes inputs."""
    encoded = name.encode("utf-8")
    placeholder = b"x" * len(encoded)
    data = bytearray(zip_bytes({placeholder.decode("ascii"): payload}))
    local = data.index(b"PK\x03\x04")
    central = data.index(b"PK\x01\x02")
    for header, length_offset, name_offset in ((local, 26, 30), (central, 28, 46)):
        length = struct.unpack_from("<H", data, header + length_offset)[0]
        start = header + name_offset
        if length != len(encoded) or data[start:start + length] != placeholder:
            raise AssertionError("Fixture ZIP filename fields do not match the placeholder")
        data[start:start + length] = encoded
    return bytes(data)


@contextmanager
def windows_fixture_modes():
    """Supply explicit POSIX fixture metadata on Windows, not a production bypass."""
    if os.name != "nt":
        yield
        return
    original = ci.require_native_mode
    # Windows stat has no Unix executable bit for .so; test the real mode checker
    # with the fixture's declared mode. Separate integer-mode negatives stay real.
    with patch.object(ci, "require_native_mode", side_effect=lambda mode, kind:
                      original(stat.S_IFREG | (0o755 if kind == "pie" else 0o644), kind)):
        yield


class ToolchainPackageTests(unittest.TestCase):
    def fixture(self, root, *, commands=False):
        caps = capabilities(commands=commands)
        meta = metadata(caps)
        manifest = {"schema": 1, "platform": "android", "packageName": ci.APPLICATION_ID,
                    "languages": ["lua"], "toolchainVersion": "1.0.0", "capabilities": caps,
                    "actions": ["compile", "run"],
                    "commands": {name: row["file"] for name, row in caps["platforms"]["android"]["commands"].items()},
                    "driver": {"file": ci.DRIVER, "kind": "pie"}, "nativeFiles": [],
                    "assets": {"version": "lua-5.4.8", "archives": [], "files": [], "links": []},
                    "limits": {key: high for key, (_, high) in ci.LIMITS.items()}}
        entries = {"AndroidManifest.xml": axml(xml_manifest(meta)),
                   ci.CAPABILITIES_MEMBER: ci.canonical_json(caps)}
        products, native_dir = {}, root / "jniLibs"
        for abi in ci.ABIS:
            natives = {ci.DRIVER: ("pie", elf(abi)),
                       ci.RUNTIME: ("shared", elf(abi, kind="shared", needed=("libc.so", "libm.so", "libdl.so")))}
            if commands:
                natives["libqfli_lua_command.so"] = ("pie", elf(abi))
            for name, (kind, data) in natives.items():
                path = f"lib/{abi}/{name}"
                entries[path] = data
                manifest["nativeFiles"].append({"file": name, "abi": abi, "kind": kind,
                                                 "size": len(data), "sha256": digest(data)})
                staging = native_dir / abi / name
                staging.parent.mkdir(parents=True, exist_ok=True)
                staging.write_bytes(data)
                staging.chmod(0o755 if kind == "pie" else 0o644)
            product = root / f"product-{abi}.apk"
            product.write_bytes(zip_bytes({"AndroidManifest.xml": axml(xml_manifest(package=ci.PRODUCT_ID)),
                                           f"lib/{abi}/{ci.RUNTIME}": entries[f"lib/{abi}/{ci.RUNTIME}"]}))
            products[abi] = product
        entries[ci.MANIFEST_MEMBER] = ci.canonical_json(manifest)
        apk = root / "qfli-toolchain-script-1.0.0-android-arm64-x64.apk"
        apk.write_bytes(zip_bytes(entries))
        return {"apk": apk, "entries": entries, "caps": caps, "manifest": manifest,
                "metadata": meta, "native_dir": native_dir, "products": products}

    def inspect(self, fixture):
        with windows_fixture_modes():
            return ci.inspect_apk(fixture["apk"], capabilities=ci.canonical_json(fixture["caps"]),
                                  merged_xml=ET.tostring(xml_manifest(fixture["metadata"])),
                                  version="1.0.0", long_version_code="1", products=fixture["products"],
                                  native_dir=fixture["native_dir"])

    def repack(self, fixture):
        fixture["entries"][ci.MANIFEST_MEMBER] = ci.canonical_json(fixture["manifest"])
        fixture["apk"].write_bytes(zip_bytes(fixture["entries"]))

    def test_two_abi_package_round_trip_is_static_only_and_inputs_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            fixture = self.fixture(root)
            before = {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}
            with patch.object(ci.subprocess, "run") as execute:
                report = self.inspect(fixture)
            execute.assert_not_called()
            self.assertEqual(report["verification"], "static_package_checks_passed")
            self.assertEqual(report["abis"], list(ci.ABIS))
            self.assertEqual(report["declared_actions"], ["compile", "run"])
            self.assertEqual(report["declared_commands"], [])
            self.assertEqual(len(report["runtime_equality"]), 2)
            self.assertEqual(report["signing"], "not_verified")
            for field in ("next_uid_execution", "action_execution", "installed_modes"):
                self.assertEqual(report[field], "not_run")
            self.assertIn("not_verified", report["source_run_attempt_authentication"])
            self.assertEqual(before, {path.relative_to(root): path.read_bytes()
                                      for path in root.rglob("*") if path.is_file()})

    def test_release_version_matches_isolated_gradle_grammar_and_android_bound(self):
        valid = (
            "0+1", "01+1", "1.2.3+42", "1.2.3-rc+1", "1.2.3-rc.1+2100000000",
            "1" + "a" * 63 + "+9",
        )
        invalid = (
            "", "version: 1.2.3+1", "1+0", "1+01", "1+2100000001",
            "1+999999999999999999999999999999", "1.2.3+1 # comment",
            "1.2.3+1 \t", "1.2.3-rc+1\nversion: 2+2", "1+1\nversion: 2+2",
            "version: 1+1\nversion: 2+2", "1.2.3+1\nversion: +2",
            "1.2.3+1\rversion: 2+2",
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pubspec.yaml"
            for value in valid:
                path.write_text("name: sample\nversion: " + value + "\n", encoding="utf-8")
                name, build = value.split("+", 1)
                with self.subTest(value=value):
                    self.assertEqual(ci.release_version(path), {"name": name, "build": build})
            for value in invalid:
                path.write_text("name: sample\nversion: " + value + "\n", encoding="utf-8")
                with self.subTest(value=value), self.assertRaises(ci.PackageError):
                    ci.release_version(path)
            for source in ("version: 1+1\nversion: 2+2\n",
                           "version: 1+1\nversion : 2+2\n",
                           "version: 1+1\nversion\t: 2+2\n",
                           "name: sample\n  version: 1+1\n",
                           "version: 1" + "a" * 64 + "+1\n"):
                path.write_text(source, encoding="utf-8")
                with self.subTest(source=source), self.assertRaises(ci.PackageError):
                    ci.release_version(path)
            path.write_bytes(b"version: 1+1\xff")
            with self.assertRaises(ci.PackageError):
                ci.release_version(path)

    def test_elf_valid_pie_and_shared_are_distinct_for_each_abi(self):
        for abi in ci.ABIS:
            with self.subTest(abi=abi):
                actual = ci.inspect_elf(elf(abi), abi, "pie")
                self.assertEqual(actual["machine"], ci.MACHINES[abi])
                self.assertEqual(actual["interpreter"], "/system/bin/linker64")
                self.assertEqual(actual["load_alignments"], [16384])
                shared = elf(abi, kind="shared", needed=("libc.so",))
                self.assertEqual(ci.inspect_elf(shared, abi, "shared")["entry"], 0)
                with self.assertRaises(ci.PackageError):
                    ci.inspect_elf(shared, abi, "pie")
                for kind in ("shared", "data"):
                    with self.assertRaises(ci.PackageError):
                        ci.inspect_elf(elf(abi), abi, kind)

    def test_elf_rejects_header_entry_interpreter_pie_alignment_textrels_and_search_paths(self):
        cases = {
            "truncated": b"\x7fELF",
            "wrong-machine": elf("arm64-v8a"),
            "zero-entry": elf(entry=0),
            "entry-outside-file": elf(entry=4096),
            "non-executable-load": elf(flags=4),
            "writable-executable-load": elf(flags=7),
            "host-interpreter": elf(interpreter=b"/lib64/ld-linux-x86-64.so.2\0"),
            "missing-interpreter-nul": elf(interpreter=b"/system/bin/linker64"),
            "four-k": elf(alignment=4096),
            "non-power-of-two": elf(alignment=24576),
            "dt-textrel": elf(extra=((22, 0),)),
            "df-textrel": elf(extra=((30, 4),)),
            "dt-rpath-origin": elf(rpath="$ORIGIN"),
            "dt-runpath-origin": elf(runpath="$ORIGIN"),
            "dt-rpath-empty": elf(rpath=""),
            "dt-runpath-empty": elf(runpath=""),
            "dt-rpath-absolute": elf(rpath="/system/lib64"),
            "dt-runpath-relative": elf(runpath="lib"),
            "duplicate-dynamic": elf(extra=((5, 1024),)),
            "duplicate-needed": elf(needed=("libc.so", "libc.so")),
            "slash-needed": elf(needed=("../libc.so",)),
        }
        no_pie = bytearray(elf())
        # DT_FLAGS_1 follows two NEEDED entries, STRTAB and STRSZ.
        struct.pack_into("<Q", no_pie, 512 + 4 * 16 + 8, 0)
        cases["missing-pie-flag"] = bytes(no_pie)
        misaligned = bytearray(elf())
        struct.pack_into("<Q", misaligned, 64 + 16, 1)  # PT_LOAD vaddr
        cases["offset-address-incongruent"] = bytes(misaligned)
        outside = bytearray(elf())
        struct.pack_into("<Q", outside, 32, len(outside) - 1)
        cases["program-table-outside-file"] = bytes(outside)
        for label, data in cases.items():
            with self.subTest(case=label), self.assertRaises(ci.PackageError):
                ci.inspect_elf(data, "x86_64", "pie")

    def test_elf_dynamic_memory_must_cover_file_bytes_and_fit_its_load(self):
        for abi in ci.ABIS:
            for kind in ("pie", "shared"):
                original = elf(abi, kind=kind)
                # Fixture PT_DYNAMIC starts at 120: p_filesz at +32, p_memsz at +40.
                file_size = struct.unpack_from("<Q", original, 120 + 32)[0]
                load_remaining = len(original) - 512  # Dynamic vaddr is 512 in LOAD 0.
                for label, memory in (("zero", 0), ("truncated-before-tags", 32),
                                      ("outside-load", load_remaining + 1)):
                    data = bytearray(original)
                    struct.pack_into("<Q", data, 120 + 40, memory)
                    with self.subTest(abi=abi, kind=kind, case=label), \
                            self.assertRaisesRegex(ci.PackageError, "PT_DYNAMIC extent"):
                        ci.inspect_elf(bytes(data), abi, kind)
                # Memory may exceed p_filesz, up to the containing LOAD's end.
                for memory in (file_size, load_remaining):
                    data = bytearray(original)
                    struct.pack_into("<Q", data, 120 + 40, memory)
                    with self.subTest(abi=abi, kind=kind, valid_memory=memory):
                        self.assertEqual(ci.inspect_elf(bytes(data), abi, kind)["kind"], kind)

    def test_elf_checks_every_load_segment_not_only_the_first(self):
        data = bytearray(elf())
        struct.pack_into("<H", data, 56, 4)
        struct.pack_into("<IIQQQQQQ", data, 232, 1, 4, 1536, 0x10600, 0, 256, 256, 4096)
        with self.assertRaisesRegex(ci.PackageError, "16 KiB"):
            ci.inspect_elf(bytes(data), "x86_64", "pie")

    def test_package_gate_rejects_origin_rpath_and_runpath_after_rehash(self):
        for keyword, options in (("rpath", {"rpath": "$ORIGIN"}),
                                 ("runpath", {"runpath": "$ORIGIN"})):
            with self.subTest(keyword=keyword), tempfile.TemporaryDirectory() as directory:
                fixture = self.fixture(Path(directory).resolve())
                data = elf(**options)
                path = f"lib/x86_64/{ci.DRIVER}"
                fixture["entries"][path] = data
                row = next(row for row in fixture["manifest"]["nativeFiles"]
                           if row["abi"] == "x86_64" and row["file"] == ci.DRIVER)
                row.update(size=len(data), sha256=digest(data))
                (fixture["native_dir"] / "x86_64" / ci.DRIVER).write_bytes(data)
                self.repack(fixture)
                with self.assertRaisesRegex(ci.PackageError, "DT_RPATH/DT_RUNPATH"):
                    self.inspect(fixture)

    def test_dependency_closure_cannot_cross_abi_or_use_pie_data_or_system_shadows(self):
        pie = {"kind": "pie", "dependencies": [ci.RUNTIME], "soname": None}
        shared = {"kind": "shared", "dependencies": ["libc.so"], "soname": ci.RUNTIME}
        ci.check_dependency_closure({("x86_64", ci.DRIVER): pie, ("x86_64", ci.RUNTIME): shared})
        bad = [
            {("x86_64", ci.DRIVER): pie},
            {("x86_64", ci.DRIVER): pie, ("arm64-v8a", ci.RUNTIME): shared},
            {("x86_64", ci.DRIVER): pie, ("x86_64", ci.RUNTIME): {**shared, "kind": "pie"}},
            {("x86_64", ci.DRIVER): pie, ("x86_64", ci.RUNTIME): {**shared, "kind": "data"}},
            {("x86_64", "libc.so"): shared},
            {("x86_64", ci.RUNTIME): {**shared, "soname": "libother.so"}},
        ]
        for native in bad:
            with self.subTest(native=native), self.assertRaises(ci.PackageError):
                ci.check_dependency_closure(native)

    def test_frozen_capability_rejects_unknowns_wrong_types_and_script_inference(self):
        for transform in (
            lambda value: value.update(extra=True),
            lambda value: value.update(schema=True),
            lambda value: value.update(revision=0),
            lambda value: value["languages"].append("javascript"),
            lambda value: value["platforms"].update(windows={}),
            lambda value: value["platforms"]["android"].update(delivery="final"),
            lambda value: value["platforms"]["android"].update(nestedPath="false"),
            lambda value: value["platforms"]["android"].update(nestedPath=True),
            lambda value: value["platforms"]["android"]["actions"][0].update(queryModes=[]),
            lambda value: value["platforms"]["android"]["actions"][0].update(mode="diagnostics"),
            lambda value: value["platforms"]["android"]["actions"][0].update(outputs=[]),
            lambda value: value["platforms"]["android"]["actions"][1].update(action="analyze"),
            lambda value: value["platforms"]["android"]["actions"][1].update(stdinPolicy="request-only"),
            lambda value: value["platforms"]["ohos"].update(commands={"lua": {"file": ci.RUNTIME, "kind": "shared"}}),
        ):
            value = capabilities()
            transform(value)
            with self.subTest(value=value), self.assertRaises(ci.PackageError):
                ci.capability_document(ci.canonical_json(value))
        for suffix in (".js", ".mjs", ".ts", ".sh"):
            value = capabilities()
            value["platforms"]["android"]["actions"][1]["acceptedExtensions"].append(suffix)
            with self.subTest(suffix=suffix), self.assertRaises(ci.PackageError):
                ci.capability_document(ci.canonical_json(value))

    def test_capability_canonical_source_keeps_both_platform_profiles(self):
        value = capabilities(ohos=True)
        pretty = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
        self.assertEqual(ci.capability_document(pretty), value)
        self.assertEqual(ci.canonical_json(ci.capability_document(pretty)), ci.canonical_json(value))
        # Static validity is not an assertion that OHOS or either action ran.

    def test_shared_normative_canonical_vectors(self):
        path = Path(__file__).resolve().parents[1] / "toolchain/capability-canonical-vectors.json"
        vectors = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(vectors["fixture"], "qfli-capability-canonical-strings/1")
        self.assertEqual(len(vectors["valid"]), 4)
        self.assertEqual(len(vectors["reject"]), 7)
        for vector in vectors["valid"]:
            with self.subTest(vector=vector["id"]):
                value = ci.strict_json(vector["inputJson"].encode("utf-8"),
                                       maximum=16384, label=vector["id"])
                actual = ci.canonical_json(value)
                self.assertEqual(actual, vector["canonical"].encode("utf-8"))
                self.assertEqual(len(actual), vector["byteLength"])
                self.assertEqual(actual.hex(), vector["utf8Hex"])
                self.assertEqual(digest(actual), vector["sha256"])
                self.assertEqual(ci.canonical_json(ci.strict_json(actual, maximum=16384,
                                                                 label=vector["id"])), actual)
        for vector in vectors["reject"]:
            with self.subTest(vector=vector["id"]), self.assertRaises(ci.PackageError):
                ci.strict_json(vector["inputJson"].encode("utf-8"), maximum=16384,
                               label=vector["id"])

    def test_query_modes_are_required_unique_and_query_only_without_enabling_query_for_lua(self):
        for modes in (["statement"], ["script"], ["statement", "script"], ["script", "statement"]):
            with self.subTest(modes=modes):
                self.assertEqual(ci.query_modes("query", {"queryModes": modes}), modes)
        for action in ({}, {"queryModes": []}, {"queryModes": None}, {"queryModes": "statement"},
                       {"queryModes": ["statement", "statement"]}, {"queryModes": ["other"]},
                       {"queryModes": [1]}, {"queryModes": ["statement", "script", "statement"]}):
            with self.subTest(action=action), self.assertRaises(ci.PackageError):
                ci.query_modes("query", action)
        for name in ("run", "compile", "analyze", "format", "test", "debug"):
            for modes in ([], ["statement"]):
                with self.subTest(action=name, modes=modes), self.assertRaises(ci.PackageError):
                    ci.query_modes(name, {"queryModes": modes})
        for name in ("run", "compile", "query"):
            value = capabilities()
            action = value["platforms"]["android"]["actions"][0]
            action.update(action=name, queryModes=["statement"])
            with self.subTest(action=name), self.assertRaises(ci.PackageError):
                ci.capability_document(ci.canonical_json(value))

    def test_json_rejects_duplicate_float_exponent_negative_zero_bom_nul_and_bad_unicode(self):
        for data in (b'{"x":1,"x":2}', b'{"x":1.0}', b'{"x":1e0}', b'{"x":-0}',
                     b'{"x":NaN}', b'\xef\xbb\xbf{}', b'{"x":"\\u0000"}',
                     b'{"x":"\\ud800"}', b'{"x":"\xff"}', b'[' * 80 + b']' * 80):
            with self.subTest(data=data), self.assertRaises(ci.PackageError):
                ci.strict_json(data, maximum=16384, label="fixture")

    def test_binary_axml_utf8_and_utf16_match_merged_xml_and_preserve_unicode(self):
        meta = metadata(capabilities())
        meta["assetsVersion"] = "lua-5.4.8"
        for utf8 in (True, False):
            with self.subTest(utf8=utf8):
                root = xml_manifest(meta)
                result = ci.manifest_summary(ci.binary_manifest(axml(root, utf8=utf8)), pure=True)
                self.assertEqual(result, ci.merged_manifest(ET.tostring(root)))
                # String-valued ordinary product metadata may be native booleans;
                # only the seven toolchain metadata values require TYPE_STRING.
                ordinary = xml_manifest(package=ci.PRODUCT_ID)
                app = ordinary.find("application")
                ET.SubElement(app, "meta-data", {"{" + ci.ANDROID_NS + "}name": "ordinary.product.flag",
                                                "{" + ci.ANDROID_NS + "}value": "true"})
                encoded = axml(ordinary, utf8=utf8)
                # This remains an ordinary product manifest; decoded identity
                # does not imply pure-module acceptance.
                decoded = ci.binary_manifest(encoded)
                self.assertEqual(decoded.find("application/meta-data").get("{" + ci.ANDROID_NS + "}value"), "true")
                self.assertEqual(ci.manifest_summary(decoded, pure=False)["applicationId"], ci.PRODUCT_ID)
        root = xml_manifest(meta)
        root.set("platformBuildVersionName", "版本😀")
        self.assertEqual(ci.binary_manifest(axml(root)).get("platformBuildVersionName"), "版本😀")

    def test_binary_axml_rejects_resource_identity_truncation_and_typed_metadata_spoofs(self):
        base = axml(xml_manifest(metadata(capabilities())))
        pool_size = struct.unpack_from("<I", base, 12)[0]
        resources_offset = 8 + pool_size
        corrupted_id = bytearray(base)
        for offset in range(resources_offset + 8,
                            resources_offset + struct.unpack_from("<I", base, resources_offset + 4)[0], 4):
            if struct.unpack_from("<I", base, offset)[0] == ci.ANDROID_ATTRIBUTE_IDS["value"]:
                struct.pack_into("<I", corrupted_id, offset, 0)
                break
        wrong_type = bytearray(base)
        position = 8
        changed = False
        while position < len(wrong_type):
            tag, _, size = struct.unpack_from("<HHI", wrong_type, position)
            if tag == 0x102:
                count = struct.unpack_from("<H", wrong_type, position + 28)[0]
                for index in range(count):
                    offset = position + 36 + 20 * index
                    # The resource map identifies android:value, independently of its string index.
                    key = struct.unpack_from("<I", wrong_type, offset + 4)[0]
                    rid = struct.unpack_from("<I", wrong_type, resources_offset + 8 + key * 4)[0]
                    if rid == ci.ANDROID_ATTRIBUTE_IDS["value"]:
                        wrong_type[offset + 15] = 0x12
                        struct.pack_into("<I", wrong_type, offset + 16, 1)
                        changed = True
                        break
            if changed:
                break
            position += size
        self.assertTrue(changed)
        for data in (base[:-1], bytes(corrupted_id), bytes(wrong_type), b"<manifest/>"):
            with self.subTest(size=len(data)), self.assertRaises(ci.PackageError):
                ci.manifest_summary(ci.binary_manifest(data), pure=True)

    def test_manifest_permissions_components_metadata_and_code_flags_fail(self):
        for change in ("permission", "activity", "service", "receiver", "provider", "hasCode",
                       "extraction", "metadata-missing", "metadata-duplicate", "resource-value"):
            root = xml_manifest(metadata(capabilities()))
            app = root.find("application")
            if change == "permission":
                ET.SubElement(root, "uses-permission", {"{" + ci.ANDROID_NS + "}name": "android.permission.INTERNET"})
            elif change in {"activity", "service", "receiver", "provider"}:
                ET.SubElement(app, change)
            elif change == "hasCode":
                app.set("{" + ci.ANDROID_NS + "}hasCode", "true")
            elif change == "extraction":
                app.set("{" + ci.ANDROID_NS + "}extractNativeLibs", "false")
            elif change == "metadata-missing":
                app.remove(app[0])
            elif change == "metadata-duplicate":
                app.append(copy.deepcopy(app[0]))
            else:
                app[0].set("{" + ci.ANDROID_NS + "}resource", "@string/untrusted")
            with self.subTest(change=change), self.assertRaises(ci.PackageError):
                ci.merged_manifest(ET.tostring(root))
        with self.assertRaises(ci.PackageError):
            ci.merged_manifest(b'<!DOCTYPE manifest [<!ENTITY x "secret">]><manifest/>')

    def test_checked_zip_rejects_paths_duplicates_links_modes_prefixes_and_crc(self):
        for name in ("../escape", "/absolute", "C:/drive", r"C:\drive", r"a\b",
                     "a//b", "a/./b", "a\nb"):
            data = zip_bytes_with_raw_name(name)
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                members = archive.infolist()
                self.assertEqual(len(members), 1)
                self.assertEqual(members[0].orig_filename, name)
            with self.subTest(name=name), self.assertRaises(ci.PackageError):
                with ci.CheckedZip(io.BytesIO(data)):
                    pass
        for mode in (stat.S_IFLNK | 0o777, stat.S_IFIFO | 0o600, stat.S_IFREG | 0o4755):
            info = zipfile.ZipInfo("entry")
            info.create_system, info.external_attr = 3, mode << 16
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as archive:
                archive.writestr(info, b"fixture")
            with self.subTest(mode=mode), self.assertRaises(ci.PackageError):
                with ci.CheckedZip(io.BytesIO(data.getvalue())):
                    pass
        for entries in (("same", "same"), ("a", "a/b")):
            data = io.BytesIO()
            with warnings.catch_warnings(), zipfile.ZipFile(data, "w") as archive:
                warnings.simplefilter("ignore", UserWarning)
                for name in entries:
                    archive.writestr(name, b"fixture")
            with self.subTest(entries=entries), self.assertRaises(ci.PackageError):
                with ci.CheckedZip(io.BytesIO(data.getvalue())):
                    pass
        data = bytearray(zip_bytes({"crc": b"fixture payload"}))
        # Central CRC mismatch must be observed while streaming the actual bytes.
        central = data.index(b"PK\x01\x02")
        struct.pack_into("<I", data, central + 16, 0)
        with self.assertRaises(zipfile.BadZipFile):
            with ci.CheckedZip(io.BytesIO(data)) as archive:
                archive.inventory()
        data = zip_bytes({"nulXname": b"fixture"}).replace(b"nulXname", b"nul\0name")
        with self.assertRaisesRegex(ci.PackageError, "ambiguous"):
            with ci.CheckedZip(io.BytesIO(data)):
                pass

    def test_apk_rejects_missing_extra_and_wrong_abi_inventory(self):
        for change in ("missing-driver", "extra-arm32", "inventory-omission", "duplicate-native",
                       "bad-size", "bad-hash", "bool-size", "unknown-field", "shared-driver"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                fixture = self.fixture(Path(directory).resolve())
                rows = fixture["manifest"]["nativeFiles"]
                if change == "missing-driver":
                    del fixture["entries"][f"lib/x86_64/{ci.DRIVER}"]
                elif change == "extra-arm32":
                    fixture["entries"][f"lib/armeabi-v7a/{ci.DRIVER}"] = elf()
                elif change == "inventory-omission":
                    rows.pop()
                elif change == "duplicate-native":
                    rows.append(copy.deepcopy(rows[0]))
                elif change == "bad-size":
                    rows[0]["size"] += 1
                elif change == "bad-hash":
                    rows[0]["sha256"] = "0" * 64
                elif change == "bool-size":
                    rows[0]["size"] = True
                elif change == "unknown-field":
                    rows[0]["verified"] = True
                else:
                    rows[0]["kind"] = "shared"
                self.repack(fixture)
                with self.assertRaises(ci.PackageError):
                    self.inspect(fixture)

    def test_apk_actual_lib_set_must_equal_the_exact_declared_inventory(self):
        for path, data in (("lib/x86_64/libextra.so", elf(kind="shared")),
                           (f"lib/armeabi-v7a/{ci.DRIVER}", elf()),
                           ("lib/x86_64/unlisted.dat", b"not an ELF"),
                           (f"lib/x86_64/nested/{ci.RUNTIME}", elf(kind="shared"))):
            with self.subTest(path=path), tempfile.TemporaryDirectory() as directory:
                fixture = self.fixture(Path(directory).resolve())
                fixture["entries"][path] = data
                self.repack(fixture)
                with self.assertRaisesRegex(ci.PackageError, r"APK lib/\* inventory"):
                    self.inspect(fixture)

    def test_rehashed_shared_library_cannot_be_an_executable_or_extra_dependency(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            driver_path = f"lib/x86_64/{ci.DRIVER}"
            driver = elf(needed=("libc.so", ci.RUNTIME, "libqfli_extra.so"))
            fixture["entries"][driver_path] = driver
            driver_row = next(row for row in fixture["manifest"]["nativeFiles"]
                              if row["file"] == ci.DRIVER and row["abi"] == "x86_64")
            driver_row.update(size=len(driver), sha256=digest(driver))
            (fixture["native_dir"] / "x86_64" / ci.DRIVER).write_bytes(driver)

            extra = elf("x86_64", kind="shared", needed=("libc.so",))
            extra_path = "lib/x86_64/libqfli_extra.so"
            fixture["entries"][extra_path] = extra
            fixture["manifest"]["nativeFiles"].append({
                "file": "libqfli_extra.so", "abi": "x86_64", "kind": "shared",
                "size": len(extra), "sha256": digest(extra),
            })
            staged = fixture["native_dir"] / "x86_64" / "libqfli_extra.so"
            staged.write_bytes(extra)
            staged.chmod(0o644)
            self.repack(fixture)
            with self.assertRaisesRegex(ci.PackageError, "exactly driver plus shared runtime"):
                self.inspect(fixture)

    def test_rehashed_shared_library_cannot_substitute_for_driver(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            name = ci.DRIVER
            row = next(row for row in fixture["manifest"]["nativeFiles"]
                       if row["file"] == name and row["abi"] == "x86_64")
            data = elf("x86_64", kind="shared", needed=("libc.so",))
            fixture["entries"][f"lib/x86_64/{name}"] = data
            row.update(size=len(data), sha256=digest(data))
            (fixture["native_dir"] / "x86_64" / name).write_bytes(data)
            self.repack(fixture)
            with self.assertRaisesRegex(ci.PackageError, "Android PIE"):
                self.inspect(fixture)

    def test_package_rejects_lua_command_aliases_and_nested_path(self):
        for nested in (False, True):
            with self.subTest(nested=nested), tempfile.TemporaryDirectory() as directory:
                fixture = self.fixture(Path(directory).resolve())
                profile = fixture["caps"]["platforms"]["android"]
                profile["commands"] = {"lua": {"file": "libqfli_lua_command.so", "kind": "pie"}}
                profile["actions"][1]["commands"] = ["lua"]
                profile["nestedPath"] = nested
                fixture["metadata"] = metadata(fixture["caps"])
                fixture["manifest"]["capabilities"] = fixture["caps"]
                fixture["manifest"]["commands"] = {"lua": "libqfli_lua_command.so"}
                fixture["entries"][ci.CAPABILITIES_MEMBER] = ci.canonical_json(fixture["caps"])
                fixture["entries"]["AndroidManifest.xml"] = axml(xml_manifest(fixture["metadata"]))
                self.repack(fixture)
                with self.assertRaisesRegex(ci.PackageError, "cannot advertise command aliases"):
                    self.inspect(fixture)

    def test_final_runtime_equality_is_bytes_not_a_version_or_rehashed_claim(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            name = f"lib/x86_64/{ci.RUNTIME}"
            data = bytearray(fixture["entries"][name])
            data[-1] ^= 1  # Outside parsed structural fields; still different final bytes.
            fixture["entries"][name] = bytes(data)
            row = next(row for row in fixture["manifest"]["nativeFiles"]
                       if row["abi"] == "x86_64" and row["file"] == ci.RUNTIME)
            row["sha256"] = digest(data)
            (fixture["native_dir"] / "x86_64" / ci.RUNTIME).write_bytes(data)
            self.repack(fixture)
            with self.assertRaisesRegex(ci.PackageError, "same-ABI Lua runtime bytes differ"):
                self.inspect(fixture)
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            fixture["products"]["x86_64"] = fixture["products"]["arm64-v8a"]
            with self.assertRaisesRegex(ci.PackageError, "expected split ABI"):
                self.inspect(fixture)

    def test_packaging_cannot_restrip_or_replace_the_staged_native_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            path = fixture["native_dir"] / "x86_64" / ci.DRIVER
            path.write_bytes(path.read_bytes() + b"changed")
            with self.assertRaisesRegex(ci.PackageError, "staging bytes differ"):
                self.inspect(fixture)
        for mode in (stat.S_IFREG | 0o644, stat.S_IFREG | 0o4755,
                     stat.S_IFREG | 0o777, stat.S_IFLNK | 0o755):
            with self.subTest(mode=mode), self.assertRaises(ci.PackageError):
                ci.require_native_mode(mode, "pie")
        ci.require_native_mode(stat.S_IFREG | 0o755, "pie")
        ci.require_native_mode(stat.S_IFREG | 0o644, "shared")

    def test_native_source_link_escape_is_refused_without_opening_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            path = root / "target"
            path.write_bytes(b"fixture")
            link = root / "link"
            try:
                link.symlink_to(path)
            except (OSError, NotImplementedError) as error:
                self.skipTest(f"Source-link fixture unavailable on this host: {error}")
            with self.assertRaisesRegex(ci.PackageError, "link/reparse"):
                ci.regular_file(link)

    def test_metadata_capability_limits_and_extra_payloads_fail_whole_package(self):
        for change in ("actions", "capability-bytes", "capability-profile", "limits", "dex",
                       "flutter", "hidden-elf", "unlisted-asset", "unsafe-version"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                fixture = self.fixture(Path(directory).resolve())
                if change == "actions":
                    fixture["manifest"]["actions"] = ["run"]
                elif change == "capability-bytes":
                    fixture["entries"][ci.CAPABILITIES_MEMBER] += b"\n"
                elif change == "capability-profile":
                    fixture["manifest"]["capabilities"]["platforms"]["ohos"]["presentation"] = "caller"
                elif change == "limits":
                    fixture["manifest"]["limits"]["stdinBytes"] = 1048577
                elif change == "dex":
                    fixture["entries"]["classes.dex"] = b"dex\n"
                elif change == "flutter":
                    fixture["entries"]["lib/x86_64/libflutter.so"] = elf(kind="shared")
                elif change == "hidden-elf":
                    fixture["entries"]["res/raw/hidden"] = elf()
                elif change == "unlisted-asset":
                    fixture["entries"][ci.ASSET_ROOT + "unlisted"] = b"data"
                else:
                    fixture["manifest"]["toolchainVersion"] = "版本"
                self.repack(fixture)
                with self.assertRaises(ci.PackageError):
                    self.inspect(fixture)

    def add_asset(self, fixture, path, data, *, abi="common"):
        asset = "qfli-toolchain/data/" + path.replace("/", "_")
        fixture["entries"]["assets/" + asset] = data
        fixture["manifest"]["assets"]["files"].append({"path": path, "abi": abi,
            "size": len(data), "sha256": digest(data), "source": {"assetPath": asset}})

    def test_assets_hashes_quotas_layouts_and_elf_data_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            self.add_asset(fixture, "licenses/lua.txt", "Lua 许可😀\r\n".encode())
            self.repack(fixture)
            report = self.inspect(fixture)
            self.assertEqual(report["assets"]["selected_layouts"]["x86_64"]["files_and_links"], 1)
        for change in ("elf", "hash", "bytes-quota", "count-quota", "prefix", "abi-collision", "link-collision"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                fixture = self.fixture(Path(directory).resolve())
                self.add_asset(fixture, "data", elf() if change == "elf" else b"data")
                if change == "hash":
                    fixture["manifest"]["assets"]["files"][0]["sha256"] = "0" * 64
                elif change == "bytes-quota":
                    fixture["manifest"]["limits"]["assetBytes"] = 0
                elif change == "count-quota":
                    fixture["manifest"]["limits"]["assetFiles"] = 0
                elif change == "prefix":
                    self.add_asset(fixture, "data/child", b"child")
                elif change == "abi-collision":
                    row = copy.deepcopy(fixture["manifest"]["assets"]["files"][0])
                    row.update(abi="x86_64", source={"assetPath": "qfli-toolchain/data/other"})
                    fixture["manifest"]["assets"]["files"].append(row)
                    fixture["entries"]["assets/qfli-toolchain/data/other"] = b"data"
                elif change == "link-collision":
                    fixture["manifest"]["assets"]["links"].append({"path": "data", "abi": "x86_64", "nativeFile": ci.RUNTIME})
                self.repack(fixture)
                with self.assertRaises(ci.PackageError):
                    self.inspect(fixture)

    def test_declared_asset_zip_requires_exact_regular_entry_inventory(self):
        for change in ("valid", "extra-entry", "elf-entry", "traversal-entry", "wrong-archive-hash"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                fixture = self.fixture(Path(directory).resolve())
                payload = elf() if change == "elf-entry" else b"Lua documentation"
                entries = {"doc/lua.txt": payload}
                if change == "extra-entry":
                    entries["doc/unlisted.txt"] = b"extra"
                if change == "traversal-entry":
                    entries["../escape"] = b"escape"
                data = zip_bytes(entries)
                fixture["entries"]["assets/qfli-toolchain/data/lua.zip"] = data
                assets = fixture["manifest"]["assets"]
                assets["archives"] = [{"id": "lua-data", "assetPath": "qfli-toolchain/data/lua.zip",
                                       "abi": "common", "size": len(data),
                                       "sha256": "0" * 64 if change == "wrong-archive-hash" else digest(data)}]
                assets["files"] = [{"path": "doc/lua.txt", "abi": "common", "size": len(payload),
                                    "sha256": digest(payload), "source": {"archive": "lua-data", "entry": "doc/lua.txt"}}]
                self.repack(fixture)
                if change == "valid":
                    self.assertEqual(self.inspect(fixture)["assets"]["selected_layouts"]["arm64-v8a"]["bytes"], len(payload))
                else:
                    with self.assertRaises(ci.PackageError):
                        self.inspect(fixture)

    def test_a45_engine_and_archive_ids_accept_every_visible_ascii_character(self):
        visible = "".join(chr(code) for code in range(0x21, 0x7F))
        self.assertEqual(len(visible), 94)
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            payload = b"Lua documentation"
            for character in visible:
                with self.subTest(character=character):
                    caps = capabilities()
                    for action in caps["platforms"]["android"]["actions"]:
                        action["engine"] = character
                    self.assertEqual(ci.capability_document(ci.canonical_json(caps)), caps)
                    asset_zip(fixture, character, {"doc/lua.txt": payload})
                    fixture["manifest"]["assets"]["files"] = archive_reference_rows([character])
                    self.repack(fixture)
                    self.assertEqual(self.inspect(fixture)["assets"]["selected_layouts"]["arm64-v8a"]["bytes"],
                                     len(payload))

    def test_a45_engine_and_archive_ids_enforce_decoded_bounds_and_character_range(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            payload = b"Lua documentation"
            for token in ("!" * 64, "a" * 64, '"' * 64, "\\" * 64, "lua-5.4.8", "../x", "..", "/", "\\",
                          ":", "C:x", "!~/:\\\"'"):
                with self.subTest(valid=token):
                    caps = capabilities()
                    for action in caps["platforms"]["android"]["actions"]:
                        action["engine"] = token
                    self.assertEqual(ci.capability_document(ci.canonical_json(caps)), caps)
                    asset_zip(fixture, token, {"doc/lua.txt": payload})
                    fixture["manifest"]["assets"]["files"] = archive_reference_rows([token])
                    self.repack(fixture)
                    self.assertEqual(self.inspect(fixture)["assets"]["selected_layouts"]["x86_64"]["bytes"],
                                     len(payload))
            invalid = ("", " ", "a" * 65, "!" * 65, '"' * 65, "\\" * 65,
                       "".join(chr(code) for code in range(0x21, 0x7F)),
                       "a b", " a", "a ", "a\x00", "a\n", "\x7f", "a\x7fb", "\x80", "é", "中", "😀",
                       "lua-5.4.8é", None, 1, True, ["a"], {"a": 1}) + tuple(chr(code) for code in range(32))
            for token in invalid:
                caps = capabilities()
                caps["platforms"]["android"]["actions"][0]["engine"] = token
                diagnostic = ("Invalid capability document size or NUL"
                              if type(token) is str and "\x00" in token else "Invalid action engine")
                with self.subTest(engine=token), self.assertRaisesRegex(ci.PackageError, "^" + diagnostic + "$"):
                    ci.capability_document(json.dumps(caps).encode("utf-8"))
            asset_zip(fixture, "lua-data", {"doc/lua.txt": payload})
            fixture["manifest"]["assets"]["files"] = archive_reference_rows(["lua-data"])
            self.repack(fixture)
            # Target decoded asset guards directly, including NUL, without an earlier JSON rejection.
            with ci.CheckedZip(fixture["apk"]) as package:
                for token in invalid:
                    for field, diagnostic in (("id", "Invalid/duplicate asset archive"),
                                              ("reference", "Unknown asset archive")):
                        manifest = copy.deepcopy(fixture["manifest"])
                        if field == "id":
                            manifest["assets"]["archives"][0]["id"] = token
                        else:
                            manifest["assets"]["files"][0]["source"]["archive"] = token
                        with self.subTest(field=field, token=token), \
                                self.assertRaisesRegex(ci.PackageError, "^" + diagnostic + "$"):
                            ci.validate_assets(package, manifest)

    def test_a45_escaped_wire_decodes_to_the_same_identity_with_canonical_output(self):
        for canonical, wire in (("!", b"\\u0021"), ("/", b"\\/"), ("/", b"\\u002f")):
            with self.subTest(canonical=canonical, wire=wire):
                caps = capabilities()
                for action in caps["platforms"]["android"]["actions"]:
                    action["engine"] = canonical
                canonical_bytes = ci.canonical_json(caps)
                escaped = canonical_bytes.replace(b'"engine":' + ci.canonical_json(canonical),
                                                  b'"engine":"' + wire + b'"')
                self.assertNotEqual(escaped, canonical_bytes)
                self.assertEqual(ci.capability_document(escaped), caps)
                self.assertEqual(ci.canonical_json(ci.capability_document(escaped)), canonical_bytes)
        token = ("!~/:ab" + '"' + "\\") * 8
        self.assertEqual(len(token), 64)
        self.assertEqual(len(token + "!"), 65)
        for decoded in (token, token + "!"):
            caps = capabilities()
            for action in caps["platforms"]["android"]["actions"]:
                action["engine"] = decoded
            canonical_bytes = ci.canonical_json(caps)
            escaped_token = escaped_wire(decoded).encode("ascii")
            self.assertEqual(len(escaped_token), len(decoded) * 6)
            escaped = canonical_bytes.replace(b'"engine":' + ci.canonical_json(decoded),
                                              b'"engine":"' + escaped_token + b'"')
            self.assertNotEqual(escaped, canonical_bytes)
            for wire in (canonical_bytes, escaped):
                with self.subTest(engine_length=len(decoded), escaped=wire == escaped):
                    if len(decoded) == 64:
                        self.assertEqual(ci.capability_document(wire), caps)
                        self.assertEqual(ci.canonical_json(ci.capability_document(wire)), canonical_bytes)
                    else:
                        with self.assertRaisesRegex(ci.PackageError, "^Invalid action engine$"):
                            ci.capability_document(wire)
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            payload = b"Lua documentation"
            for decoded in (token, token + "!"):
                for field, key, diagnostic in (("id", b'"id":', "Invalid/duplicate asset archive"),
                                               ("reference", b'"archive":', "Unknown asset archive")):
                    asset_zip(fixture, decoded if field == "id" else token, {"doc/lua.txt": payload})
                    fixture["manifest"]["assets"]["files"] = archive_reference_rows(
                        [decoded if field == "reference" else token])
                    canonical_bytes = ci.canonical_json(fixture["manifest"])
                    escaped = canonical_bytes.replace(key + ci.canonical_json(decoded),
                                                      key + b'"' + escaped_wire(decoded).encode("ascii") + b'"')
                    self.assertNotEqual(escaped, canonical_bytes)
                    for wire in (canonical_bytes, escaped):
                        with self.subTest(field=field, length=len(decoded), escaped=wire == escaped):
                            fixture["entries"][ci.MANIFEST_MEMBER] = wire
                            fixture["apk"].write_bytes(zip_bytes(fixture["entries"]))
                            if len(decoded) == 64:
                                self.assertEqual(self.inspect(fixture)["assets"]["selected_layouts"]
                                                 ["x86_64"]["bytes"], len(payload))
                            else:
                                with self.assertRaisesRegex(ci.PackageError, "^" + diagnostic + "$"):
                                    self.inspect(fixture)

    def test_a45_archive_references_require_exact_case_sensitive_unique_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            payload = b"Lua documentation"
            asset_zip(fixture, "/", {"doc/lua.txt": payload})
            fixture["manifest"]["assets"]["files"] = archive_reference_rows(["/"])
            canonical_bytes = ci.canonical_json(fixture["manifest"])
            self.assertEqual(canonical_bytes.count(b'"archive":"/"'), 1)
            for spelling in (b"\\/", b"\\u002f"):
                with self.subTest(spelling=spelling):
                    escaped = canonical_bytes.replace(b'"archive":"/"', b'"archive":"' + spelling + b'"')
                    self.assertNotEqual(escaped, canonical_bytes)
                    fixture["entries"][ci.MANIFEST_MEMBER] = escaped
                    fixture["apk"].write_bytes(zip_bytes(fixture["entries"]))
                    self.assertEqual(self.inspect(fixture)["assets"]["selected_layouts"]["x86_64"]
                                     ["files_and_links"], 1)
            for label, archive_id, reference in (
                    ("prefix", "lua-data", "lua"), ("suffix", "lua-data", "lua-data2"),
                    ("case", "lua-data", "Lua-Data"), ("literal-backslash-u", "/", "\\u002f"),
                    ("percent", "/", "%2F"), ("unknown", "lua-data", "other"),
                    ("non-string", "lua-data", 1)):
                with self.subTest(case=label):
                    asset_zip(fixture, archive_id, {"doc/lua.txt": payload})
                    fixture["manifest"]["assets"]["files"] = archive_reference_rows([reference])
                    self.repack(fixture)
                    with self.assertRaisesRegex(ci.PackageError, "^Unknown asset archive$"):
                        self.inspect(fixture)
            asset_zip(fixture, "A", {"doc/lua.txt": payload})
            second = copy.deepcopy(fixture["manifest"]["assets"]["archives"][0])
            second.update(id="a", assetPath="qfli-toolchain/data/other.zip")
            fixture["manifest"]["assets"]["archives"].append(second)
            fixture["entries"]["assets/" + second["assetPath"]] = fixture["entries"]["assets/qfli-toolchain/data/lua.zip"]
            fixture["manifest"]["assets"]["files"] = archive_reference_rows(["A", "a"])
            self.repack(fixture)
            self.assertEqual(self.inspect(fixture)["assets"]["selected_layouts"]["x86_64"]["files_and_links"], 2)
            canonical_bytes = ci.canonical_json(fixture["manifest"])
            self.assertEqual(canonical_bytes.count(b'"id":"a"'), 1)
            for duplicate in (b'"id":"A"', b'"id":"\\u0041"'):
                with self.subTest(duplicate=duplicate):
                    wire = canonical_bytes.replace(b'"id":"a"', duplicate)
                    self.assertNotEqual(wire, canonical_bytes)
                    fixture["entries"][ci.MANIFEST_MEMBER] = wire
                    fixture["apk"].write_bytes(zip_bytes(fixture["entries"]))
                    with self.assertRaisesRegex(ci.PackageError, "^Invalid/duplicate asset archive$"):
                        self.inspect(fixture)

    def test_a45_opaque_ids_stay_separate_from_paths_versions_commands_and_types(self):
        for value in ("../x", "/etc/passwd", "qfli-toolchain/../x", "C:\\Windows", "a\x7f",
                      "../../doc", "a\\b", "/", "doc/./lua.txt", "./lua.txt"):
            with self.subTest(path=value), self.assertRaisesRegex(ci.PackageError, "^Unsafe relative path$"):
                ci.relative_path(value)
        for value in ("doc/lua.txt", "qfli-toolchain/data/lua.zip", "lua.txt", "a b"):
            with self.subTest(path=value):
                self.assertEqual(ci.relative_path(value), value)
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            payload = b"Lua documentation"
            asset_zip(fixture, "../x", {"doc/lua.txt": payload})
            fixture["manifest"]["assets"]["files"] = archive_reference_rows(["../x"])
            fixture["manifest"]["assets"]["files"][0].update(size=len(payload), sha256=digest(payload))
            self.repack(fixture)
            self.assertEqual(self.inspect(fixture)["assets"]["selected_layouts"]["arm64-v8a"]["bytes"],
                             len(payload))
        for field in ("entry", "path", "assetPath"):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                fixture = self.fixture(Path(directory).resolve())
                asset_zip(fixture, "lua-data", {"doc/lua.txt": b"Lua documentation"})
                fixture["manifest"]["assets"]["files"] = archive_reference_rows(["lua-data"])
                if field == "entry":
                    fixture["manifest"]["assets"]["files"][0]["source"]["entry"] = "../escape"
                elif field == "path":
                    fixture["manifest"]["assets"]["files"][0]["path"] = "../escape"
                else:
                    fixture["manifest"]["assets"]["archives"][0]["assetPath"] = "../escape"
                self.repack(fixture)
                with self.assertRaisesRegex(ci.PackageError, "^Unsafe relative path$"):
                    self.inspect(fixture)
        for label, mutate in (
                ("assets-version", lambda fixture: fixture["manifest"]["assets"].update(version="lua 5.4.8")),
                ("assets-version-len", lambda fixture: fixture["manifest"]["assets"].update(version="a" * 129)),
                ("command-name", lambda fixture: fixture["manifest"]["commands"].update({"lua/x": ci.DRIVER}))):
            with self.subTest(case=label), tempfile.TemporaryDirectory() as directory:
                fixture = self.fixture(Path(directory).resolve())
                mutate(fixture)
                self.repack(fixture)
                with self.assertRaises(ci.PackageError):
                    self.inspect(fixture)
        for token, pattern in (("Lua", ci.TYPE_TOKEN), ("lua/x", ci.TYPE_TOKEN),
                               ("Lua", ci.COMMAND_NAME), ("lua/x", ci.COMMAND_NAME),
                               ("libqfli lua.so", ci.NATIVE_NAME), ("lua-5.4.8/x", ci.TOKEN)):
            with self.subTest(token=token):
                self.assertIsNone(pattern.fullmatch(token))
        for token, pattern in (("lua-5.4.8", ci.TOKEN), (ci.DRIVER, ci.NATIVE_NAME),
                               ("lua", ci.COMMAND_NAME), ("lua-bytecode", ci.TYPE_TOKEN)):
            with self.subTest(token=token):
                self.assertIsNotNone(pattern.fullmatch(token))
        for value in ("lua", "LuaBytecode", "compile"):
            with self.subTest(type=value), self.assertRaises(ci.PackageError):
                caps = capabilities()
                caps["platforms"]["android"]["actions"][1]["outputs"] = [value]
                ci.capability_document(ci.canonical_json(caps))
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            canonical_bytes = fixture["entries"][ci.CAPABILITIES_MEMBER]
            escaped = canonical_bytes.replace(b'"engine":"lua-5.4.8"', b'"engine":"\\u006cua-5.4.8"')
            self.assertNotEqual(escaped, canonical_bytes)
            self.assertEqual(ci.capability_document(escaped), fixture["caps"])
            fixture["entries"][ci.CAPABILITIES_MEMBER] = escaped
            self.repack(fixture)
            with self.assertRaisesRegex(ci.PackageError, "^Packaged capability document is not the canonical source$"):
                self.inspect(fixture)

    def test_distinct_abi_layout_destinations_are_allowed_but_common_collisions_are_not(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            for abi in ci.ABIS:
                data = abi.encode()
                asset = "qfli-toolchain/data/" + abi + ".txt"
                fixture["entries"]["assets/" + asset] = data
                fixture["manifest"]["assets"]["files"].append({"path": "sdk/version", "abi": abi,
                    "size": len(data), "sha256": digest(data), "source": {"assetPath": asset}})
            self.repack(fixture)
            self.assertEqual(self.inspect(fixture)["assets"]["selected_layouts"]["x86_64"]["bytes"], len(b"x86_64"))

    def test_aapt2_and_zipalign_are_required_and_do_not_become_signing_or_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            aapt, align = root / "aapt2", root / "zipalign"
            aapt.write_bytes(b"synthetic tool identity")
            align.write_bytes(b"synthetic aligner identity")
            good = (f"package: name='{ci.APPLICATION_ID}' versionCode='1' versionName='1.0.0'\n"
                    "native-code: 'arm64-v8a' 'x86_64'\n")
            for badging in (good, good + "uses-permission: name='android.permission.INTERNET'\n",
                            good.replace("'x86_64'", "'armeabi-v7a'"), good.replace(ci.APPLICATION_ID, ci.PRODUCT_ID)):
                calls = []

                def runner(command):
                    calls.append(command)
                    return badging if command[0] == aapt else "Verification successful\n"

                if badging == good:
                    result = ci.inspect_android_tools(root / "fixture.apk", aapt2=aapt, zipalign=align,
                                                      identity={"version": "1.0.0", "longVersionCode": "1"}, runner=runner)
                    self.assertEqual(result["signing"], "not_verified")
                    self.assertEqual(calls[-1][1:6], ["-c", "-P", "16", "-v", "4"])
                    self.assertEqual(result["tool_sha256"]["aapt2"], digest(aapt.read_bytes()))
                else:
                    with self.assertRaises(ci.PackageError):
                        ci.inspect_android_tools(root / "fixture.apk", aapt2=aapt, zipalign=align,
                                                 identity={"version": "1.0.0", "longVersionCode": "1"}, runner=runner)

    def test_cli_refuses_local_execution_before_any_input_or_tool_read(self):
        args = ["--apk", "not-read.apk", "--merged-manifest", "not-read.xml", "--capabilities", "not-read.json",
                "--pubspec", "not-read.yaml", "--native-dir", "not-read", "--product-apk", "x86_64=not-read.apk",
                "--aapt2", "not-run", "--zipalign", "not-run", "--report", "not-written.json"]
        with patch.dict(os.environ, {}, clear=True), patch.object(sys, "argv", ["ci_toolchain_package.py", *args]), \
                patch.object(ci, "regular_file") as read, patch.object(ci.subprocess, "run") as execute:
            with self.assertRaises(SystemExit) as caught:
                ci.main()
        self.assertEqual(caught.exception.code, 2)
        read.assert_not_called()
        execute.assert_not_called()

    def test_cli_failure_writes_truthful_report_and_preserves_input_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            fixture = self.fixture(root)
            pubspec, caps, merged, report = (root / name for name in ("pubspec.yaml", "caps.json", "merged.xml", "report.json"))
            pubspec.write_text("version: 1.0.0+1\n", encoding="utf-8")
            caps.write_bytes(ci.canonical_json(fixture["caps"]))
            merged.write_bytes(ET.tostring(xml_manifest(fixture["metadata"])))
            before = fixture["apk"].read_bytes()
            args = ["--apk", str(fixture["apk"]), "--merged-manifest", str(merged), "--capabilities", str(caps),
                    "--pubspec", str(pubspec), "--native-dir", str(fixture["native_dir"]),
                    "--aapt2", str(root / "absent-aapt2"), "--zipalign", str(root / "absent-zipalign"),
                    "--report", str(report)]
            for abi, path in fixture["products"].items():
                args += ["--product-apk", abi + "=" + str(path)]
            with patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}), \
                    patch.object(sys, "argv", ["ci_toolchain_package.py", *args]), windows_fixture_modes(), \
                    patch.object(ci.subprocess, "run") as execute, patch("builtins.print"):
                with self.assertRaises(FileNotFoundError):
                    ci.main()
            execute.assert_not_called()
            actual = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(actual["verification"], "failed")
            self.assertEqual(actual["next_uid_execution"], "not_run")
            self.assertEqual(actual["error_type"], "FileNotFoundError")
            self.assertEqual(fixture["apk"].read_bytes(), before)

    def test_empty_android_profile_never_qualifies_an_available_package(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            profile = fixture["caps"]["platforms"]["android"]
            profile.update(actions=[], delivery="none")
            fixture["manifest"]["actions"] = []
            fixture["metadata"] = metadata(fixture["caps"])
            fixture["entries"][ci.CAPABILITIES_MEMBER] = ci.canonical_json(fixture["caps"])
            fixture["entries"]["AndroidManifest.xml"] = axml(xml_manifest(fixture["metadata"]))
            self.repack(fixture)
            with self.assertRaisesRegex(ci.PackageError, "no Android actions"):
                self.inspect(fixture)

    def test_installed_capability_wrong_type_cannot_compare_equal_to_an_integer(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            # Python considers True == 1. Compare canonical typed bytes instead.
            fixture["manifest"]["capabilities"] = copy.deepcopy(fixture["caps"])
            fixture["manifest"]["capabilities"]["schema"] = True
            self.repack(fixture)
            with self.assertRaisesRegex(ci.PackageError, "capability document mismatch"):
                self.inspect(fixture)

    def test_final_compiled_manifest_cannot_be_replaced_by_the_exported_xml(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            changed = dict(fixture["metadata"], version="different")
            fixture["entries"]["AndroidManifest.xml"] = axml(xml_manifest(changed))
            self.repack(fixture)
            with self.assertRaisesRegex(ci.PackageError, "Compiled/merged"):
                self.inspect(fixture)

    def test_driver_must_link_the_actual_runtime_not_just_package_it(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            data = elf(needed=("libc.so",))
            fixture["entries"][f"lib/x86_64/{ci.DRIVER}"] = data
            row = next(row for row in fixture["manifest"]["nativeFiles"]
                       if row["abi"] == "x86_64" and row["file"] == ci.DRIVER)
            row.update(size=len(data), sha256=digest(data))
            self.repack(fixture)
            with self.assertRaisesRegex(ci.PackageError, "does not link"):
                self.inspect(fixture)

    def test_product_identity_version_and_missing_abi_inputs_are_fatal(self):
        for change in ("identity", "version", "missing-abi"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                fixture = self.fixture(Path(directory).resolve())
                if change == "missing-abi":
                    del fixture["products"]["arm64-v8a"]
                else:
                    root = xml_manifest(package=ci.APPLICATION_ID if change == "identity" else ci.PRODUCT_ID)
                    if change == "version":
                        root.set("{" + ci.ANDROID_NS + "}versionName", "9.9.9")
                    fixture["products"]["x86_64"].write_bytes(zip_bytes({
                        "AndroidManifest.xml": axml(root),
                        f"lib/x86_64/{ci.RUNTIME}": fixture["entries"][f"lib/x86_64/{ci.RUNTIME}"]}))
                with self.assertRaises(ci.PackageError):
                    self.inspect(fixture)

    def test_product_split_version_code_is_recorded_not_confused_with_extension_code(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = self.fixture(Path(directory).resolve())
            product = xml_manifest(package=ci.PRODUCT_ID)
            product.set("{" + ci.ANDROID_NS + "}versionCode", "1001")
            fixture["products"]["x86_64"].write_bytes(zip_bytes({
                "AndroidManifest.xml": axml(product),
                f"lib/x86_64/{ci.RUNTIME}": fixture["entries"][f"lib/x86_64/{ci.RUNTIME}"]}))
            report = self.inspect(fixture)
            x64 = next(row for row in report["runtime_equality"] if row["abi"] == "x86_64")
            self.assertEqual(x64["product_identity"]["longVersionCode"], "1001")
            self.assertEqual(report["identity"]["longVersionCode"], "1")

    def test_report_output_is_fresh_outside_inputs_and_has_no_link_ancestor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            original = root / "input.apk"
            original.write_bytes(b"preserved input")
            native = root / "jniLibs"
            native.mkdir()
            for path in (original, native / "report.json"):
                with self.subTest(path=path), self.assertRaises(ci.PackageError):
                    ci.protect_report(path, [original], native)
            self.assertEqual(original.read_bytes(), b"preserved input")
            self.assertEqual(ci.protect_report(root / "reports/new.json", [original], native),
                             root / "reports/new.json")
            real = root / "real"
            real.mkdir()
            link = root / "alias"
            try:
                link.symlink_to(real, target_is_directory=True)
            except (OSError, NotImplementedError) as error:
                self.skipTest(f"Report-link fixture unavailable on this host: {error}")
            with self.assertRaisesRegex(ci.PackageError, "link/reparse"):
                ci.protect_report(link / "report.json", [original], native)

    def test_additive_toolchain_namespace_preserves_exact_existing_23_app_roots(self):
        import ci_payloads as payloads
        expected = set()
        for platform, arch in payloads.APP_TARGETS:
            expected.add(f"app-{platform}-{arch}")
            expected.add(f"app-flutter-{platform}-{arch}")
            if platform != "web":
                expected.add(f"app-native-{platform}-{arch}")
        self.assertEqual(len(payloads.APP_TARGETS), 8)
        self.assertEqual(len(expected), 23)
        self.assertEqual(payloads.expected_packages("android", "universal"), {
            "app-arm64-v8a-release.apk", "app-armeabi-v7a-release.apk", "app-x86_64-release.apk", "app-release.aab"})
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/apps.yml").read_text(encoding="utf-8")
        downstream = workflow.split("  verify-downloads:\n", 1)[1]
        self.assertIn("          pattern: app-*\n", downstream)
        self.assertIn("    needs: build\n", downstream)
        import fnmatch
        for role in ("qfli-toolchain-script-android", "qfli-toolchain-script-android-candidate-123-1",
                     "qfli-toolchain-script-android-package-123-1", "qfli-toolchain-script-android-gate-123-1"):
            self.assertFalse(fnmatch.fnmatchcase(role, "app-*"))
        # No new root/category is inserted into the existing payload verifier.
        self.assertEqual({path for path in expected if path.startswith("app-native-")}, {
            "app-native-windows-x86_64", "app-native-linux-x86_64", "app-native-macos-arm64",
            "app-native-macos-x86_64", "app-native-android-universal", "app-native-ios-arm64",
            "app-native-ohos-arm64-v8a"})


if __name__ == "__main__":
    unittest.main()

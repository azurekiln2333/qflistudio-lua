"""Inspect Lua extension package bytes on GitHub-hosted runners, never execute them.

This is a static package boundary, not the Next gate, a release-record writer or
an attestation verifier. The normative contract is Next amendment 4 at
`bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd`, design sections 2--4 and 13.
Its opaque-token rule applies only to engines and archive identities here.
Amendment 3 retains canonical strings/queryModes; amendment 2
(`9e74ae678acf87573700161c38bc83e4aa09334f`) retains the Android parser and
snapshot boundaries. Shared canonicalizer vectors live at
`toolchain/capability-canonical-vectors.json`. Existing application shared-
library checks and the 23 app artifact roots are intentionally independent of
this module.

Future hosted invocation (all paths are explicit):
  python -B tools/ci_toolchain_package.py --apk <exported.apk>
    --merged-manifest <exported/AndroidManifest.xml>
    --capabilities toolchain/capabilities.json --pubspec pubspec.yaml
    --native-dir build/toolchain-inputs/jniLibs
    --product-apk arm64-v8a=<same-attempt-product.apk>
    --product-apk x86_64=<same-attempt-product.apk>
    --aapt2 <pinned-build-tools/aapt2> --zipalign <pinned-build-tools/zipalign>
    --report <runner-report.json>

The caller must authenticate source/run/attempt associations separately. Paths
or identical bytes cannot authenticate a producing workflow. No package check
establishes installed modes, Next UID execution, action support or signing.
"""

import argparse
from contextlib import ExitStack
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile


ABIS = ("arm64-v8a", "x86_64")
MACHINES = {"arm64-v8a": 183, "x86_64": 62}
APPLICATION_ID = "com.azurekiln.qfli.script.toolchain"
PRODUCT_ID = "com.azurekiln.qfli.script"
DRIVER = "libqfli_toolchain.so"
RUNTIME = "libqfli_lua.so"
ASSET_ROOT = "assets/qfli-toolchain/"
MANIFEST_MEMBER = ASSET_ROOT + "manifest.json"
CAPABILITIES_MEMBER = ASSET_ROOT + "capabilities.json"
ANDROID_NS = "http://schemas.android.com/apk/res/android"
META_PREFIX = "com.azurekiln.qfli.toolchain."
META_KEYS = {"protocol", "language", "version", "actions", "commands", "assetsVersion", "manifest"}
NATIVE_NAME = re.compile(r"lib[A-Za-z0-9][A-Za-z0-9+._-]{0,119}\.so\Z")
COMMAND_NAME = re.compile(r"[a-z][a-z0-9+._-]{0,47}\Z")
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
# Decoded opaque identifiers only; never a path, command, type or version rule.
OPAQUE_ASCII_TOKEN = re.compile(r"[\x21-\x7e]{1,64}\Z")
TYPE_TOKEN = re.compile(r"[a-z][a-z0-9-]{0,47}\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
# Lua-only static-inspection resource ceilings. These do not enlarge wire limits.
MAX_NATIVE_BYTES = 128 << 20
MAX_DATA_ZIP_BYTES = 128 << 20
MAX_ZIP_BYTES = 4 << 30
MAX_ZIP_FILES = 110000
LIMITS = {
    "assetBytes": (0, 2147483648), "assetFiles": (0, 100000),
    "stdinBytes": (0, 1048576), "argvCount": (0, 64), "argvBytes": (0, 16384),
    "timeoutMs": (1000, 120000), "eventLineBytes": (1024, 65536),
    "retainedOutputBytes": (1024, 131072), "artifactBytes": (0, 33554432),
    "artifactFiles": (0, 64),
}
# NDK public Bionic libraries used by the Lua bridge/ordinary NDK executables.
# Compiler runtimes such as libc++_shared.so must be inventoried and packaged.
SYSTEM_LIBRARIES = frozenset({"libc.so", "libm.so", "libdl.so"})
# Resource IDs are part of the compiled Android attribute identity, not just names.
ANDROID_ATTRIBUTE_IDS = {
    "name": 0x01010003, "hasCode": 0x0101000C, "value": 0x01010024,
    "versionCode": 0x0101021B, "versionName": 0x0101021C,
    "minSdkVersion": 0x0101020C, "targetSdkVersion": 0x01010270,
    "extractNativeLibs": 0x010104EA,
}


class PackageError(ValueError):
    """An observed package/input violates the static package contract."""


def release_version(pubspec_path):
    """Parse the isolated Android producer's exact pubspec release identity.

    This deliberately mirrors android/toolchain/build.gradle.kts rather than
    the broader shared installer parser: one column-zero version field,
    exact release-name+build grammar, and Android's bounded versionCode.
    """
    try:
        source = Path(pubspec_path).read_text(encoding="utf-8")
    except UnicodeError as error:
        raise PackageError("pubspec.yaml is not valid UTF-8") from error
    version_lines = [line for line in re.split(r"\r\n|\r|\n", source)
                     if re.match(r"version[ \t]*:", line)]
    require(len(version_lines) == 1, "pubspec.yaml must contain exactly one version field")
    match = re.fullmatch(r"version: +([0-9][A-Za-z0-9._-]{0,63})\+([1-9][0-9]*) *",
                         version_lines[0])
    require(match is not None, "pubspec version must be an exact release-name+build-number")
    build = match.group(2)
    require(len(build) < 10 or (len(build) == 10 and build <= "2100000000"),
            "pubspec build number exceeds the Android versionCode range")
    return {"name": match.group(1), "build": build}


def require(condition, message):
    if not condition:
        raise PackageError(message)


def exact_keys(value, required, optional=(), *, label):
    require(type(value) is dict, f"{label} must be an object")
    required, optional = set(required), set(optional)
    require(required <= value.keys() and value.keys() <= required | optional,
            f"{label} has missing or unknown fields")


def integer(value, low, high, label):
    require(type(value) is int and low <= value <= high, f"Invalid {label}")
    return value


def text(value, label, *, maximum=4096):
    require(type(value) is str, f"{label} must be a string")
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeError as error:
        raise PackageError(f"Invalid Unicode in {label}") from error
    require(b"\0" not in encoded and len(encoded) <= maximum, f"Invalid {label} size or NUL")
    return value


def relative_path(value):
    text(value, "relative path", maximum=240)
    require(value and not any(ord(c) < 32 or ord(c) == 127 for c in value), "Unsafe relative path")
    path = PurePosixPath(value)
    require(not path.is_absolute() and ":" not in value and "\\" not in value
            and all(part not in ("", ".", "..") for part in value.split("/"))
            and str(path) == value, "Unsafe relative path")
    return value


def local_path(path):
    path = Path(path)
    require(".." not in path.parts and (not path.drive or path.is_absolute()),
            "Ambiguous/traversing local input path")
    return Path(os.path.abspath(path))


def regular_file(path):
    """Inspect a path without silently accepting a source link/reparse ancestor."""
    path = local_path(path)
    for ancestor in (path, *path.parents):
        info = ancestor.lstat()
        require(not stat.S_ISLNK(info.st_mode)
                and not getattr(info, "st_file_attributes", 0) & 0x400,
                "Input traverses a link/reparse point")
    require(stat.S_ISREG(path.lstat().st_mode), "Input is not a regular file")
    return path


def file_digest(path):
    with regular_file(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_file(path, maximum):
    path = regular_file(path)
    require(path.stat().st_size <= maximum, "Source input exceeds its inspection ceiling")
    with path.open("rb") as stream:
        data = stream.read(maximum + 1)
    require(len(data) <= maximum, "Source input exceeds its inspection ceiling")
    return data


def protect_report(path, inputs, native_dir):
    """A fresh report must not replace input bytes or traverse an output link."""
    path = local_path(path)
    require(not path.exists() and not path.is_symlink(), "Report path must be fresh")
    for ancestor in path.parents:
        if ancestor.exists() or ancestor.is_symlink():
            info = ancestor.lstat()
            require(stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode)
                    and not getattr(info, "st_file_attributes", 0) & 0x400,
                    "Report path traverses a link/reparse point")
    native_dir = local_path(native_dir)
    require(not path.is_relative_to(native_dir), "Report path is inside native input staging")
    require(all(path != local_path(item) for item in inputs), "Report path replaces an input")
    return path


def _canonical_value(value):
    if value is None or type(value) in (bool, int):
        return value
    if type(value) is str:
        try:
            value.encode("utf-8", errors="strict")
        except UnicodeError as error:
            raise PackageError("Canonical JSON contains a non-scalar string") from error
        require("\0" not in value, "Canonical JSON contains U+0000")
        return value
    if type(value) is list:
        return [_canonical_value(item) for item in value]
    if type(value) is dict:
        require(all(type(key) is str for key in value),
                "Canonical JSON object keys must be strings")
        ordered = {}
        for key in sorted(value, key=lambda item: tuple(map(ord, item))):
            _canonical_value(key)
            ordered[key] = _canonical_value(value[key])
        return ordered
    raise PackageError("Canonical JSON contains an unsupported value")


def canonical_json(value):
    """Serialize scalar-valid JSON in the contract's canonical UTF-8 spelling."""
    value = _canonical_value(value)
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=False, separators=(",", ":"),
                          allow_nan=False).encode("utf-8", errors="strict")
    except (UnicodeError, ValueError) as error:
        raise PackageError("Cannot serialize canonical JSON") from error


def strict_json(data, *, maximum, label):
    require(type(data) is bytes and len(data) <= maximum, f"{label} exceeds its byte limit")

    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, f"Duplicate JSON key in {label}")
            result[key] = value
        return result

    def number(value):
        require(len(value.lstrip("-")) <= 19
                and re.fullmatch(r"0|-?[1-9][0-9]*", value) is not None,
                f"Noncanonical/oversized integer in {label}")
        return int(value)

    def invalid_number(value):
        raise PackageError(f"Floating/noninteger number in {label}")

    def walk(value, depth=0):
        require(depth <= 64, f"{label} nesting exceeds its limit")
        if isinstance(value, str):
            text(value, label, maximum=maximum)
        elif isinstance(value, dict):
            for key, item in value.items():
                text(key, label, maximum=maximum)
                walk(item, depth + 1)
        elif isinstance(value, list):
            for item in value:
                walk(item, depth + 1)

    try:
        require(not data.startswith(b"\xef\xbb\xbf"), f"BOM in {label}")
        value = json.loads(data.decode("utf-8", errors="strict"), object_pairs_hook=pairs,
                           parse_int=number, parse_float=invalid_number, parse_constant=invalid_number)
        walk(value)
        return value
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise PackageError(f"Invalid UTF-8/JSON in {label}") from error


def unique_strings(value, label, *, maximum=16, minimum=0, pattern=None, sorted_set=False):
    require(type(value) is list and minimum <= len(value) <= maximum, f"Invalid {label}")
    for item in value:
        text(item, label)
        require(pattern is None or pattern.fullmatch(item) is not None, f"Invalid {label} token")
    require(len(set(value)) == len(value), f"Duplicate {label}")
    require(not sorted_set or value == sorted(value), f"Unsorted {label}")
    return value


def query_modes(action_name, action):
    """Validate amendment-3 query mode shape before Lua's narrower action gate."""
    if action_name == "query":
        modes = unique_strings(action.get("queryModes"), "queryModes", maximum=2,
                               minimum=1, pattern=re.compile(r"(?:statement|script)\Z"))
        return modes
    require("queryModes" not in action, "queryModes is only valid for query actions")
    return None


def capability_document(data):
    """Check the frozen closed document, restricted to Lua's selected v1 actions.

    This static check does not generate Core resources or add protocol fields.
    Pretty-printed source input is allowed; packaged content must be canonical.
    """
    value = strict_json(data, maximum=16384, label="capability document")
    exact_keys(value, {"schema", "protocol", "revision", "language", "languages", "platforms"},
               label="capability document")
    integer(value["schema"], 1, 1, "capability schema")
    require(value["protocol"] == "qfli-toolchain/1" and value["language"] == "lua",
            "Wrong capability protocol/language")
    integer(value["revision"], 1, 2147483647, "capability revision")
    require(value["languages"] == ["lua"], "Lua v1 cannot advertise another language")
    exact_keys(value["platforms"], {"android", "ohos"}, label="platforms")
    for platform, profile in value["platforms"].items():
        exact_keys(profile, {"actions", "commands", "delivery", "presentation", "nestedPath"},
                   label=f"{platform} profile")
        actions, commands = profile["actions"], profile["commands"]
        require(type(actions) is list and len(actions) <= 7, "Invalid actions")
        require(type(commands) is dict and len(commands) <= 128, "Invalid commands")
        require(type(profile["nestedPath"]) is bool, "nestedPath must be boolean")
        require(not profile["nestedPath"] or commands, "Nested PATH has no advertised commands")
        require(profile["presentation"] == ("caller" if platform == "android" else "receiver"),
                "Wrong profile presentation")
        require(profile["delivery"] == (("jsonl" if platform == "android" else "final")
                                        if actions else "none"), "Wrong profile delivery")
        require(not commands and profile["nestedPath"] is False,
                "Lua package cannot advertise command aliases or nested PATH")
        if not actions:
            require(not commands and not profile["nestedPath"], "Inactive profile has commands/PATH")
        seen = set()
        for action in actions:
            exact_keys(action, {"action", "languages", "engine", "mode", "inputs", "outputs"},
                       {"stdinPolicy", "acceptedExtensions", "commands", "queryModes"}, label="Lua action")
            name = action["action"]
            require(type(name) is str, "Action name must be a string")
            query_modes(name, action)
            require(name in {"run", "compile"} and name not in seen,
                    "Unsupported or duplicate Lua v1 action")
            seen.add(name)
            require(action["languages"] == ["lua"], "Lua action advertises another language")
            require(type(action["engine"]) is str
                    and OPAQUE_ASCII_TOKEN.fullmatch(action["engine"]),
                    "Invalid action engine")
            inputs = unique_strings(action["inputs"], "action inputs", minimum=1, pattern=TYPE_TOKEN)
            outputs = unique_strings(action["outputs"], "action outputs", pattern=TYPE_TOKEN)
            extensions = unique_strings(action.get("acceptedExtensions"), "acceptedExtensions",
                                        minimum=1, pattern=re.compile(r"\.[a-z0-9]+"))
            if name == "compile":
                require(action["mode"] == "artifact" and inputs == ["source"]
                        and outputs == ["lua-bytecode"] and extensions == [".lua"]
                        and action.get("stdinPolicy") == "none", "Invalid Lua compile semantics")
            else:
                require(action["mode"] == "vm" and "source" in inputs
                        and set(inputs) <= {"source", "lua-bytecode"} and not outputs
                        and ".lua" in extensions and set(extensions) <= {".lua", ".luac"}
                        and (".luac" in extensions) == ("lua-bytecode" in inputs)
                        and action.get("stdinPolicy") ==
                        "request-preferred-project-input-file-fallback", "Invalid Lua run semantics")
            aliases = unique_strings(action.get("commands", []), "action commands", maximum=128,
                                     pattern=COMMAND_NAME)
            require(set(aliases) <= commands.keys(), "Action references an absent command")
        for name, command in commands.items():
            require(type(name) is str and name in {"lua", "luac"}, "Unsupported Lua v1 command")
            exact_keys(command, {"file", "kind"}, label="command")
            require(type(command["file"]) is str and NATIVE_NAME.fullmatch(command["file"])
                    and command["kind"] == "pie", "Command is not a PIE mapping")
        require(platform == "android" or not commands, "OHOS profile cannot advertise native PATH")
    require(len(canonical_json(value)) <= 16384, "Canonical capability document exceeds 16 KiB")
    return value


def span(data, offset, size, label):
    require(type(offset) is int and type(size) is int and offset >= 0 and size >= 0
            and offset <= len(data) and size <= len(data) - offset, f"Truncated/out-of-range {label}")
    return data[offset:offset + size]


def inspect_elf(data, abi, kind):
    """Classify an actual Android ELF using program/dynamic headers, not suffixes.

    Kept separate from ci_app_build.inspect_elf(), whose shared-only contract is
    deliberately unchanged. Stripped binaries need no section/symbol table here.
    """
    require(abi in ABIS and kind in {"pie", "shared", "data"}, "Unsupported native ABI/kind")
    require(64 <= len(data) <= MAX_NATIVE_BYTES, "Invalid ELF byte count")
    require(data[:7] == b"\x7fELF\x02\x01\x01" and data[7] in (0, 3),
            "Expected little-endian ELF64 version 1")
    _, elf_type, machine, version, entry, phoff, _, _, ehsize, phsize, phnum, _, _, _ = \
        struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    require(elf_type == 3 and machine == MACHINES[abi] and version == 1,
            "Wrong ELF type/machine/version")
    require(ehsize == 64 and phsize == 56 and 1 <= phnum <= 256 and phoff >= 64,
            "Invalid ELF program-header table")
    span(data, phoff, phsize * phnum, "program-header table")
    loads, dynamic, interpreters = [], [], []
    for index in range(phnum):
        tag, flags, offset, address, _, size, memory, alignment = struct.unpack_from(
            "<IIQQQQQQ", data, phoff + index * phsize)
        span(data, offset, size, "ELF segment")
        require(address + memory <= (1 << 64) - 1, "Overflowing ELF segment")
        if tag == 1:
            require(size <= memory and memory > 0 and flags & ~7 == 0, "Invalid PT_LOAD")
            require(alignment >= 16384 and alignment & (alignment - 1) == 0
                    and offset % alignment == address % alignment,
                    "PT_LOAD is not 16 KiB-compatible")
            require(flags & 3 != 3, "Writable executable PT_LOAD")
            loads.append({"offset": offset, "address": address, "size": size,
                          "memory": memory, "flags": flags, "alignment": alignment})
        elif tag == 2:
            dynamic.append((offset, size, address, memory))
        elif tag == 3:
            interpreters.append(span(data, offset, size, "PT_INTERP"))
    require(loads and len(dynamic) == 1, "Missing/ambiguous LOAD or DYNAMIC segments")
    for index, left in enumerate(loads):
        for right in loads[index + 1:]:
            require(left["address"] + left["memory"] <= right["address"]
                    or right["address"] + right["memory"] <= left["address"],
                    "Overlapping PT_LOAD virtual ranges")

    def mapped(address, size):
        matches = [load for load in loads if load["address"] <= address
                   and address + size <= load["address"] + load["size"]]
        require(len(matches) == 1, "ELF virtual address is not uniquely file-backed")
        return matches[0]["offset"] + address - matches[0]["address"]

    offset, size, address, memory = dynamic[0]
    dynamic_loads = [load for load in loads if load["address"] <= address
                     and address + memory <= load["address"] + load["memory"]]
    require(size >= 16 and size % 16 == 0 and size <= 65536 and size <= memory
            and memory > 0 and len(dynamic_loads) == 1
            and mapped(address, size) == offset, "Invalid PT_DYNAMIC extent")
    tags, needed, terminated = {}, [], False
    for position in range(offset, offset + size, 16):
        tag, value = struct.unpack_from("<qQ", data, position)
        if terminated:
            require(tag == 0 and value == 0, "Data follows DT_NULL")
            continue
        if tag == 0:
            require(value == 0, "Invalid DT_NULL")
            terminated = True
        elif tag == 1:
            needed.append(value)
        else:
            require(tag not in tags, "Duplicate dynamic tag")
            tags[tag] = value
    require(terminated and 5 in tags and 10 in tags, "Missing ELF dynamic strings/terminator")
    require(0 < tags[10] <= (1 << 20), "Invalid ELF string table size")
    strings = span(data, mapped(tags[5], tags[10]), tags[10], "dynamic strings")
    require(strings[0] == 0 and strings[-1] == 0, "Unterminated ELF string table")

    def string(index):
        require(index < len(strings), "Invalid dynamic string offset")
        end = strings.find(b"\0", index)
        require(end >= index, "Unterminated dynamic string")
        try:
            return strings[index:end].decode("ascii", errors="strict")
        except UnicodeError as error:
            raise PackageError("Non-ASCII ELF dependency/search path") from error

    dependencies = [string(index) for index in needed]
    require(len(dependencies) == len(set(dependencies)) and len(dependencies) <= 128,
            "Duplicate/excessive ELF dependencies")
    require(all(NATIVE_NAME.fullmatch(name) for name in dependencies), "Unsafe ELF dependency name")
    require(22 not in tags and not tags.get(30, 0) & 4, "ELF contains text relocations")
    require(15 not in tags and 29 not in tags, "ELF contains DT_RPATH/DT_RUNPATH")
    search = []
    pie_flag = bool(tags.get(0x6FFFFFFB, 0) & 0x08000000)
    if kind == "pie":
        require(entry != 0 and pie_flag and interpreters == [b"/system/bin/linker64\0"],
                "Expected an Android PIE entry/interpreter/DF_1_PIE")
        matches = [load for load in loads if load["flags"] & 1
                   and load["address"] <= entry < load["address"] + load["size"]]
        require(len(matches) == 1, "PIE entry is not file-backed executable code")
    else:
        require(entry == 0 and not pie_flag and not interpreters,
                "Shared/data ELF is actually executable")
    return {"machine": machine, "type": elf_type, "kind": kind, "entry": entry,
            "interpreter": "/system/bin/linker64" if interpreters else None,
            "pie_flag": pie_flag, "dependencies": sorted(dependencies),
            "soname": string(tags[14]) if 14 in tags else None,
            "search_paths": search, "load_alignments": [load["alignment"] for load in loads]}


def check_dependency_closure(native):
    """Every DT_NEEDED target is either public Bionic or an inventoried same-ABI shared ELF."""
    for (abi, name), info in native.items():
        require(name not in SYSTEM_LIBRARIES, "Package attempts to shadow a system library")
        if info.get("soname") is not None:
            require(info["soname"] == name, "ELF SONAME differs from its inventoried basename")
        for dependency in info.get("dependencies", []):
            if dependency in SYSTEM_LIBRARIES:
                continue
            target = native.get((abi, dependency))
            require(target is not None and target["kind"] == "shared",
                    f"Unresolved/non-shared dependency for {abi}/{name}: {dependency}")


class CheckedZip:
    """A bounded, unambiguous ZIP view. It never extracts archive members."""

    def __init__(self, source):
        self.archive = zipfile.ZipFile(source)
        try:
            infos = self.archive.infolist()
            require(0 < len(infos) <= MAX_ZIP_FILES, "Invalid ZIP member count")
            self.files, destinations, total = {}, {}, 0
            for info in infos:
                require(info.orig_filename == info.filename, "NUL/ambiguous ZIP member name")
                name = relative_path(info.filename[:-1] if info.is_dir() else info.filename)
                require(name not in destinations, "Duplicate ZIP member")
                mode = info.external_attr >> 16
                file_type = stat.S_IFMT(mode)
                require(file_type in ((0, stat.S_IFDIR) if info.is_dir() else (0, stat.S_IFREG))
                        and (not info.external_attr & 0x10 or info.is_dir()),
                        "Nonregular/link/ambiguous ZIP member")
                require(not mode & 0o7000 and not info.flag_bits & 1,
                        "Privileged/encrypted ZIP member")
                require(info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                        "Unsupported ZIP compression")
                destinations[name] = "directory" if info.is_dir() else "file"
                if info.is_dir():
                    require(info.file_size == 0, "Nonempty ZIP directory")
                else:
                    total += info.file_size
                    require(0 <= info.file_size <= 2147483648 and total <= MAX_ZIP_BYTES,
                            "ZIP decoded-byte ceiling exceeded")
                    self.files[name] = info
            for name in destinations:
                for parent in PurePosixPath(name).parents:
                    if str(parent) != ".":
                        require(destinations.get(str(parent)) != "file", "ZIP file/directory prefix collision")
        except Exception:
            self.archive.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *unused):
        self.archive.close()

    def inventory(self):
        result = []
        for name, info in sorted(self.files.items()):
            value, size = hashlib.sha256(), 0
            with self.archive.open(info) as stream:
                for block in iter(lambda: stream.read(1 << 20), b""):
                    size += len(block)
                    require(size <= info.file_size, "ZIP stream exceeds declared byte count")
                    value.update(block)
            require(size == info.file_size, "ZIP actual byte count mismatch")
            result.append({"path": name, "size": size, "sha256": value.hexdigest()})
        return result

    def read(self, name, maximum):
        require(name in self.files, f"Missing ZIP member: {name}")
        info = self.files[name]
        require(info.file_size <= maximum, f"ZIP member exceeds inspection ceiling: {name}")
        with self.archive.open(info) as stream:
            data = stream.read(maximum + 1)
        require(len(data) == info.file_size and len(data) <= maximum, "ZIP actual byte count mismatch")
        return data


def _pool_strings(chunk):
    require(len(chunk) >= 28, "Truncated Android string pool")
    _, header, size, count, style_count, flags, start, styles = struct.unpack_from("<HHIIIIII", chunk)
    require(header == 28 and size == len(chunk) and count <= 32768 and flags & ~0x101 == 0,
            "Invalid Android string pool")
    require(start >= header + 4 * (count + style_count) and start <= size
            and (styles == 0 or start <= styles <= size), "Invalid Android string pool offsets")
    end = styles or size
    result = []

    def length(position, wide):
        width = 2 if wide else 1
        raw = span(chunk, position, width, "string length")
        value = int.from_bytes(raw, "little")
        mask = 0x8000 if wide else 0x80
        if value & mask:
            tail = int.from_bytes(span(chunk, position + width, width, "string length"), "little")
            return ((value & (mask - 1)) << (16 if wide else 8)) | tail, position + width * 2
        return value, position + width

    for index in range(count):
        position = start + struct.unpack_from("<I", chunk, header + index * 4)[0]
        require(start <= position < end, "Invalid Android string offset")
        utf16_size, position = length(position, not flags & 0x100)
        if flags & 0x100:
            size, position = length(position, False)
            raw = span(chunk, position, size, "UTF-8 Android string")
            require(position + size < end and chunk[position + size] == 0,
                    "Unterminated Android string")
            try:
                value = raw.decode("utf-8", errors="strict")
            except UnicodeError as error:
                raise PackageError("Invalid UTF-8 Android string") from error
        else:
            raw = span(chunk, position, utf16_size * 2, "UTF-16 Android string")
            require(position + len(raw) + 2 <= end
                    and chunk[position + len(raw):position + len(raw) + 2] == b"\0\0",
                    "Unterminated Android string")
            try:
                value = raw.decode("utf-16-le", errors="strict")
            except UnicodeError as error:
                raise PackageError("Invalid UTF-16 Android string") from error
        text(value, "Android string", maximum=32768)
        require(len(value.encode("utf-16-le")) // 2 == utf16_size, "Android string length mismatch")
        result.append(value)
    return result


def binary_manifest(data):
    """Decode bounded compiled AXML and preserve Android attribute identities.

    Only XML/string/resource-map chunks are supported. No extraction, resource
    loading, Java loading or execution occurs. Metadata values must be strings,
    not resource references or booleans dressed up with a raw string.
    """
    require(8 <= len(data) <= (1 << 20), "Invalid compiled manifest size")
    require(struct.unpack_from("<HHI", data) == (3, 8, len(data)), "Expected compiled Android XML")
    strings, resources, stack, root = None, [], [], None
    position, nodes = 8, 0

    def string(index, nullable=False):
        if nullable and index == 0xFFFFFFFF:
            return None
        require(strings is not None and index < len(strings), "Invalid Android string index")
        return strings[index]

    while position < len(data):
        tag, header, size = struct.unpack("<HHI", span(data, position, 8, "XML chunk"))
        require(8 <= header <= size and size % 4 == 0, "Invalid XML chunk size")
        chunk = span(data, position, size, "XML chunk")
        if tag == 1:
            require(strings is None and root is None, "Duplicate/late Android string pool")
            strings = _pool_strings(chunk)
        elif tag == 0x180:
            require(strings is not None and not resources and root is None and header == 8
                    and (size - 8) % 4 == 0 and (size - 8) // 4 <= len(strings),
                    "Invalid Android resource map")
            resources = list(struct.unpack(f"<{(size - 8) // 4}I", chunk[8:]))
        elif tag in (0x100, 0x101):
            require(header == 16 and size == 24, "Invalid XML namespace chunk")
            prefix, uri = struct.unpack_from("<II", chunk, 16)
            string(prefix, nullable=True)
            string(uri)
        elif tag == 0x102:
            require(header == 16 and size >= 36, "Invalid XML start element")
            ns, name, attr_start, attr_size, count, _, _, _ = struct.unpack_from("<IIHHHHHH", chunk, 16)
            require(ns == 0xFFFFFFFF and attr_start >= 20 and attr_size == 20
                    and count <= 256 and 16 + attr_start + count * attr_size <= size,
                    "Invalid XML element attributes")
            element = ET.Element(string(name))
            attribute_types = {}
            nodes += 1
            require(nodes <= 4096 and len(stack) < 32, "Compiled manifest is too complex")
            for index in range(count):
                offset = 16 + attr_start + index * attr_size
                namespace, key, raw, value_size, reserved, value_type, value = struct.unpack_from(
                    "<IIIHBBI", chunk, offset)
                namespace, key_name = string(namespace, nullable=True), string(key)
                full_name = f"{{{namespace}}}{key_name}" if namespace else key_name
                require(full_name not in element.attrib and value_size == 8 and reserved == 0,
                        "Duplicate/invalid compiled attribute")
                if namespace == ANDROID_NS and key_name in ANDROID_ATTRIBUTE_IDS:
                    require(key < len(resources) and resources[key] == ANDROID_ATTRIBUTE_IDS[key_name],
                            "Compiled Android attribute resource ID mismatch")
                if key < len(resources) and resources[key] in ANDROID_ATTRIBUTE_IDS.values():
                    require(namespace == ANDROID_NS
                            and ANDROID_ATTRIBUTE_IDS.get(key_name) == resources[key],
                            "Compiled Android attribute name/namespace mismatch")
                if value_type == 3:
                    decoded = string(value)
                    require(raw == 0xFFFFFFFF or string(raw) == decoded, "Raw/typed XML string mismatch")
                elif value_type == 0x12:
                    require(value in (0, 1, 0xFFFFFFFF), "Invalid compiled boolean")
                    decoded = "true" if value else "false"
                elif value_type in (0x10, 0x11):
                    decoded = str(value)
                else:
                    decoded = "@resource:" + str(value)
                attribute_types[full_name] = value_type
                element.set(full_name, decoded)
            metadata_name = element.get(f"{{{ANDROID_NS}}}name", "")
            if element.tag == "meta-data" and metadata_name.startswith(META_PREFIX):
                require(attribute_types.get(f"{{{ANDROID_NS}}}name") == 3
                        and attribute_types.get(f"{{{ANDROID_NS}}}value") == 3,
                        "Toolchain metadata is not a compiled string")
            if element.tag == "application":
                for key in ("hasCode", "extractNativeLibs"):
                    full_name = f"{{{ANDROID_NS}}}{key}"
                    if full_name in attribute_types:
                        require(attribute_types[full_name] == 0x12, "Compiled application flag is not boolean")
            if stack:
                stack[-1].append(element)
            else:
                require(root is None, "Multiple compiled manifest roots")
                root = element
            stack.append(element)
        elif tag == 0x103:
            require(header == 16 and size == 24 and stack, "Invalid XML end element")
            namespace, name = struct.unpack_from("<II", chunk, 16)
            require(namespace == 0xFFFFFFFF and string(name) == stack[-1].tag,
                    "Mismatched XML end element")
            stack.pop()
        else:
            raise PackageError("Unsupported compiled XML chunk")
        position += size
    require(root is not None and not stack, "Incomplete compiled manifest")
    return root


def manifest_summary(root, *, pure):
    require(root.tag == "manifest", "Missing Android manifest root")
    android = lambda name: f"{{{ANDROID_NS}}}{name}"

    def decimal(value, label, low=0, high=2147483647):
        require(type(value) is str and re.fullmatch(r"0|[1-9][0-9]*", value), f"Invalid {label}")
        return integer(int(value), low, high, label)

    version_code = decimal(root.get(android("versionCode")), "versionCode")
    major = decimal(root.get(android("versionCodeMajor"), "0"), "versionCodeMajor")
    long_code = (major << 32) | version_code
    require(1 <= long_code <= 9223372036854775807, "Invalid longVersionCode")
    version = text(root.get(android("versionName")), "versionName", maximum=64)
    require(re.fullmatch(r"[0-9][A-Za-z0-9._-]{0,63}", version), "Invalid release version")
    applications, sdks = root.findall("application"), root.findall("uses-sdk")
    require(len(applications) == 1 and len(sdks) == 1, "Ambiguous application/uses-sdk")
    sdk = {key: decimal(sdks[0].get(android(key)), key, 1, 10000)
           for key in ("minSdkVersion", "targetSdkVersion")}
    result = {"applicationId": root.get("package"), "version": version,
              "longVersionCode": str(long_code), **sdk}
    if not pure:
        return result
    require(result["applicationId"] == APPLICATION_ID and sdk["minSdkVersion"] >= 24
            and sdk["minSdkVersion"] <= 29 and sdk["targetSdkVersion"] >= 29,
            "Wrong extension identity/SDK policy")
    require(all(child.tag in {"uses-sdk", "uses-feature", "application"} for child in root)
            and all(not list(child) for child in root if child.tag != "application"),
            "Pure extension has a permission/component/unsupported manifest element")
    require(root.get(android("sharedUserId")) is None, "Pure extension requests a shared UID")
    app = applications[0]
    require(app.get(android("hasCode")) == "false" and app.get(android("extractNativeLibs")) == "true",
            "Extension must have hasCode=false and extractNativeLibs=true")
    require(all(app.get(android(name)) in (None, "false") for name in ("debuggable", "testOnly")),
            "Release extension is debuggable/testOnly")
    require(all(app.get(android(name)) is None for name in
                ("name", "backupAgent", "appComponentFactory", "classLoader", "manageSpaceActivity",
                 "zygotePreloadName", "process")), "Pure extension declares application Java/process code")
    metadata = {}
    for child in app:
        require(child.tag == "meta-data" and not list(child), "Pure extension has an Android component")
        name, value = child.get(android("name")), child.get(android("value"))
        require(type(name) is str and name.startswith(META_PREFIX), "Unexpected extension metadata")
        key = name[len(META_PREFIX):]
        require(key in META_KEYS and key not in metadata
                and child.get(android("resource")) is None, "Invalid/duplicate extension metadata")
        metadata[key] = text(value, "metadata string", maximum=16384)
    require(metadata.keys() == META_KEYS and sum(len((META_PREFIX + k + v).encode("utf-8"))
            for k, v in metadata.items()) <= 32768, "Missing/oversized extension metadata")
    result["metadata"] = metadata
    return result


def merged_manifest(data):
    require(len(data) <= (1 << 20) and b"<!DOCTYPE" not in data.upper()
            and b"<!ENTITY" not in data.upper(), "Unsafe merged XML manifest")
    try:
        return manifest_summary(ET.fromstring(data), pure=True)
    except ET.ParseError as error:
        raise PackageError("Invalid merged XML manifest") from error


def validate_manifest(value, capabilities, metadata):
    exact_keys(value, {"schema", "platform", "packageName", "languages", "toolchainVersion",
                       "capabilities", "actions", "commands", "driver", "nativeFiles", "assets", "limits"},
               label="installed manifest")
    integer(value["schema"], 1, 1, "installed manifest schema")
    require(type(value["capabilities"]) is dict
            and canonical_json(value["capabilities"]) == canonical_json(capabilities),
            "Installed manifest capability document mismatch")
    require(value["platform"] == "android" and value["packageName"] == APPLICATION_ID
            and value["languages"] == ["lua"], "Installed manifest capability/identity mismatch")
    profile = capabilities["platforms"]["android"]
    require(profile["actions"], "An extension package cannot be qualified with no Android actions")
    actions = [row["action"] for row in profile["actions"]]
    commands = {name: row["file"] for name, row in profile["commands"].items()}
    require(value["actions"] == actions and value["commands"] == commands,
            "Installed manifest action/command mismatch")
    exact_keys(value["driver"], {"file", "kind"}, label="driver")
    require(value["driver"] == {"file": DRIVER, "kind": "pie"}, "Invalid action driver")
    exact_keys(value["limits"], LIMITS, label="limits")
    for name, (low, high) in LIMITS.items():
        integer(value["limits"][name], low, high, f"limit {name}")
    require(type(value["toolchainVersion"]) is str
            and re.fullmatch(r"[\x20-\x7e]{1,128}", value["toolchainVersion"])
            and value["toolchainVersion"] == metadata["version"], "Toolchain version mismatch")
    require(metadata["protocol"] == "qfli-toolchain/1" and metadata["language"] == "lua"
            and metadata["manifest"] == "qfli-toolchain/manifest.json"
            and metadata["actions"].encode("utf-8") == canonical_json(actions)
            and metadata["commands"].encode("utf-8") == canonical_json(commands),
            "Android metadata does not match capability/installed manifest")
    require(not commands and profile["nestedPath"] is False,
            "Lua package cannot advertise command aliases or nested PATH")
    return profile


def native_inventory(package, manifest, rows):
    declared = manifest["nativeFiles"]
    require(type(declared) is list and 1 <= len(declared) <= 4096, "Invalid nativeFiles inventory")
    observed, identities = {}, {}
    for record in declared:
        exact_keys(record, {"file", "abi", "kind", "size", "sha256"}, label="NativeFile")
        abi, name, kind = record["abi"], record["file"], record["kind"]
        require(type(abi) is str and abi in ABIS and type(name) is str and NATIVE_NAME.fullmatch(name)
                and type(kind) is str and kind in {"pie", "shared", "data"}, "Invalid NativeFile identity")
        integer(record["size"], 1, 2147483648, "native size")
        require(type(record["sha256"]) is str and SHA256.fullmatch(record["sha256"]), "Invalid native hash")
        require((abi, name) not in identities, "Duplicate NativeFile")
        path = f"lib/{abi}/{name}"
        require(rows.get(path) == {"path": path, "size": record["size"], "sha256": record["sha256"]},
                "NativeFile bytes differ from APK")
        data = package.read(path, MAX_NATIVE_BYTES)
        if data.startswith(b"\x7fELF") or kind != "data":
            info = inspect_elf(data, abi, kind)
        else:
            info = {"kind": "data", "dependencies": [], "soname": None}
        identities[(abi, name)] = info
        observed[path] = {**record, "elf": info}
    require({(abi, name) for abi in ABIS for name in (DRIVER, RUNTIME)} == identities.keys(),
            "Lua package native inventory must be exactly driver plus shared runtime for both ABIs")
    require({name for name in rows if name.startswith("lib/")} == observed.keys(),
            "APK lib/* inventory differs from the declared native files")
    for abi in ABIS:
        require(identities.get((abi, DRIVER), {}).get("kind") == "pie"
                and identities.get((abi, RUNTIME), {}).get("kind") == "shared",
                "Both ABIs require a real PIE driver and the shared Lua runtime")
        require(RUNTIME in identities[(abi, DRIVER)]["dependencies"],
                "Action driver does not link the inventoried shared Lua runtime")
        for command in manifest["commands"].values():
            require(identities.get((abi, command), {}).get("kind") == "pie",
                    "Command target is not a two-ABI PIE")
    check_dependency_closure(identities)
    return observed


def _layout_path(destinations, abi, path):
    relative_path(path)
    require(type(abi) is str and abi in (*ABIS, "common") and (abi, path) not in destinations,
            "Invalid/duplicate asset destination")
    destinations.add((abi, path))


def validate_assets(package, manifest):
    assets, limits = manifest["assets"], manifest["limits"]
    exact_keys(assets, {"version", "archives", "files", "links"}, label="assets")
    require(type(assets["version"]) is str and TOKEN.fullmatch(assets["version"]), "Invalid assets version")
    for key, maximum in (("archives", 32), ("files", 100000), ("links", 4096)):
        require(type(assets[key]) is list and len(assets[key]) <= maximum, f"Invalid asset {key}")
    destinations, source_paths, archives, files_by_archive = set(), set(), {}, {}
    totals = {abi: [0, 0] for abi in ABIS}

    def source_path(value):
        relative_path(value)
        require(value.startswith("qfli-toolchain/") and value not in
                {"qfli-toolchain/manifest.json", "qfli-toolchain/capabilities.json"}
                and value not in source_paths, "Invalid/ambiguous APK asset source")
        source_paths.add(value)
        return "assets/" + value

    for record in assets["files"]:
        exact_keys(record, {"path", "size", "sha256", "abi", "source"}, label="asset file")
        require(type(record["abi"]) is str and record["abi"] in (*ABIS, "common"), "Invalid asset ABI")
        integer(record["size"], 0, 2147483648, "asset file size")
        for abi in ABIS:
            if record["abi"] in (abi, "common"):
                totals[abi][0] += record["size"]
                totals[abi][1] += 1
    for abi in ABIS:
        require(totals[abi][0] <= limits["assetBytes"] and totals[abi][1] <= limits["assetFiles"],
                "Selected ABI asset quota exceeded before ZIP decoding")

    with ExitStack() as stack:
        for record in assets["archives"]:
            exact_keys(record, {"id", "assetPath", "abi", "size", "sha256"}, label="asset archive")
            require(type(record["id"]) is str and OPAQUE_ASCII_TOKEN.fullmatch(record["id"])
                    and record["id"] not in archives and record["abi"] in (*ABIS, "common"),
                    "Invalid/duplicate asset archive")
            integer(record["size"], 1, MAX_DATA_ZIP_BYTES, "asset archive size")
            data = package.read(source_path(record["assetPath"]), MAX_DATA_ZIP_BYTES)
            require(len(data) == record["size"] and hashlib.sha256(data).hexdigest() == record["sha256"],
                    "Asset ZIP bytes differ from inventory")
            archive = stack.enter_context(CheckedZip(io.BytesIO(data)))
            archives[record["id"]] = (record, archive,
                                      {row["path"]: row for row in archive.inventory()})
            files_by_archive[record["id"]] = set()
        for record in assets["files"]:
            exact_keys(record, {"path", "size", "sha256", "abi", "source"}, label="asset file")
            _layout_path(destinations, record["abi"], record["path"])
            integer(record["size"], 0, 2147483648, "asset file size")
            require(type(record["sha256"]) is str and SHA256.fullmatch(record["sha256"]), "Invalid asset hash")
            source = record["source"]
            require(type(source) is dict, "Invalid asset source")
            if source.keys() == {"assetPath"}:
                name = source_path(source["assetPath"])
                archive = package
            else:
                exact_keys(source, {"archive", "entry"}, label="archive file source")
                require(type(source["archive"]) is str and OPAQUE_ASCII_TOKEN.fullmatch(source["archive"])
                        and source["archive"] in archives, "Unknown asset archive")
                parent, archive, inventory = archives[source["archive"]]
                name = relative_path(source["entry"])
                require(parent["abi"] == record["abi"] and name not in files_by_archive[source["archive"]],
                        "Ambiguous asset ZIP source/ABI")
                files_by_archive[source["archive"]].add(name)
                require(inventory.get(name) == {"path": name, "size": record["size"], "sha256": record["sha256"]},
                        "Asset ZIP entry bytes differ from inventory")
            require(name in archive.files, "Missing asset source member")
            value, size, prefix = hashlib.sha256(), 0, b""
            with archive.archive.open(archive.files[name]) as stream:
                for block in iter(lambda: stream.read(1 << 20), b""):
                    size += len(block)
                    require(size <= record["size"], "Asset actual byte ceiling exceeded")
                    prefix = (prefix + block[:4])[:4]
                    value.update(block)
            require(size == record["size"] and value.hexdigest() == record["sha256"],
                    "Asset actual bytes/hash mismatch")
            require(prefix != b"\x7fELF", "Executable/loadable ELF disguised as private data")
        for record in assets["links"]:
            exact_keys(record, {"path", "nativeFile", "abi"}, label="asset layout link")
            _layout_path(destinations, record["abi"], record["path"])
            require(record["abi"] in ABIS and type(record["nativeFile"]) is str
                    and any(row["abi"] == record["abi"] and row["file"] == record["nativeFile"]
                            for row in manifest["nativeFiles"]), "Layout link lacks an inventoried ABI native target")
            totals[record["abi"]][1] += 1
        for archive_id, (_, _, inventory) in archives.items():
            require(files_by_archive[archive_id] == inventory.keys(), "Uninventoried asset ZIP entry")
    for abi in ABIS:
        paths = {path for selected, path in destinations if selected in (abi, "common")}
        require(len(paths) == sum(1 for selected, _ in destinations if selected in (abi, "common")),
                "Common/ABI asset destination collision")
        for path in paths:
            require(all(str(parent) not in paths for parent in PurePosixPath(path).parents
                        if str(parent) != "."), "Asset file/directory prefix collision")
        require(totals[abi][0] <= limits["assetBytes"] and totals[abi][1] <= limits["assetFiles"],
                "Selected ABI asset quota exceeded")
    expected = {MANIFEST_MEMBER, CAPABILITIES_MEMBER} | {"assets/" + name for name in source_paths}
    require({name for name in package.files if name.startswith("assets/")} == expected,
            "Uninventoried/non-toolchain APK asset")
    return {"version": assets["version"], "selected_layouts": {
        abi: {"bytes": count[0], "files_and_links": count[1]} for abi, count in totals.items()}}


def require_native_mode(mode, kind):
    require(stat.S_ISREG(mode) and not mode & 0o7000 and not mode & 0o002,
            "Unsafe native staging file mode")
    require(kind != "pie" or mode & 0o111 != 0, "PIE staging file is not executable")


def verify_native_directory(directory, native):
    """Verify pre-package bytes/modes; this does not prove Android installer modes."""
    directory = local_path(directory)
    require(directory.is_dir(), "Missing native staging directory")
    for ancestor in (directory, *directory.parents):
        info = ancestor.lstat()
        require(not stat.S_ISLNK(info.st_mode)
                and not getattr(info, "st_file_attributes", 0) & 0x400,
                "Native staging traverses a link/reparse point")
    expected = {str(PurePosixPath(row["abi"]) / row["file"]) for row in native.values()}
    observed, result, pending = set(), [], [directory]
    while pending:
        current = pending.pop()
        for path in current.iterdir():
            info = path.lstat()
            require(not stat.S_ISLNK(info.st_mode)
                    and not getattr(info, "st_file_attributes", 0) & 0x400,
                    "Native staging contains a link/reparse point")
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
                continue
            path = regular_file(path)
            name = path.relative_to(directory).as_posix()
            require(name in expected, "Unexpected native staging file")
            abi, basename = name.split("/")
            record = native[f"lib/{abi}/{basename}"]
            mode = path.lstat().st_mode
            require_native_mode(mode, record["kind"])
            require(path.stat().st_size == record["size"] and file_digest(path) == record["sha256"],
                    "Native staging bytes differ from final APK (including strip changes)")
            observed.add(name)
            result.append({"path": name, "mode": oct(stat.S_IMODE(mode)), "sha256": record["sha256"]})
    require(observed == expected, "Missing native staging file")
    return sorted(result, key=lambda row: row["path"])


def compare_product_runtimes(native, products, *, version):
    """Compare final same-ABI runtime bytes, without claiming source/run authentication.

    Product split APK version codes are not the extension's version code. Record
    the actual product identity; never replace the byte gate with version labels.
    """
    require(type(products) is dict and products.keys() == set(ABIS), "Exactly two product APK inputs are required")
    result = []
    for abi in ABIS:
        path = regular_file(products[abi])
        with CheckedZip(path) as package:
            inventory = {row["path"]: row for row in package.inventory()}
            identity = manifest_summary(binary_manifest(package.read("AndroidManifest.xml", 1 << 20)), pure=False)
            require(identity["applicationId"] == PRODUCT_ID and identity["version"] == version,
                    "Product APK identity/version mismatch")
            actual_abis = {name.split("/")[1] for name in inventory if name.startswith("lib/")}
            require(actual_abis == {abi}, "Product comparison input is not the expected split ABI APK")
            name = f"lib/{abi}/{RUNTIME}"
            expected = native[name]
            require(inventory.get(name) == {"path": name, "size": expected["size"], "sha256": expected["sha256"]},
                    "Extension/product same-ABI Lua runtime bytes differ")
        result.append({"abi": abi, "path": name, "size": expected["size"],
                       "sha256": expected["sha256"], "product_apk": str(path), "product_identity": identity,
                       "product_apk_sha256": file_digest(path)})
    return result


def inspect_apk(apk, *, capabilities, merged_xml, version, long_version_code, products, native_dir):
    """Reusable static inspection. Hosted CLI additionally requires aapt2/zipalign."""
    apk = regular_file(apk)
    require(0 < apk.stat().st_size <= 2147483648, "Invalid APK byte count")
    require(re.fullmatch(r"[0-9][A-Za-z0-9._-]{0,63}", version) is not None
            and re.fullmatch(r"[1-9][0-9]*", long_version_code) is not None
            and (len(long_version_code) < 10
                 or len(long_version_code) == 10 and long_version_code <= "2100000000"),
            "Invalid expected version identity")
    expected_name = f"qfli-toolchain-script-{version}-android-arm64-x64.apk"
    require(apk.name == expected_name, "Unexpected universal extension APK filename")
    source = capability_document(capabilities)
    with CheckedZip(apk) as package:
        inventory = package.inventory()
        rows = {row["path"]: row for row in inventory}
        require(not any(re.search(r"(^|/)classes[0-9]*\.dex$", name, re.IGNORECASE)
                        or "flutter" in name.lower() for name in rows), "Extension contains Dex/Flutter")
        for name, info in package.files.items():
            with package.archive.open(info) as stream:
                magic = stream.read(4)
            require(magic != b"\x7fELF" or name.startswith("lib/"),
                    "ELF outside the installed native directory")
        identity = manifest_summary(binary_manifest(package.read("AndroidManifest.xml", 1 << 20)), pure=True)
        require(identity == merged_manifest(merged_xml), "Compiled/merged Android manifest mismatch")
        require(identity["version"] == version and identity["longVersionCode"] == long_version_code,
                "Extension version differs from producer source")
        metadata = identity["metadata"]
        packaged_caps = package.read(CAPABILITIES_MEMBER, 16384)
        require(packaged_caps == canonical_json(source), "Packaged capability document is not the canonical source")
        manifest_bytes = package.read(MANIFEST_MEMBER, 32 << 20)
        manifest = strict_json(manifest_bytes, maximum=32 << 20, label="installed manifest")
        profile = validate_manifest(manifest, source, metadata)
        native = native_inventory(package, manifest, rows)
        assets = validate_assets(package, manifest)
        require(metadata["assetsVersion"] == assets["version"], "Metadata assetsVersion mismatch")
    modes = verify_native_directory(native_dir, native)
    runtimes = compare_product_runtimes(native, products, version=version)
    return {"verification": "static_package_checks_passed", "apk": {
                "path": apk.name, "size": apk.stat().st_size, "sha256": file_digest(apk)},
            "identity": identity, "abis": list(ABIS), "native_files": list(native.values()),
            "assets": assets, "native_staging": modes, "runtime_equality": runtimes,
            "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
            "capabilities_sha256": hashlib.sha256(packaged_caps).hexdigest(),
            "apk_members": inventory,
            "declared_actions": [row["action"] for row in profile["actions"]],
            "declared_commands": sorted(profile["commands"]), "declared_nested_path": profile["nestedPath"],
            "source_run_attempt_authentication": "not_verified_by_static_package_inspection",
            "installed_modes": "not_run", "next_uid_execution": "not_run",
            "action_execution": "not_run", "signing": "not_verified"}


def run_tool(command):
    # Keep stdout on the runner rather than collecting an unbounded pipe in RAM.
    with tempfile.TemporaryFile() as output:
        result = subprocess.run([str(part) for part in command], check=False, stdout=output,
                                stderr=subprocess.STDOUT, timeout=120)
        require(output.tell() <= (1 << 20), "Android package tool output exceeds its bound")
        output.seek(0)
        text_output = output.read((1 << 20) + 1).decode("utf-8", errors="strict")
    require(result.returncode == 0,
            f"Android package tool failed: {Path(command[0]).name}: {text_output[-4000:]}")
    return text_output


def inspect_android_tools(apk, *, aapt2, zipalign, identity, runner=run_tool):
    aapt2, zipalign = regular_file(aapt2), regular_file(zipalign)
    badging = runner([aapt2, "dump", "badging", apk])
    package_lines = [line for line in badging.splitlines() if line.startswith("package:")]
    require(len(package_lines) == 1, "aapt2 did not identify one Android package")
    field_rows = re.findall(r"([A-Za-z][A-Za-z0-9]*)='([^']*)'", package_lines[0])
    require(len({key for key, _ in field_rows}) == len(field_rows), "Duplicate aapt2 identity field")
    fields = dict(field_rows)
    require(fields.get("name") == APPLICATION_ID and fields.get("versionName") == identity["version"]
            and fields.get("versionCode") == identity["longVersionCode"], "aapt2 package identity mismatch")
    require(not any(line.startswith(("uses-permission", "launchable-activity", "application-debuggable",
                                     "application-testOnly")) for line in badging.splitlines()),
            "aapt2 found a permission/launcher/debug extension")
    native_lines = [line for line in badging.splitlines() if line.startswith("native-code:")]
    require(len(native_lines) == 1, "aapt2 native ABI inventory is missing/ambiguous")
    abis = re.findall(r"'([^']*)'", native_lines[0])
    require(len(abis) == 2 and set(abis) == set(ABIS), "aapt2 ABI inventory mismatch")
    alignment = runner([zipalign, "-c", "-P", "16", "-v", "4", apk])
    return {"aapt2_badging": badging, "zipalign": alignment,
            "tool_sha256": {"aapt2": file_digest(aapt2), "zipalign": file_digest(zipalign)},
            "verification": "aapt2_identity_and_zipalign_checked", "signing": "not_verified"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apk", type=Path, required=True)
    parser.add_argument("--merged-manifest", type=Path, required=True)
    parser.add_argument("--capabilities", type=Path, required=True)
    parser.add_argument("--pubspec", type=Path, required=True)
    parser.add_argument("--native-dir", type=Path, required=True)
    parser.add_argument("--product-apk", action="append", required=True, metavar="ABI=PATH")
    parser.add_argument("--aapt2", type=Path, required=True)
    parser.add_argument("--zipalign", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get("GITHUB_ACTIONS") != "true":
        parser.error("Toolchain package inspection runs only in GitHub Actions")
    report = {"verification": "failed", "next_uid_execution": "not_run", "signing": "not_verified"}
    report_path = None
    try:
        products = {}
        for value in args.product_apk:
            abi, separator, path = value.partition("=")
            require(separator and abi in ABIS and abi not in products and path, "Invalid/duplicate product APK input")
            products[abi] = Path(path)
        report_path = protect_report(args.report, [args.apk, args.capabilities, args.merged_manifest,
                                     args.pubspec, args.aapt2, args.zipalign, *products.values()], args.native_dir)
        version = release_version(regular_file(args.pubspec))
        report = inspect_apk(args.apk, capabilities=read_file(args.capabilities, 16384),
                             merged_xml=read_file(args.merged_manifest, 1 << 20),
                             version=version["name"], long_version_code=version["build"],
                             products=products, native_dir=args.native_dir)
        report["android_tools"] = inspect_android_tools(
            args.apk, aapt2=args.aapt2, zipalign=args.zipalign, identity=report["identity"])
    except Exception as error:
        report.update(verification="failed", error=str(error), error_type=type(error).__name__)
        raise
    finally:
        if report_path is not None:
            report_path.parent.mkdir(parents=True, exist_ok=True)
            with report_path.open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
        print(json.dumps(report, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()

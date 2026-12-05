"""Inspect an actual Script HAP; never substitute source settings for payload proof."""
import argparse
import hashlib
import io
import json
import pathlib
import re
import struct
import urllib.parse
import urllib.request
import zipfile

from ci_toolchain_package import PackageError, canonical_json, capability_document


# Keep the package gate aligned with the symbols actually looked up by
# LuaToolchain, LuaDebugger and ScriptToolchain. A version symbol alone does not
# prove that syntax checks, cancellation, result release or debugging can start.
REQUIRED_EXPORTS = {
    "libqfli_lua.so": (
        "qfli_lua_version", "qfli_lua_run_with_token", "qfli_lua_run_with_argv",
        "qfli_lua_token_new", "qfli_lua_token_cancel", "qfli_lua_token_free",
        "qfli_lua_check", "qfli_lua_check_source", "qfli_lua_compile",
        "qfli_lua_compile_ex", "qfli_lua_free", "qfli_lua_debug_new",
        "qfli_lua_debug_resume", "qfli_lua_debug_pause", "qfli_lua_debug_stop",
        "qfli_lua_debug_free", "qfli_lua_debug_state",
        "qfli_lua_debug_set_breakpoints", "qfli_lua_debug_frame",
        "qfli_lua_debug_local", "qfli_lua_debug_output",
    ),
    "libqfli_script.so": (
        "qfli_script_token_new", "qfli_script_token_cancel",
        "qfli_script_token_free", "qfli_script_process", "qfli_script_free",
        "qfli_script_version",
    ),
}

CORE_ASSETS = (
    "assets/content/tutorials.json",
    "assets/content/examples.json",
    "assets/tutorials/lua.json",
)
OHOS_BUNDLE_NAME = "com.azurekiln.qfli.script"
OHOS_CAPABILITIES_MEMBER = "resources/rawfile/qfli-toolchain/capabilities.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def core_source_binding(root, issues):
    """Bind shared payload expectations to this app's actual local dependency."""
    config_file = root / ".dart_tool/package_config.json"
    pubspec = root / "pubspec.yaml"
    expected = root.parent / "qflistudio-core"
    binding = {"package": "qfli_studio_core", "packageConfig": str(config_file),
               "pubspec": str(pubspec), "expectedDependencyPath": "../qflistudio-core",
               "expectedRoot": str(expected), "rootUri": None,
               "resolvedRoot": None, "matched": False}
    try:
        expected = expected.resolve(strict=True)
        binding["expectedRoot"] = str(expected)
        # Deliberately accept the project's existing block dependency form only.
        # Unsupported/changed declarations fail the proof instead of silently
        # assuming that a neighboring checkout is still the built dependency.
        declaration = re.search(
            r"(?ms)^dependencies:[ \t]*\r?\n(?P<body>.*?)(?=^[^\s#]|\Z)",
            pubspec.read_text(encoding="utf-8"))
        dependencies = declaration.group("body") if declaration else ""
        core_blocks = list(re.finditer(
            r"(?m)^  qfli_studio_core:[ \t]*\r?\n"
            r"(?P<body>(?:^    [^\r\n]*(?:\r?\n|\Z)|^[ \t]*\r?\n)*)",
            dependencies))
        if (len(core_blocks) != 1 or
                len(re.findall(r"(?m)^    path:", core_blocks[0].group("body"))) != 1 or
                not re.search(
                r"(?m)^    path:[ \t]*(?:\.\./qflistudio-core|"
                r"'\.\./qflistudio-core'|\"\.\./qflistudio-core\")"
                r"[ \t]*(?:#[^\r\n]*)?\r?$", core_blocks[0].group("body"))):
            raise ValueError("pubspec must declare qfli_studio_core path ../qflistudio-core")
        config = json.loads(config_file.read_text(encoding="utf-8"))
        if not isinstance(config, dict) or config.get("configVersion") != 2:
            raise ValueError("package_config must use configVersion 2")
        packages = config.get("packages")
        if not isinstance(packages, list):
            raise ValueError("package_config packages is not a list")
        matches = [package for package in packages if isinstance(package, dict)
                   and package.get("name") == "qfli_studio_core"]
        if len(matches) != 1:
            raise ValueError("package_config must contain exactly one qfli_studio_core")
        root_uri = matches[0].get("rootUri")
        binding["rootUri"] = root_uri
        if not isinstance(root_uri, str) or not root_uri:
            raise ValueError("qfli_studio_core rootUri is missing or invalid")
        resolved_uri = urllib.parse.urlsplit(urllib.parse.urljoin(
            config_file.resolve().as_uri(), root_uri))
        if (resolved_uri.scheme != "file" or
                resolved_uri.netloc not in ("", "localhost") or
                resolved_uri.query or resolved_uri.fragment):
            raise ValueError("qfli_studio_core rootUri must resolve to a local file directory")
        resolved = pathlib.Path(urllib.request.url2pathname(resolved_uri.path)).resolve(strict=True)
        binding["resolvedRoot"] = str(resolved)
        if resolved != expected or not resolved.is_dir():
            raise ValueError("package_config qfli_studio_core root differs from the declared sibling dependency")
        binding["matched"] = True
        return resolved, binding
    except (OSError, ValueError, RuntimeError) as error:
        binding["unavailableReason"] = str(error)
        issues.append(f"Cannot bind qfli_studio_core source: {error}")
        return None, binding


def inspect_asset(archive, names, key, source, result):
    matches = [name for name in names if name.endswith("/flutter_assets/" + key)]
    receipt = {"key": key, "path": matches[0] if len(matches) == 1 else None,
               "archiveMatchCount": len(matches), "sourcePath": str(source) if source else None,
               "expectedBytes": None, "expectedSha256": None,
               "bytes": None, "sha256": None, "sourceMatches": False}
    result["assets"].append(receipt)
    if source is None:
        receipt["unavailableReason"] = "Shared source root binding is unavailable"
    else:
        try:
            source_bytes = source.read_bytes()
            receipt["expectedBytes"] = len(source_bytes)
            receipt["expectedSha256"] = digest(source_bytes)
        except OSError as error:
            receipt["unavailableReason"] = str(error)
            result["issues"].append(f"Cannot read source asset {key}: {error}")
    if len(matches) != 1:
        result["issues"].append(f"Expected one bundled asset: {key}")
        return
    data = archive.read(matches[0])
    receipt["bytes"] = len(data)
    receipt["sha256"] = digest(data)
    receipt["sourceMatches"] = receipt["expectedSha256"] == receipt["sha256"]
    if receipt["expectedSha256"] is not None and not receipt["sourceMatches"]:
        result["issues"].append(f"Stale bundled asset: {key}")


def _ohos_archive_hashes(archive):
    """Read actual members, rejecting ambiguous or unsafe package inventories."""
    members = archive.infolist()
    if len({item.filename for item in members}) != len(members):
        raise RuntimeError("OHOS package contains duplicate entries")
    if not members or archive.testzip() is not None:
        raise RuntimeError("OHOS package ZIP failed integrity check")
    hashes = {}
    for item in members:
        name = item.filename.rstrip("/") if item.is_dir() else item.filename
        path = pathlib.PurePosixPath(name)
        if (not name or path.is_absolute() or path.as_posix() != name
                or ".." in path.parts or "\\" in name or ":" in name):
            raise RuntimeError(f"Unsafe OHOS package entry: {item.filename!r}")
        if (item.external_attr >> 16) & 0o170000 == 0o120000:
            raise RuntimeError("OHOS package contains a symbolic link")
        if (path.name.lower() in ("signature", "certificate", "app-signature", "app-certificate")
                or name.upper().startswith("META-INF/")
                and name.upper().endswith((".RSA", ".DSA", ".EC", ".SF", ".P7B", ".SIG", ".CERT"))):
            raise RuntimeError("Unsigned OHOS package contains signature metadata")
        if not item.is_dir():
            with archive.open(item) as stream:
                hashes[item.filename] = hashlib.file_digest(stream, "sha256").hexdigest()
    return hashes


def _ohos_bundle_names(value):
    """Find bundleName declarations inside published APP pack.info metadata."""
    if isinstance(value, dict):
        return ([value["bundleName"]] if "bundleName" in value else []) + [
            name for child in value.values() for name in _ohos_bundle_names(child)]
    if isinstance(value, list):
        return [name for child in value for name in _ohos_bundle_names(child)]
    return []


def inspect_ohos_app(app_path, hap_path, expected_bundle_name):
    """Verify canonical capabilities and HAP payload identity, except pack.info."""
    app_path, hap_path = pathlib.Path(app_path), pathlib.Path(hap_path)

    def module_bundle_name(archive, hashes, member):
        if member not in hashes:
            raise RuntimeError(f"OHOS HAP is missing {member}")
        metadata = json.loads(archive.read(member))
        app = metadata.get("app") if isinstance(metadata, dict) else None
        name = app.get("bundleName") if isinstance(app, dict) else None
        if name != expected_bundle_name:
            raise RuntimeError(f"Unexpected OHOS bundleName in {member}: {name!r}")
        return name

    try:
        # Bind to the inspector's exact app checkout, never package-side source.
        source = pathlib.Path(__file__).resolve().parents[1] / "toolchain/capabilities.json"
        expected_capabilities = canonical_json(capability_document(source.read_bytes()))
        with zipfile.ZipFile(hap_path) as standalone:
            standalone_hashes = _ohos_archive_hashes(standalone)
            name = module_bundle_name(standalone, standalone_hashes, "module.json")
            if OHOS_CAPABILITIES_MEMBER not in standalone_hashes:
                raise RuntimeError(f"OHOS HAP is missing {OHOS_CAPABILITIES_MEMBER}")
            if (standalone.getinfo(OHOS_CAPABILITIES_MEMBER).file_size != len(expected_capabilities)
                    or standalone.read(OHOS_CAPABILITIES_MEMBER) != expected_capabilities):
                raise RuntimeError("OHOS HAP capability resource is not the canonical source document")
        with zipfile.ZipFile(app_path) as app_archive:
            app_hashes = _ohos_archive_hashes(app_archive)
            if "pack.info" not in app_hashes:
                raise RuntimeError("OHOS APP is missing pack.info")
            pack_info = json.loads(app_archive.read("pack.info"))
            identities = _ohos_bundle_names(pack_info)
            if not identities or any(value != expected_bundle_name for value in identities):
                raise RuntimeError("OHOS APP pack.info bundleName differs from the approved application")
            embedded_haps = [member for member in app_hashes if member.lower().endswith(".hap")]
            if len(embedded_haps) != 1 or any(member.lower().endswith(".hsp") for member in app_hashes):
                raise RuntimeError("OHOS APP must contain exactly one HAP and no HSP")
            embedded_name = embedded_haps[0]
            embedded_bytes = app_archive.read(embedded_name)
        with zipfile.ZipFile(io.BytesIO(embedded_bytes)) as embedded:
            embedded_hashes = _ohos_archive_hashes(embedded)
            module_bundle_name(embedded, embedded_hashes, "module.json")
            if "pack.info" not in embedded_hashes:
                raise RuntimeError("OHOS APP HAP is missing pack.info")
            embedded_pack_info = json.loads(embedded.read("pack.info"))
            embedded_identities = _ohos_bundle_names(embedded_pack_info)
            if not embedded_identities or any(value != expected_bundle_name for value in embedded_identities):
                raise RuntimeError("OHOS APP HAP pack.info bundleName differs from the approved application")
            if app_hashes["pack.info"] != embedded_hashes["pack.info"]:
                raise RuntimeError("OHOS APP and embedded HAP pack.info contents differ")
    except (OSError, zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError, KeyError,
            PackageError) as error:
        raise RuntimeError(f"Invalid OHOS HAP/APP package: {error}") from error
    # The official APP packer rewrites only this root metadata member in each HAP.
    standalone_payload = {key: value for key, value in standalone_hashes.items() if key != "pack.info"}
    embedded_payload = {key: value for key, value in embedded_hashes.items() if key != "pack.info"}
    if embedded_payload != standalone_payload:
        raise RuntimeError("OHOS APP HAP payload differs from the standalone HAP outside pack.info")
    return {
        "app": app_path.name, "app_bytes": app_path.stat().st_size,
        "app_sha256": digest(app_path.read_bytes()), "hap": hap_path.name,
        "hap_bytes": hap_path.stat().st_size, "hap_sha256": digest(hap_path.read_bytes()),
        "bundleName": name, "embedded_hap": embedded_name,
        "capabilities_sha256": standalone_hashes[OHOS_CAPABILITIES_MEMBER],
        "embedded_hap_payload_matches": True, "payload_members": len(standalone_payload),
        "payload_comparison": "all_hap_member_sha256_except_root_pack.info",
        "app_pack_info_sha256": app_hashes["pack.info"],
        "embedded_pack_info_sha256": embedded_hashes["pack.info"],
        "app_pack_info_matches_embedded_hap": True,
        "embedded_hap_bytes": len(embedded_bytes), "embedded_hap_sha256": digest(embedded_bytes),
    }


def elf_info(data):
    if data[:6] != b"\x7fELF\x02\x01":
        raise ValueError("Expected little-endian ELF64")
    kind, machine = struct.unpack_from("<HH", data, 16)
    entry, phoff, shoff = struct.unpack_from("<QQQ", data, 24)
    phsize, phnum, shsize, shnum = struct.unpack_from("<HHHH", data, 54)
    alignments = []
    for i in range(phnum):
        offset = phoff + i * phsize
        if struct.unpack_from("<I", data, offset)[0] == 1:
            alignments.append(struct.unpack_from("<Q", data, offset + 48)[0])
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, shoff + i * shsize)
                for i in range(shnum)]
    symbols = set()
    for section in sections:
        if section[1] != 11:
            continue
        strings = sections[section[6]]
        names = data[strings[4]:strings[4] + strings[5]]
        for offset in range(section[4], section[4] + section[5], section[9]):
            name, info, visibility, index = struct.unpack_from("<IBBH", data, offset)
            if index and info >> 4 in (1, 2) and (visibility & 3) in (0, 3):
                symbols.add(names[name:names.find(b"\0", name)].decode("utf-8"))
    return {"machine": machine, "type": kind, "entry": entry,
            "loadAlignments": alignments, "symbols": sorted(symbols)}


def inspect(hap, root, abis):
    result = {"hap": str(hap.resolve()), "sha256": digest(hap.read_bytes()),
              "bytes": hap.stat().st_size, "abis": abis, "libraries": [],
              "assets": [], "issues": []}
    issues = result["issues"]
    core_root, result["coreSourceBinding"] = core_source_binding(root, issues)
    machines = {"arm64-v8a": 183, "x86_64": 62}
    with zipfile.ZipFile(hap) as archive:
        names = archive.namelist()
        libraries = [name for name in names if name.startswith("libs/") and name.endswith(".so")]
        for abi in abis:
            for library in ("libflutter.so", "libqfli_lua.so", "libqfli_script.so"):
                if f"libs/{abi}/{library}" not in libraries:
                    issues.append(f"Missing {abi}/{library}")
        for name in libraries:
            data = archive.read(name)
            abi = name.split("/")[1]
            try:
                elf = elf_info(data)
                if abi not in abis or elf["machine"] != machines.get(abi):
                    issues.append(f"Wrong ABI: {name}")
                if elf["type"] != 3 or elf["entry"] != 0:
                    issues.append(f"Not a shared library: {name}")
                # Current OHOS SDK x64 Flutter/C++ binaries use 4 KiB pages.
                # Record 16 KiB compatibility separately; do not reject a valid
                # x64 emulator package using an unrelated Android ARM64 gate.
                elf["supports16KiBLoadAlignment"] = bool(elf["loadAlignments"]) and min(elf["loadAlignments"]) >= 16384
                if not elf["loadAlignments"] or min(elf["loadAlignments"]) < 4096:
                    issues.append(f"Insufficient LOAD alignment: {name}")
                required = REQUIRED_EXPORTS.get(name.rsplit("/", 1)[-1], ())
                for symbol in required:
                    if symbol not in elf["symbols"]:
                        issues.append(f"Missing symbol {symbol}: {name}")
                result["libraries"].append({"path": name, "bytes": len(data),
                                            "sha256": digest(data), **elf})
            except (ValueError, struct.error, IndexError) as error:
                issues.append(f"Invalid ELF {name}: {error}")
        local_assets = [*sorted((root / "assets/content").glob("*.json")),
                        *sorted((root / "assets/runtime").glob("*"))]
        assets = [(asset.relative_to(root).as_posix(), asset)
                  for asset in local_assets if asset.is_file()]
        assets.extend(("packages/qfli_studio_core/" + relative,
                       core_root / relative if core_root is not None else None)
                      for relative in CORE_ASSETS)
        for key, source in assets:
            inspect_asset(archive, names, key, source, result)
        modules = [name for name in names if name == "module.json"]
        if len(modules) != 1:
            issues.append("Missing module.json")
        else:
            module = json.loads(archive.read(modules[0]))
            result["bundleName"] = module.get("app", {}).get("bundleName")
            permissions = module.get("module", {}).get("requestPermissions", [])
            result["permissions"] = [item["name"] for item in permissions]
            if "ohos.permission.INTERNET" in result["permissions"]:
                issues.append("Offline package requests INTERNET")
    result["packageGatePassed"] = not issues
    result["deviceGatePassed"] = False
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("hap", type=pathlib.Path)
    parser.add_argument("--abis", default="x86_64")
    parser.add_argument("--report", required=True, type=pathlib.Path)
    args = parser.parse_args()
    report = inspect(args.hap, pathlib.Path(__file__).resolve().parents[1], args.abis.split(","))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("hap", "sha256", "abis", "issues", "packageGatePassed")}))
    raise SystemExit(0 if report["packageGatePassed"] else 1)

"""Build/test the Lua extension on hosted Linux from this job's product bytes.

Contract: Next amendment 4, `bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd`.
Amendments 1–3 remain; amendment 3 `2ceb001003b4185b01544242116bb7fb0d07e1e4`
retains the canonical capability and sealed snapshot, with amendment 2
`9e74ae678acf87573700161c38bc83e4aa09334f` as the parser/snapshot predecessor.
Amendment 4 updates token validation, not the build interface. Lua's fixed
engine `lua-5.4.8` and emitted artifact ID `lua-bytecode` already satisfy its
opaque visible-ASCII grammar; generic package validation remains owned by its
validator/test owner.

This helper is Actions-only component validation, not release provenance,
candidate/gate/promotion or a Next reusable harness. At Lua source
`4bae0e427d3748bc4b6b3b3413d94f4b24bc09ab`, hosted run `47133439307` attempt 1
passed Linux product-runtime protocol checks and Android universal extension
build/package/static inspection. Next-UID execution and runtime action
acceptance, OHOS receiver integration, and release signing/promotion remain
unverified. Existing app gates, 23 app artifact roots and downstream
verification stay authoritative and intact. This helper creates no release
record.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import tarfile
import traceback
import zipfile

import ci_app_build as app
import ci_toolchain_package as package


ROOT = Path(__file__).resolve().parents[1]
NDK_VERSION = "27.0.12077973"
CMAKE_VERSION = "3.22.1"
BUILD_TOOLS_VERSION = "36.0.0"
GRADLE_VERSION = "8.14"
GRADLE_URL = "https://services.gradle.org/distributions/gradle-8.14-bin.zip"
# Pin the acquired BIN bytes before unzip/execution. The all-ZIP digest differs
# from this BIN digest; only this recorded BIN checksum is accepted.
GRADLE_SHA256 = "61ad310d3c7d3e5da131b76bbf22b5a4c0786e9d892dae8c1658d4b484de3caa"
RUNTIME = "libqfli_lua.so"
DRIVER = "libqfli_toolchain.so"


def require(value, message):
    if not value:
        raise RuntimeError(message)


def digest(path):
    return package.file_digest(path)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def run(command, log, *, env=None, timeout=1200):
    """Keep the complete command output and propagate failure, without retries."""
    command = [str(part) for part in command]
    print("+ " + " ".join(command), flush=True)
    log.parent.mkdir(parents=True, exist_ok=True)
    result = None
    with log.open("x", encoding="utf-8") as stream:
        stream.write("Command: " + repr(command) + "\n\n")
        stream.flush()
        try:
            result = subprocess.run(command, cwd=ROOT, env=env, stdout=stream,
                                    stderr=subprocess.STDOUT, timeout=timeout, check=False)
        finally:
            stream.flush()
            output = log.read_text(encoding="utf-8", errors="replace")
            if result is None or result.returncode:
                print(output, flush=True)
            else:
                print(output[-12000:], flush=True)
    if result.returncode:
        app.annotate_command_failure(log, result.returncode, output)
        raise RuntimeError(f"Command failed ({result.returncode}); see {log.name}")
    return output.split("\n\n", 1)[1]


def source_identity():
    sha = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT, text=True).strip()
    require(re.fullmatch(r"[0-9a-f]{40}", sha), "Checkout does not identify a full source commit")
    for name in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"):
        require(re.fullmatch(r"[1-9][0-9]*", os.environ.get(name, "")), f"Missing/invalid {name}")
    return {"source_commit": sha, "github_run_id": os.environ["GITHUB_RUN_ID"],
            "github_run_attempt": os.environ["GITHUB_RUN_ATTEMPT"]}


def current_product(platform, identity):
    arch = "universal" if platform == "android" else "x86_64"
    root = ROOT / f"build/app-artifacts/app-{platform}-{arch}"
    path = package.regular_file(root / "manifest.json")
    value = json.loads(path.read_text(encoding="utf-8"))
    wanted = {**identity, "platform": platform, "architecture": arch,
              "status": "passed", "application_package": True,
              "verification": "release_compiled_and_package_inspected",
              "core_commit": app.CORE_COMMIT, "entrypoint": "lib/main.dart", "build_mode": "release"}
    require(all(value.get(key) == expected for key, expected in wanted.items()),
            "Product manifest differs from the active checkout/run/attempt or did not pass")
    receipts = value.get("packages")
    require(type(receipts) is list and receipts, "Product has no package receipts")
    names = [row.get("path") for row in receipts]
    require(all(type(name) is str for name in names) and len(set(names)) == len(names),
            "Ambiguous product package receipts")
    for receipt in receipts:
        name = package.relative_path(receipt["path"])
        require(name.startswith("packages/"), "Product receipt is outside packages")
        file = package.regular_file(root / name)
        require(type(receipt.get("bytes")) is int and receipt["bytes"] > 0
                and file.stat().st_size == receipt["bytes"] and digest(file) == receipt.get("sha256"),
                "Current product package bytes differ from its receipt")
    return root, value


def required_exports():
    path = package.regular_file(ROOT / "native/toolchain/required-lua-symbols.txt")
    raw = path.read_bytes()
    names = raw.decode("ascii", errors="strict").splitlines()
    require(len(names) == 24 and names == sorted(set(names))
            and all(re.fullmatch(r"lua[A-Za-z0-9_]+", name) for name in names),
            "Required Lua API symbol input is not the reviewed sorted 24-symbol contract")
    return names, {"path": path.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(raw).hexdigest()}


def verify_exports(runtime, nm, readelf, reports, label):
    names, source = required_exports()
    output = run([nm, "-D", "--defined-only", "--format=posix", runtime], reports / f"{label}-nm.log")
    nm_functions = set()
    for line in output.splitlines():
        fields = line.split()
        if len(fields) >= 2 and fields[1] == "T":
            name = fields[0]
            if "@@" in name:
                name = name.split("@@", 1)[0]
            if "@" not in name:
                nm_functions.add(name)
    details = run([readelf, "--wide", "--dyn-syms", runtime], reports / f"{label}-dynsym.log")
    strong_functions = set()
    for line in details.splitlines():
        fields = line.split()
        # Num Value Size Type Bind Vis Ndx Name [version index]. Require a
        # strong defined function, not UND, WEAK, LOCAL, hidden or IFUNC.
        if (len(fields) >= 8 and re.fullmatch(r"[0-9]+:", fields[0])
                and fields[3:6] == ["FUNC", "GLOBAL", "DEFAULT"]
                and re.fullmatch(r"[1-9][0-9]*", fields[6])):
            name = fields[7]
            if "@@" in name:
                name = name.split("@@", 1)[0]
            if "@" not in name:
                strong_functions.add(name)
    observed = nm_functions & strong_functions
    missing = set(names) - observed
    require(not missing, f"Final runtime lacks strong defined/default-visible Lua functions: {sorted(missing)}")
    run([readelf, "--wide", "--file-header", "--program-headers", "--dynamic", runtime],
        reports / f"{label}-readelf.log")
    # Keep the existing product bridge/debugger/export contract as well.
    app.require_exports(observed, "lua")
    return {"required_symbols": names, "symbol_contract": source, "runtime_sha256": digest(runtime),
            "defined_function_count": len(observed),
            "verification": "required_global_default_defined_function_exports_present"}


def sdk_tool(path, sdk_root):
    """Validate an SDK-owned executable while preserving its invocation alias."""
    sdk_root = Path(sdk_root).resolve(strict=True)
    path = Path(path).absolute()
    resolved = path.resolve(strict=True)
    require(path.is_relative_to(sdk_root) and resolved.is_relative_to(sdk_root)
            and resolved.is_file() and stat.S_ISREG(resolved.stat().st_mode)
            and os.access(resolved, os.X_OK),
            "Android SDK tool is not an executable regular file contained by the configured SDK")
    # LLVM dispatches llvm-readelf versus llvm-readobj by the invoked basename.
    return path


def native_input(path, label):
    """Reject a link or reparse point anywhere in a staged native input path.

    Gradle stages these bytes with NOFOLLOW semantics; the visual inspection
    step applies the same rule so a link can never smuggle foreign bytes into
    the package build.
    """
    path = Path(path)
    for candidate in (path, *path.parents):
        info = os.lstat(candidate)
        require(not stat.S_ISLNK(info.st_mode)
                and not getattr(info, "st_file_attributes", 0) & 0x400,
                f"Staged {label} traverses a link or reparse point")
    require(stat.S_ISREG(os.lstat(path).st_mode), f"Staged {label} is not a regular file")
    return path


def clean_environment(*runtime_dirs):
    """Drop inherited loader/Lua overrides, then bind only reviewed runtime dirs."""
    env = os.environ.copy()
    for name in ("LD_PRELOAD", "LD_LIBRARY_PATH", "LUA_INIT", "LUA_INIT_5_4", "LUA_PATH", "LUA_CPATH"):
        env.pop(name, None)
    dirs = [Path(value) for value in runtime_dirs]
    if dirs:
        for directory in dirs:
            require(directory.is_absolute() and directory.is_dir(),
                    "Loader directory must be an existing absolute directory")
        # The runtime's own directory is first, then the bundle root, so
        # by-name bundle dependencies also resolve from the same product build.
        env["LD_LIBRARY_PATH"] = os.pathsep.join(str(directory) for directory in dirs)
        env["LD_BIND_NOW"] = "1"
    return env


def host(output, report, identity):
    reports = output / "reports"
    product_root, product = current_product("linux", identity)
    # Bind the runtime that this attempt actually published, not a rebuild of it.
    bundle = ROOT / "build/linux/x64/release/bundle"
    bundle_runtime = package.regular_file(bundle / "lib" / RUNTIME)
    runtime, runtime_binding = product_runtime(
        product_root, product, "packages/qfliscript-linux-x86_64.tar.gz",
        "bundle/lib/" + RUNTIME, reports, bundle_runtime)
    archive = product_root / "packages/qfliscript-linux-x86_64.tar.gz"
    app.inspect_elf(runtime.read_bytes(), "x86_64")
    nm, readelf, cmake, ctest, ninja = (shutil.which(name) for name in
                                         ("nm", "readelf", "cmake", "ctest", "ninja"))
    require(all((nm, readelf, cmake, ctest, ninja)), "Missing hosted native tools")
    report["runtime"] = verify_exports(runtime, nm, readelf, reports, "host-runtime")
    report["product"] = {"manifest_sha256": digest(product_root / "manifest.json"),
                         "archive_sha256": digest(archive), "runtime_sha256": digest(runtime),
                         "runtime_member": runtime_binding,
                         "bundle_runtime_sha256": digest(bundle_runtime),
                         "flutter": product["flutter"]}
    env = clean_environment(runtime.parent, bundle)
    require(env["LD_LIBRARY_PATH"].split(os.pathsep)[0] == str(runtime.parent),
            "Host loader environment does not start with the product runtime directory")
    report["loader_environment"] = {
        "LD_LIBRARY_PATH": env["LD_LIBRARY_PATH"], "LD_BIND_NOW": env["LD_BIND_NOW"],
        "verification": "inherited_loader_and_lua_overrides_removed_then_bundle_dirs_bound"}
    build = ROOT / "build/toolchain-build/host"
    require(not build.exists(), "Refusing to reuse host toolchain build output")
    run([cmake, "--version"], reports / "cmake-version.log", env=env)
    run([cmake, "-S", ROOT / "native/toolchain", "-B", build, "-G", "Ninja",
         "-DCMAKE_MAKE_PROGRAM=" + ninja,
         "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_C_COMPILER=clang", "-DQFLI_TOOLCHAIN_HOST_TEST=ON",
         "-DQFLI_LUA_RUNTIME=" + str(runtime)], reports / "host-configure.log", env=env)
    run([cmake, "--build", build, "--parallel", "2", "--target", "qfli_toolchain", "qfli_toolchain_protocol_test"],
        reports / "host-build.log", env=env)
    driver = package.regular_file(build / DRIVER)
    header = driver.read_bytes()[:64]
    require(len(header) == 64 and header[:7] == b"\x7fELF\x02\x01\x01"
            and struct.unpack_from("<HH", header, 16) == (3, 62)
            and struct.unpack_from("<Q", header, 24)[0] != 0,
            "Hosted driver is not a genuine x86_64 PIE image")
    details = run([readelf, "--wide", "--file-header", "--program-headers", "--dynamic", driver],
                  reports / "host-driver-readelf.log", env=env)
    require(re.search(r"\(NEEDED\).*\[libqfli_lua\.so\]", details)
            and re.search(r"\(FLAGS_1\).*\bPIE\b", details), "Host driver lacks runtime/PIE dynamic identity")
    run([ctest, "--test-dir", build, "--output-on-failure", "--timeout", "120", "--no-tests=error",
         "-R", "^qfli_toolchain_protocol$", "--output-junit", reports / "protocol-ctest.xml"],
        reports / "protocol-ctest.log", env=env)
    run([sys.executable, "-B", ROOT / "native/toolchain/test_driver.py", "--driver", driver, "-v"],
        reports / "driver-tests.log", env=env, timeout=600)
    report.update(verification="host_protocol_and_driver_tests_passed", host_tests="passed",
                  driver={"sha256": digest(driver), "runtime_sha256": digest(runtime)},
                  android_execution="not_run", next_uid_execution="not_run")


def product_runtime(product_root, product, member, tar_member, reports, bundle_runtime):
    """Return the exact runtime bytes this attempt published, never a rebuild.

    The receipt vouches for the archive file (already checked by
    current_product). This function binds the archive's runtime member byte for
    byte to the on-disk bundle runtime the driver will link, so a rebuild,
    restrip or substitute runtime cannot stand in for the published product.
    """
    archive = package.regular_file(product_root / member)
    receipts = {row["path"]: row for row in product["packages"]}
    require(member in receipts, "Product archive is absent from this attempt's receipts")
    require(receipts[member]["bytes"] == archive.stat().st_size
            and receipts[member]["sha256"] == digest(archive),
            "Product archive bytes differ from its receipt")
    with tarfile.open(archive, "r:gz") as payload:
        members = [item for item in payload if item.name == tar_member]
        require(len(members) == 1 and members[0].isfile(),
                "Current Linux product archive lacks exactly one runtime member")
        size = members[0].size
        require(0 < size <= package.MAX_NATIVE_BYTES, "Product runtime member has an invalid size")
        with payload.extractfile(members[0]) as stream:
            data = stream.read(size + 1)
    require(len(data) == size, "Product archive member is not the exact byte count")
    member_digest = hashlib.sha256(data).hexdigest()
    bundle = package.regular_file(bundle_runtime)
    require(bundle.stat().st_size == size and digest(bundle) == member_digest,
            "Host runtime differs from this attempt's final product archive")
    extracted = reports / "product-runtime" / Path(tar_member).name
    extracted.parent.mkdir(parents=True, exist_ok=True)
    with extracted.open("xb") as stream:
        stream.write(data)
    extracted.chmod(0o644)
    native_input(extracted, "product runtime")
    require(digest(extracted) == member_digest,
            "Extracted product runtime changed after materialisation")
    return extracted, {"member": tar_member, "bytes": size, "sha256": member_digest,
                       "archive_sha256": digest(archive),
                       "verification": "archive_member_equals_bundle_runtime_bytes"}


def gradle_version(output, home):
    """Record this runner's real `gradle --version` text.

    No row caption or ordering is assumed. Every `Caption: value` row stays
    verbatim in the report, so the actual Gradle 8.14 fields are the evidence.
    Only the build version is asserted here; the JDK binding belongs to
    bind_jvm_rows(), which resolves the rows this run actually printed.
    """
    version = re.search(r"(?m)^Gradle ([0-9][0-9A-Za-z.+-]*)[ \t]*$", output)
    require(version is not None and version.group(1) == GRADLE_VERSION,
            "Unexpected Gradle runtime version")
    rows = {}
    for caption, value in re.findall(
            r"(?m)^([A-Za-z][A-Za-z0-9 _-]{0,39}):[ \t]*(\S.*?)[ \t]*$", output):
        rows.setdefault(caption, []).append(value)
    return {"reported_version": version.group(1),
            "launcher_and_daemon_rows": {caption: values for caption, values in rows.items()
                                         if "JVM" in caption},
            "reported_rows": rows, "version_output": output.strip(),
            "version_output_source": "verbatim this runner's gradle --version",
            "requested_java_home": str(home)}


def jvm_row_location(row):
    """Return the absolute location a captured JVM row names, if it names one.

    Gradle may print either a JDK home directory or the `java` executable path,
    and only this run's own text is authoritative. A leading token the platform
    treats as absolute is returned as-is; no separator, suffix or parenthetical
    layout is assumed.
    """
    token = row.split(" (", 1)[0].strip()
    return Path(token) if token and os.path.isabs(token) else None


def bind_jvm_rows(facts, home, java):
    """Bind every JVM row that names an absolute location to this exported JDK.

    Gradle's caption set and row layout are whatever this run printed, so the
    rows are read from the captured text. A row may name the JDK home or its
    `java` executable; both forms bind by file identity, and a home-only row is
    compared as a directory so the two forms are never conflated. Any mismatch
    is a hard failure. When the output carries no absolute location at all, this
    records that truthfully instead of inventing a format nobody verified.
    """
    rows = facts["launcher_and_daemon_rows"]
    bound, absolute_rows = {}, 0
    for caption, values in rows.items():
        for value in values:
            reported = jvm_row_location(value)
            if reported is None:
                continue
            absolute_rows += 1
            if reported.is_file() and reported.name == "java":
                require(os.path.samefile(reported, java),
                        f"Gradle '{caption}' names a different JDK than JAVA_HOME")
            elif (reported / "bin" / "java").is_file():
                require(os.path.samefile(reported / "bin" / "java", java),
                        f"Gradle '{caption}' names a different JDK than JAVA_HOME")
            else:
                require(reported.is_dir()
                        and os.path.realpath(reported) == os.path.realpath(home),
                        f"Gradle '{caption}' does not resolve to JAVA_HOME")
            bound[caption] = str(reported)
    if not absolute_rows:
        return {"rows": {}, "absolute_home_rows": 0,
                "verification": "gradle_version_output_reported_no_absolute_jvm_home"}
    return {"rows": bound, "absolute_home_rows": absolute_rows,
            "verification": "every_absolute_gradle_jvm_row_resolves_to_the_exported_java_home"}


def java_home():
    """Resolve the hosted JDK selected by setup-java; never fall back to PATH Java."""
    value = os.environ.get("JAVA_HOME", "")
    home = Path(value)
    require(home.is_absolute() and home.is_dir(), "Missing explicit hosted JAVA_HOME")
    home = home.resolve(strict=True)
    executable = home / "bin/java"
    resolved = executable.resolve(strict=True)
    require(resolved.is_relative_to(home) and resolved.is_file()
            and stat.S_ISREG(resolved.stat().st_mode),
            "JAVA_HOME/bin/java is not a regular file contained by JAVA_HOME")
    return home, resolved


def provision_android(output, report):
    reports = output / "reports"
    sdk = Path(os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT", ""))
    require(sdk.is_absolute() and sdk.is_dir(), "Missing explicit Android SDK")
    sdk = Path(os.path.realpath(sdk))
    home, java = java_home()
    sdkmanager = sdk_tool(sdk / "cmdline-tools/latest/bin/sdkmanager", sdk)
    run([sdkmanager, "--sdk_root=" + str(sdk), "platforms;android-36", "build-tools;" + BUILD_TOOLS_VERSION,
         "cmake;" + CMAKE_VERSION, "ndk;" + NDK_VERSION], reports / "android-sdk-packages.log", timeout=1200)
    ndk = sdk / "ndk" / NDK_VERSION
    metadata = package.read_file(ndk / "source.properties", 65536).decode("utf-8")
    revision = re.search(r"(?m)^Pkg\.Revision\s*=\s*(.+?)\s*$", metadata)
    require(revision is not None and revision.group(1) == NDK_VERSION,
            "Product NDK differs from the pinned revision")
    (reports / "ndk-source.properties").write_text(metadata, encoding="utf-8")
    tools = ndk / "toolchains/llvm/prebuilt/linux-x86_64/bin"
    cmake = sdk_tool(sdk / "cmake" / CMAKE_VERSION / "bin/cmake", sdk)
    ninja = sdk_tool(sdk / "cmake" / CMAKE_VERSION / "bin/ninja", sdk)
    nm, readelf = (sdk_tool(tools / name, sdk) for name in ("llvm-nm", "llvm-readelf"))
    # No existing wrapper is assumed and no floating Gradle setup action is used.
    run_id, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
    scratch = Path(os.environ["RUNNER_TEMP"]) / f"qfli-toolchain-gradle-{run_id}-{attempt}"
    scratch.mkdir(parents=True, exist_ok=False)
    archive = scratch / f"gradle-{GRADLE_VERSION}-bin.zip"
    run(["curl", "--fail", "--show-error", "--location", "--proto", "=https", "--proto-redir", "=https",
         "--max-time", "600", GRADLE_URL, "--output", archive], reports / "gradle-download.log")
    require(digest(archive) == GRADLE_SHA256, "Gradle distribution SHA-256 mismatch")
    with zipfile.ZipFile(archive) as payload:
        names = payload.namelist()
        require(len(names) == len(set(names)) and names, "Ambiguous Gradle distribution ZIP")
        for info in payload.infolist():
            name = info.filename.rstrip("/")
            package.relative_path(name)
            mode = info.external_attr >> 16
            require(name.startswith("gradle-8.14/") or name == "gradle-8.14", "Unexpected Gradle distribution root")
            require(stat.S_IFMT(mode) in (0, stat.S_IFREG, stat.S_IFDIR), "Nonregular Gradle distribution member")
    run(["unzip", "-q", archive, "-d", scratch], reports / "gradle-extract.log")
    gradle = package.regular_file(scratch / "gradle-8.14/bin/gradle")
    java_env = clean_environment()
    java_env["JAVA_HOME"] = str(home)
    java_env["PATH"] = str(java.parent) + os.pathsep + java_env.get("PATH", "")
    java_output = run([java, "-version"], reports / "java-version.log", env=java_env)
    java_version = next((line.strip() for line in java_output.splitlines() if line.strip()), "")
    require(re.search(r'^(?:openjdk|java) version "17(?:\.[0-9]+)', java_version)
            or re.search(r"^openjdk 17(?:\.[0-9]+)", java_version),
            "JAVA_HOME/bin/java is not JDK 17")
    version_output = run([gradle, "--version"], reports / "gradle-version.log", env=java_env)
    gradle_facts = gradle_version(version_output, home)
    jvm_binding = bind_jvm_rows(gradle_facts, home, java)
    report["tools"] = {
        "sdk_root": str(sdk),
        "build_tools": BUILD_TOOLS_VERSION,
        "ndk": {"revision": NDK_VERSION, "llvm_tools": str(tools)},
        "cmake": {"version": CMAKE_VERSION, "path": str(cmake)},
        "gradle": {"version": GRADLE_VERSION, "distribution_url": GRADLE_URL,
                   "distribution_sha256": digest(archive), **gradle_facts, "jvm_binding": jvm_binding},
        "java": {"java_home": str(home), "executable": str(java), "version": java_version,
                 "version_source": "JAVA_HOME/bin/java -version"},
        "java_home_binding": "JAVA_HOME and -Dorg.gradle.java.home use the one resolved JDK 17 home",
    }
    return {"sdk": sdk, "ndk": ndk, "cmake": cmake, "ninja": ninja, "nm": nm,
            "readelf": readelf, "gradle": gradle, "gradle_env": java_env, "jdk_home": home}


def export_toolchain(gradle, env, jdk_home, reports):
    """Run the isolated export with the single resolved JDK bound twice."""
    require(env.get("JAVA_HOME") == str(jdk_home),
            "Gradle environment lost its JAVA_HOME binding")
    run([gradle, "-Dorg.gradle.java.home=" + str(jdk_home),
         "--project-dir", ROOT / "android/toolchain",
         "--no-daemon", "--stacktrace", "exportToolchainRelease"],
        reports / "android-gradle-export.log", env=env, timeout=1800)


def android(output, report, identity):
    reports = output / "reports"
    product_root, product = current_product("android", identity)
    provision = provision_android(output, report)
    sdk, ndk = provision["sdk"], provision["ndk"]
    cmake, ninja = provision["cmake"], provision["ninja"]
    nm, readelf = provision["nm"], provision["readelf"]
    gradle, gradle_env, jdk_home = provision["gradle"], provision["gradle_env"], provision["jdk_home"]
    staging = ROOT / "build/toolchain-inputs/jniLibs"
    require(not staging.exists(), "Refusing to reuse native toolchain staging")
    staging.mkdir(parents=True)
    products, natives, symbols = {}, {}, []
    for abi in package.ABIS:
        apk = package.regular_file(product_root / f"packages/app-{abi}-release.apk")
        products[abi] = apk
        require(any(row["path"] == f"packages/{apk.name}" for row in product["packages"]),
                "Product split APK is absent from this attempt's package receipts")
        member = f"lib/{abi}/{RUNTIME}"
        with package.CheckedZip(apk) as payload:
            data = payload.read(member, package.MAX_NATIVE_BYTES)
        info = package.inspect_elf(data, abi, "shared")
        stage = staging / abi
        stage.mkdir()
        runtime = stage / RUNTIME
        with runtime.open("xb") as stream:
            stream.write(data)
        runtime.chmod(0o644)
        native_input(runtime, "runtime")
        require(digest(runtime) == hashlib.sha256(data).hexdigest(),
                "Staged runtime bytes differ from the product split APK member")
        symbols.append({"abi": abi, **verify_exports(runtime, nm, readelf, reports, abi + "-runtime")})
        build = ROOT / "build/toolchain-build" / ("android-" + abi)
        require(not build.exists(), "Refusing to reuse Android driver build output")
        env = clean_environment()
        run([cmake, "-S", ROOT / "native/toolchain", "-B", build, "-G", "Ninja",
             "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_MAKE_PROGRAM=" + str(ninja),
             "-DCMAKE_TOOLCHAIN_FILE=" + str(ndk / "build/cmake/android.toolchain.cmake"),
             "-DANDROID_ABI=" + abi, "-DANDROID_PLATFORM=android-24",
             "-DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON", "-DQFLI_LUA_RUNTIME=" + str(runtime)],
            reports / f"{abi}-configure.log", env=env)
        run([cmake, "--build", build, "--parallel", "2", "--target", "qfli_toolchain"],
            reports / f"{abi}-build.log", env=env)
        built = package.regular_file(build / DRIVER)
        driver_info = package.inspect_elf(built.read_bytes(), abi, "pie")
        require(driver_info["search_paths"] == [] and RUNTIME in driver_info["dependencies"],
                "Android driver must link the imported runtime without RPATH/RUNPATH")
        run([readelf, "--wide", "--file-header", "--program-headers", "--dynamic", "--dyn-syms", built],
            reports / f"{abi}-driver-readelf.log", env=env)
        destination = stage / DRIVER
        with built.open("rb") as source, destination.open("xb") as target:
            shutil.copyfileobj(source, target)
        destination.chmod(0o755)
        native_input(destination, "driver")
        require(digest(runtime) == hashlib.sha256(data).hexdigest(),
                "Imported runtime changed while building the driver")
        natives[(abi, RUNTIME)] = info
        natives[(abi, DRIVER)] = driver_info
    package.check_dependency_closure(natives)
    export_toolchain(gradle, gradle_env, jdk_home, reports)
    version = package.release_version(ROOT / "pubspec.yaml")["name"]
    exports = ROOT / "android/toolchain/build/outputs/qfli-toolchain"
    apk = package.regular_file(exports / f"qfli-toolchain-script-{version}-android-arm64-x64.apk")
    package_report = reports / "package-inspection.json"
    command = [sys.executable, "-B", ROOT / "tools/ci_toolchain_package.py", "--apk", apk,
               "--merged-manifest", exports / "AndroidManifest.xml", "--capabilities", ROOT / "toolchain/capabilities.json",
               "--pubspec", ROOT / "pubspec.yaml", "--native-dir", staging,
               "--aapt2", sdk / "build-tools" / BUILD_TOOLS_VERSION / "aapt2",
               "--zipalign", sdk / "build-tools" / BUILD_TOOLS_VERSION / "zipalign", "--report", package_report]
    for abi, product_apk in products.items():
        command += ["--product-apk", abi + "=" + str(product_apk)]
    run(command, reports / "package-inspection.log", env=clean_environment(), timeout=600)
    inspection = json.loads(package_report.read_text(encoding="utf-8"))
    require(inspection.get("verification") == "static_package_checks_passed"
            and inspection.get("android_tools", {}).get("verification") == "aapt2_identity_and_zipalign_checked",
            "Extension package inspection did not pass")
    # Retain the unsigned bytes under a validation-only path, never packages/ or
    # a candidate/final artifact selector. No source release entry is created.
    retained = output / "validation-only" / apk.name
    retained.parent.mkdir()
    with apk.open("rb") as source, retained.open("xb") as target:
        shutil.copyfileobj(source, target)
    require(digest(retained) == inspection["apk"]["sha256"], "Retained validation APK differs from inspected bytes")
    report.update(verification="android_universal_compiled_and_statically_inspected",
                  runtime_symbols=symbols, product_manifest_sha256=digest(product_root / "manifest.json"),
                  staging={"root": staging.relative_to(ROOT).as_posix(),
                           "runtimes": {abi: digest(staging / abi / RUNTIME) for abi in package.ABIS},
                           "verification": "exact_product_split_apk_member_bytes_without_restrip"},
                  validation_apk={"path": retained.relative_to(output).as_posix(), "sha256": digest(retained),
                                  "bytes": retained.stat().st_size},
                  package_report_sha256=digest(package_report), android_execution="not_run",
                  next_uid_execution="not_run", signing="unsigned_not_official")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("host", "android"))
    args = parser.parse_args()
    if os.environ.get("GITHUB_ACTIONS") != "true" or sys.platform != "linux":
        parser.error("Toolchain builds/tests run only on GitHub-hosted Linux runners")
    output = ROOT / "build/toolchain-validation" / args.command
    require(not output.exists(), "Refusing to reuse validation evidence; use a fresh runner checkout")
    output.mkdir(parents=True)
    report = {"verification": "failed", "scope": "nonpromotable_validation_only", "command": args.command,
              "source_commit": None, "host_tests": "not_run", "android_execution": "not_run",
              "next_uid_execution": "not_run", "release_eligible": False, "signing": "not_verified"}
    try:
        identity = source_identity()
        report.update(identity)
        {"host": host, "android": android}[args.command](output, report, identity)
    except Exception as error:
        report.update(verification="failed", error=str(error), error_type=type(error).__name__)
        failure = output / "reports/failure.txt"
        failure.parent.mkdir(parents=True, exist_ok=True)
        failure.write_text(traceback.format_exc(), encoding="utf-8")
        app.annotate_command_failure(failure, 1, traceback.format_exc())
        raise
    finally:
        write_json(output / "validation.json", report)
        paths = sorted(path for path in output.rglob("*") if path.is_file() and path.name != "SHA256SUMS")
        (output / "SHA256SUMS").write_text("".join(
            f"{digest(path)}  {path.relative_to(output).as_posix()}\n" for path in paths), encoding="utf-8")
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
                stream.write(f"## Lua toolchain validation: {args.command}\n\n"
                             f"Source: `{report['source_commit']}`. Result: `{report['verification']}`.\n\n"
                             "Validation only; release eligibility false. Next-UID/device execution not run.\n")


if __name__ == "__main__":
    main()

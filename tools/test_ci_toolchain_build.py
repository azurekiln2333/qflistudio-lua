"""Hosted-only boundary regressions for the Lua toolchain build wiring.

Fixtures are temporary text/ZIP/tar data. Tests mock external tools and never
build, install, download, or inspect a real product payload.
"""

import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import ci_app_build as app
import ci_toolchain_build as ci


HOSTED = os.environ.get("GITHUB_ACTIONS") == "true" and os.name == "posix"
RUNTIME = "libqfli_lua.so"
DRIVER = "libqfli_toolchain.so"

# Synthetic sample for the parser only. Actual Gradle 8.14 rows are whatever the
# hosted job prints; that verbatim text lands in reports/gradle-version.log and in
# report.tools.gradle.version_output. No row format is asserted as canonical.
GRADLE_VERSION_OUTPUT = """\
------------------------------------------------------------
Gradle 8.14
------------------------------------------------------------

Build time:   2025-04-11 13:45:00 UTC
Revision:     0000000000000000000000000000000000000000

Kotlin:       2.0.21
Groovy:       3.0.17
Ant:          Apache Ant(TM) version 1.10.15 compiled on August 25 2024
Launcher JVM:  17.0.15 (Eclipse Adoptium 17.0.15+6)
Daemon JVM:    /opt/hostedtoolcache/Java_Temurin-Hotspot_jdk/17.0.15-6/x64 (no JDK specified, JAVA_HOME is set)
OS:            Linux 6.8.0-1021-azure amd64
"""


@unittest.skipUnless(HOSTED, "toolchain build wiring tests run only on hosted POSIX runners")
class ToolchainBuildBoundaryTests(unittest.TestCase):
    def product_fixture(self, root, platform="linux", *, identity=None, package_bytes=b"product-package"):
        identity = identity or {"source_commit": "a" * 40, "github_run_id": "12345",
                                "github_run_attempt": "1"}
        arch = "universal" if platform == "android" else "x86_64"
        product_root = root / f"build/app-artifacts/app-{platform}-{arch}"
        packages = product_root / "packages"
        packages.mkdir(parents=True)
        filename = "qfliscript-linux-x86_64.tar.gz" if platform == "linux" else "app-arm64-v8a-release.apk"
        payload = packages / filename
        payload.write_bytes(package_bytes)
        manifest = {
            **identity,
            "platform": platform,
            "architecture": arch,
            "status": "passed",
            "application_package": True,
            "verification": "release_compiled_and_package_inspected",
            "core_commit": app.CORE_COMMIT,
            "entrypoint": "lib/main.dart",
            "build_mode": "release",
            "packages": [{"path": f"packages/{filename}", "bytes": len(package_bytes),
                          "sha256": hashlib.sha256(package_bytes).hexdigest()}],
        }
        (product_root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return product_root, payload, manifest, identity

    def rewrite_linux_archive(self, product_root, archive_path, manifest, runtime_bytes):
        """Replace the fixture archive and rebind the receipt to its actual bytes."""
        with tarfile.open(archive_path, "w:gz") as archive:
            info = tarfile.TarInfo(f"bundle/lib/{RUNTIME}")
            info.size = len(runtime_bytes)
            archive.addfile(info, io.BytesIO(runtime_bytes))
        # The receipt must describe the bytes that are actually present, so the
        # product gate passes and the runtime comparison is what fails.
        contents = archive_path.read_bytes()
        manifest["packages"] = [{"path": f"packages/{archive_path.name}",
                                 "bytes": len(contents),
                                 "sha256": hashlib.sha256(contents).hexdigest()}]
        (product_root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def test_failed_command_prints_full_output_before_long_tail_and_still_raises(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory).resolve() / "reports/failed-command.log"
            cause = "What went wrong: synthetic Gradle task failure"
            payload = cause + "\n" + "trailing diagnostic output\n" * 600
            self.assertNotIn(cause, payload[-12000:])
            console = io.StringIO()

            def failed_command(command, **kwargs):
                kwargs["stdout"].write(payload)
                return ci.subprocess.CompletedProcess(command, 7)

            with patch.object(ci.subprocess, "run", side_effect=failed_command) as run, \
                    patch.object(app, "annotate_command_failure") as annotate, \
                    patch.object(ci.sys, "stdout", console):
                with self.assertRaisesRegex(RuntimeError, r"Command failed \(7\); see failed-command\.log"):
                    ci.run(["fixture-command", "--fixture"], log, timeout=37)
            saved = log.read_text(encoding="utf-8")
            self.assertEqual(saved, "Command: ['fixture-command', '--fixture']\n\n" + payload)
            self.assertEqual(console.getvalue(), "+ fixture-command --fixture\n" + saved + "\n")
            self.assertIn(cause, console.getvalue())
            annotate.assert_called_once_with(log, 7, saved)
            run.assert_called_once()
            self.assertEqual(run.call_args.kwargs["stderr"], ci.subprocess.STDOUT)
            self.assertEqual(run.call_args.kwargs["timeout"], 37)
            self.assertIs(run.call_args.kwargs["check"], False)

    def test_successful_command_prints_only_bounded_tail_but_retains_full_output(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory).resolve() / "reports/successful-command.log"
            early = "early successful command output"
            payload = early + "\n" + "successful trailing output\n" * 600
            self.assertNotIn(early, payload[-12000:])
            console = io.StringIO()

            def successful_command(command, **kwargs):
                kwargs["stdout"].write(payload)
                return ci.subprocess.CompletedProcess(command, 0)

            with patch.object(ci.subprocess, "run", side_effect=successful_command) as run, \
                    patch.object(app, "annotate_command_failure") as annotate, \
                    patch.object(ci.sys, "stdout", console):
                output = ci.run(["fixture-command", "--fixture"], log)
            saved = log.read_text(encoding="utf-8")
            self.assertEqual(saved, "Command: ['fixture-command', '--fixture']\n\n" + payload)
            self.assertEqual(output, payload)
            self.assertEqual(console.getvalue(), "+ fixture-command --fixture\n" + saved[-12000:] + "\n")
            self.assertNotIn(early, console.getvalue())
            annotate.assert_not_called()
            run.assert_called_once()

    def test_export_filter_accepts_only_exact_strong_default_defined_functions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            runtime = root / RUNTIME
            runtime.write_bytes(b"synthetic runtime input")
            required = ["lua_gettop", "lua_pushvalue"]
            nm = "lua_gettop T 0000000000001000 10\nlua_pushvalue T 0000000000001010 10\n"
            dynsym = (
                "  1: 0000000000001000 10 FUNC GLOBAL DEFAULT 12 lua_gettop\n"
                "  2: 0000000000001010 10 FUNC GLOBAL DEFAULT 12 lua_pushvalue\n"
            )
            with patch.object(ci, "required_exports", return_value=(required, {"path": "fixture", "sha256": "0" * 64})), \
                    patch.object(ci, "run", side_effect=lambda command, log, **kwargs:
                                 nm if str(log).endswith("-nm.log") else
                                 dynsym if str(log).endswith("-dynsym.log") else "ELF header and program headers") as run, \
                    patch.object(app, "require_exports") as bridge_gate:
                receipt = ci.verify_exports(runtime, "nm", "readelf", root / "reports", "valid")
            self.assertEqual(receipt["verification"], "required_global_default_defined_function_exports_present")
            self.assertEqual(receipt["runtime_sha256"], hashlib.sha256(runtime.read_bytes()).hexdigest())
            self.assertEqual(receipt["defined_function_count"], 2)
            self.assertEqual(run.call_count, 3)
            bridge_gate.assert_called_once_with(set(required), "lua")

    def test_export_filter_rejects_undefined_weak_hidden_substring_and_missing_symbols(self):
        cases = {
            "undefined": ("lua_gettop T 1 1\n", "  1: 0000000000000000 0 FUNC GLOBAL DEFAULT UND lua_gettop\n"),
            "weak": ("lua_gettop W 1 1\n", "  1: 0000000000001000 1 FUNC WEAK DEFAULT 12 lua_gettop\n"),
            "hidden": ("lua_gettop T 1 1\n", "  1: 0000000000001000 1 FUNC GLOBAL HIDDEN 12 lua_gettop\n"),
            "substring": ("lua_gettop_extra T 1 1\n", "  1: 0000000000001000 1 FUNC GLOBAL DEFAULT 12 lua_gettop_extra\n"),
            "missing": ("", ""),
        }
        for label, (nm, dynsym) in cases.items():
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                runtime = root / RUNTIME
                runtime.write_bytes(b"synthetic runtime input")
                with patch.object(ci, "required_exports", return_value=(
                        ["lua_gettop"], {"path": "fixture", "sha256": "0" * 64})), \
                        patch.object(ci, "run", side_effect=lambda command, log, **kwargs:
                                     nm if str(log).endswith("-nm.log") else
                                     dynsym if str(log).endswith("-dynsym.log") else ""), \
                        patch.object(app, "require_exports") as bridge_gate:
                    with self.assertRaisesRegex(RuntimeError, "strong defined/default-visible"):
                        ci.verify_exports(runtime, "nm", "readelf", root / "reports", label)
                bridge_gate.assert_not_called()

    def test_product_receipt_rejects_wrong_source_run_or_attempt(self):
        expected = {"source_commit": "a" * 40, "github_run_id": "12345", "github_run_attempt": "1"}
        for field, observed in (("source_commit", "b" * 40), ("github_run_id", "54321"),
                                ("github_run_attempt", "2")):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                _, _, manifest, _ = self.product_fixture(root, identity=expected)
                manifest[field] = observed
                product_root = root / "build/app-artifacts/app-linux-x86_64"
                (product_root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
                with patch.object(ci, "ROOT", root):
                    with self.assertRaisesRegex(RuntimeError, "active checkout/run/attempt"):
                        ci.current_product("linux", expected)

    def test_product_receipt_rejects_tampered_package_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            _, payload, _, identity = self.product_fixture(root)
            payload.write_bytes(b"changed package bytes")
            with patch.object(ci, "ROOT", root):
                with self.assertRaisesRegex(RuntimeError, "package bytes differ from its receipt"):
                    ci.current_product("linux", identity)

    def test_host_rejects_runtime_bytes_different_from_current_product_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            identity = {"source_commit": "a" * 40, "github_run_id": "12345", "github_run_attempt": "1"}
            product_root, archive_path, manifest, _ = self.product_fixture(root, identity=identity)
            bundle_runtime = root / "build/linux/x64/release/bundle/lib" / RUNTIME
            bundle_runtime.parent.mkdir(parents=True)
            bundle_runtime.write_bytes(b"tampered runtime")
            published_runtime = b"accepted runtime"
            self.assertEqual(bundle_runtime.stat().st_size, len(published_runtime))
            self.assertNotEqual(bundle_runtime.read_bytes(), published_runtime)
            # Keep the byte counts equal so this reaches digest equality rather
            # than stopping at the cheaper size check.
            self.rewrite_linux_archive(product_root, archive_path, manifest, published_runtime)
            reports = root / "validation/reports"
            reports.mkdir(parents=True)
            with patch.object(ci, "ROOT", root):
                product = ci.current_product("linux", identity)[1]
                with self.assertRaisesRegex(RuntimeError, "Host runtime differs from this attempt"):
                    ci.product_runtime(product_root, product, "packages/" + archive_path.name,
                                       "bundle/lib/" + RUNTIME, reports, bundle_runtime)
            # Nothing was materialised for a rejected runtime.
            self.assertFalse((reports / "product-runtime" / RUNTIME).exists())

    def test_host_accepts_the_exact_published_runtime_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            identity = {"source_commit": "a" * 40, "github_run_id": "12345", "github_run_attempt": "1"}
            product_root, archive_path, manifest, _ = self.product_fixture(root, identity=identity)
            payload = b"exact published runtime bytes"
            self.rewrite_linux_archive(product_root, archive_path, manifest, payload)
            bundle_runtime = root / "build/linux/x64/release/bundle/lib" / RUNTIME
            bundle_runtime.parent.mkdir(parents=True)
            bundle_runtime.write_bytes(payload)
            reports = root / "validation/reports"
            reports.mkdir(parents=True)
            with patch.object(ci, "ROOT", root):
                product = ci.current_product("linux", identity)[1]
                extracted, binding = ci.product_runtime(
                    product_root, product, "packages/" + archive_path.name,
                    "bundle/lib/" + RUNTIME, reports, bundle_runtime)
            self.assertEqual(extracted.read_bytes(), payload)
            self.assertEqual(binding["sha256"], hashlib.sha256(payload).hexdigest())
            self.assertEqual(binding["bytes"], len(payload))
            self.assertEqual(binding["member"], "bundle/lib/" + RUNTIME)
            self.assertEqual(binding["verification"], "archive_member_equals_bundle_runtime_bytes")

    def test_host_rejects_multiple_or_missing_runtime_members(self):
        identity = {"source_commit": "a" * 40, "github_run_id": "12345", "github_run_attempt": "1"}
        for member_count in (0, 2):
            with self.subTest(member_count=member_count), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                product_root, archive_path, manifest, _ = self.product_fixture(root, identity=identity)
                with tarfile.open(archive_path, "w:gz") as archive:
                    for _ in range(member_count):
                        info = tarfile.TarInfo("bundle/lib/" + RUNTIME)
                        info.size = 4
                        archive.addfile(info, io.BytesIO(b"same"))
                contents = archive_path.read_bytes()
                manifest["packages"] = [{"path": "packages/" + archive_path.name, "bytes": len(contents),
                                         "sha256": hashlib.sha256(contents).hexdigest()}]
                (product_root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
                bundle_runtime = root / "bundle/lib" / RUNTIME
                bundle_runtime.parent.mkdir(parents=True)
                bundle_runtime.write_bytes(b"same")
                reports = root / "validation/reports"
                reports.mkdir(parents=True)
                with self.assertRaisesRegex(RuntimeError, "exactly one runtime member"):
                    ci.product_runtime(product_root, manifest, "packages/" + archive_path.name,
                                       "bundle/lib/" + RUNTIME, reports, bundle_runtime)

    def test_host_rejects_an_archive_that_no_longer_matches_its_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            identity = {"source_commit": "a" * 40, "github_run_id": "12345", "github_run_attempt": "1"}
            product_root, archive_path, manifest, _ = self.product_fixture(root, identity=identity)
            self.rewrite_linux_archive(product_root, archive_path, manifest, b"four")
            # Rewrite the archive after the receipt was bound to different bytes.
            with tarfile.open(archive_path, "w:gz") as archive:
                info = tarfile.TarInfo("bundle/lib/" + RUNTIME)
                info.size = 4
                archive.addfile(info, io.BytesIO(b"five"))
            bundle_runtime = root / "bundle/lib" / RUNTIME
            bundle_runtime.parent.mkdir(parents=True)
            bundle_runtime.write_bytes(b"five")
            reports = root / "validation/reports"
            reports.mkdir(parents=True)
            with self.assertRaisesRegex(RuntimeError, "archive bytes differ from its receipt"):
                ci.product_runtime(product_root, manifest, "packages/" + archive_path.name,
                                   "bundle/lib/" + RUNTIME, reports, bundle_runtime)

    def test_android_sdk_tool_resolution_accepts_in_sdk_symlinks_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            sdk = root / "sdk"
            tools = sdk / "cmake/3.22.1/bin"
            tools.mkdir(parents=True)
            binary = tools / "cmake.real"
            binary.write_text("hosted fixture", encoding="utf-8")
            binary.chmod(0o755)
            link = tools / "cmake"
            link.symlink_to(binary.name)
            self.assertEqual(ci.sdk_tool(link, sdk), link)
            outside = root / "outside-tool"
            outside.write_text("outside", encoding="utf-8")
            outside.chmod(0o755)
            escape = tools / "ninja"
            escape.symlink_to(outside)
            with self.assertRaisesRegex(RuntimeError, "contained by the configured SDK"):
                ci.sdk_tool(escape, sdk)

    def test_android_readelf_alias_preserves_invocation_basename_and_rejects_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            sdk = root / "sdk"
            tools = sdk / "ndk/27.0.12077973/toolchains/llvm/prebuilt/linux-x86_64/bin"
            tools.mkdir(parents=True)
            readobj = tools / "llvm-readobj"
            readobj.write_text("synthetic SDK tool; never executed", encoding="utf-8")
            readobj.chmod(0o755)
            alias = tools / "llvm-readelf"
            alias.symlink_to(readobj.name)
            readelf = ci.sdk_tool(alias, sdk)
            runtime = root / RUNTIME
            runtime.write_bytes(b"synthetic runtime input")
            nm = "luaL_loadbufferx T 1aca8 54\n"
            dynsym = "  1: 000000000001aca8 84 FUNC GLOBAL DEFAULT 13 luaL_loadbufferx\n"
            readobj_symbols = (
                "  Symbol {\n    Name: luaL_loadbufferx (1794)\n    Value: 0x1ACA8\n"
                "    Size: 84\n    Binding: Global (0x1)\n    Type: Function (0x2)\n"
                "    Other: 0\n    Section: .text (0xD)\n  }\n"
            )

            def tool_output(command, log, **kwargs):
                if str(log).endswith("-nm.log"):
                    return nm
                if str(log).endswith("-dynsym.log"):
                    return dynsym if Path(command[0]).name == "llvm-readelf" else readobj_symbols
                return "ELF header and program headers"

            with patch.object(ci, "required_exports", return_value=(
                    ["luaL_loadbufferx"], {"path": "fixture", "sha256": "0" * 64})), \
                    patch.object(ci, "run", side_effect=tool_output) as run, \
                    patch.object(app, "require_exports") as bridge_gate:
                receipt = ci.verify_exports(runtime, "llvm-nm", readelf, root / "reports", "alias")
            self.assertEqual(readelf, alias)
            self.assertEqual(readelf.resolve(strict=True), readobj)
            self.assertEqual(receipt["defined_function_count"], 1)
            self.assertEqual([call.args[0][0] for call in run.call_args_list[1:]], [alias, alias])
            bridge_gate.assert_called_once_with({"luaL_loadbufferx"}, "lua")
            outside = root / "llvm-readobj"
            outside.write_text("outside SDK tool; never executed", encoding="utf-8")
            outside.chmod(0o755)
            escape = sdk / "escape/llvm-readelf"
            escape.parent.mkdir()
            escape.symlink_to(outside)
            with self.assertRaisesRegex(RuntimeError, "contained by the configured SDK"):
                ci.sdk_tool(escape, sdk)

    def test_sdk_tool_rejects_nonexecutable_contained_target(self):
        with tempfile.TemporaryDirectory() as directory:
            sdk = Path(directory).resolve() / "sdk"
            sdk.mkdir()
            target = sdk / "llvm-readobj"
            target.write_text("nonexecutable fixture; never executed", encoding="utf-8")
            target.chmod(0o644)
            alias = sdk / "llvm-readelf"
            alias.symlink_to(target.name)
            with self.assertRaisesRegex(RuntimeError, "executable regular file"):
                ci.sdk_tool(alias, sdk)

    def test_sdk_tool_rejects_source_links_and_non_sdk_native_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            sdk = root / "sdk"
            tools = sdk / "cmake/3.22.1/bin"
            tools.mkdir(parents=True)
            native = root / "source.c"
            native.write_text("int main(void) { return 0; }\n", encoding="utf-8")
            # A link that leaves the SDK, and a link to a non-executable source
            # file, are both rejected. Only an SDK-contained regular tool passes.
            (tools / "ninja").symlink_to(native)
            with self.assertRaisesRegex(RuntimeError, "contained by the configured SDK"):
                ci.sdk_tool(tools / "ninja", sdk)
            (sdk / "source-link").symlink_to(native)
            with self.assertRaisesRegex(RuntimeError, "contained by the configured SDK"):
                ci.sdk_tool(sdk / "source-link", sdk)

    def test_staged_native_rejects_links_and_nonregular_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            staged = root / "jniLibs/arm64-v8a"
            staged.mkdir(parents=True)
            real = staged / RUNTIME
            real.write_bytes(b"synthetic runtime input")
            self.assertEqual(ci.native_input(real, "runtime"), real)
            link = staged / DRIVER
            link.symlink_to(real)
            with self.assertRaisesRegex(RuntimeError, "traverses a link or reparse point"):
                ci.native_input(link, "driver")
            # A link in an ancestor directory is also refused, so a staged
            # native tree cannot redirect to foreign source bytes.
            escape = root / "escape"
            escape.symlink_to(staged)
            with self.assertRaisesRegex(RuntimeError, "traverses a link or reparse point"):
                ci.native_input(escape / RUNTIME, "runtime")
            with self.assertRaisesRegex(RuntimeError, "not a regular file"):
                ci.native_input(staged, "runtime")

    def test_gradle_version_records_the_captured_rows_and_this_java_home(self):
        home = Path("/opt/hostedtoolcache/Java_Temurin-Hotspot_jdk/17.0.15-6/x64")
        facts = ci.gradle_version(GRADLE_VERSION_OUTPUT, home)
        self.assertEqual(facts["reported_version"], "8.14")
        self.assertEqual(facts["launcher_and_daemon_rows"]["Launcher JVM"],
                         ["17.0.15 (Eclipse Adoptium 17.0.15+6)"])
        self.assertEqual(facts["launcher_and_daemon_rows"]["Daemon JVM"],
                         [str(home) + " (no JDK specified, JAVA_HOME is set)"])
        self.assertIn("Gradle 8.14", facts["version_output"])
        self.assertEqual(facts["version_output_source"], "verbatim this runner's gradle --version")
        self.assertEqual(facts["requested_java_home"], str(home))

        with self.assertRaisesRegex(RuntimeError, "Unexpected Gradle runtime version"):
            ci.gradle_version(GRADLE_VERSION_OUTPUT.replace("Gradle 8.14", "Gradle 8.13"), home)

    def test_jvm_rows_bind_to_the_exported_jdk_or_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            home = root / "jdk"
            (home / "bin").mkdir(parents=True)
            java = home / "bin/java"
            java.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            output = ("Gradle 8.14\n"
                      f"Launcher JVM:  {home}/bin/java (Eclipse Adoptium)\n")
            facts = ci.gradle_version(output, home)
            binding = ci.bind_jvm_rows(facts, home, java)
            self.assertEqual(binding["rows"], {"Launcher JVM": f"{home}/bin/java"})
            self.assertEqual(binding["absolute_home_rows"], 1)
            self.assertEqual(binding["verification"],
                             "every_absolute_gradle_jvm_row_resolves_to_the_exported_java_home")

            # An executable-named row and a home-named row both bind to the same
            # JDK. The two forms are never conflated into one path shape.
            home_row = ci.gradle_version(f"Gradle 8.14\nDaemon JVM:  {home} (set)\n", home)
            home_binding = ci.bind_jvm_rows(home_row, home, java)
            self.assertEqual(home_binding["rows"], {"Daemon JVM": str(home)})
            self.assertEqual(home_binding["verification"],
                             "every_absolute_gradle_jvm_row_resolves_to_the_exported_java_home")

            # A row that names any other JDK is a hard failure, not a warning.
            other = root / "other-jdk"
            (other / "bin").mkdir(parents=True)
            (other / "bin/java").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            wrong_exe = ci.gradle_version(
                f"Gradle 8.14\nLauncher JVM:  {other}/bin/java (Other)\n", home)
            with self.assertRaisesRegex(RuntimeError, "names a different JDK than JAVA_HOME"):
                ci.bind_jvm_rows(wrong_exe, home, java)
            wrong_home = ci.gradle_version(f"Gradle 8.14\nDaemon JVM:  {other} (Other)\n", home)
            with self.assertRaisesRegex(RuntimeError, "names a different JDK than JAVA_HOME"):
                ci.bind_jvm_rows(wrong_home, home, java)

            # A location that resolves to no JDK at all is reported as such.
            absent_row = ci.gradle_version(
                f"Gradle 8.14\nDaemon JVM:  {root}/missing (set)\n", home)
            with self.assertRaisesRegex(RuntimeError, "does not resolve to JAVA_HOME"):
                ci.bind_jvm_rows(absent_row, home, java)

            # Version-only rows assert nothing about an unverified layout; the
            # state is recorded truthfully instead of being invented.
            version_only = ci.gradle_version(
                "Gradle 8.14\nLauncher JVM:  17.0.15 (Eclipse Adoptium 17.0.15+6)\n", home)
            state = ci.bind_jvm_rows(version_only, home, java)
            self.assertEqual(state["rows"], {})
            self.assertEqual(state["absolute_home_rows"], 0)
            self.assertEqual(state["verification"],
                             "gradle_version_output_reported_no_absolute_jvm_home")

            # Row captions are read, not assumed, so a non-JVM caption is ignored.
            unlabelled = ci.gradle_version(f"Gradle 8.14\nVendor:  {home}\n", home)
            self.assertEqual(ci.bind_jvm_rows(unlabelled, home, java)["absolute_home_rows"], 0)

    def test_android_export_reuses_the_one_resolved_gradle_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            home = root / "jdk"
            (home / "bin").mkdir(parents=True)
            (home / "bin/java").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            with patch.dict(os.environ, {"JAVA_HOME": str(home)}, clear=False):
                resolved_home, resolved_java = ci.java_home()
            self.assertEqual(resolved_home, home.resolve())
            self.assertEqual(resolved_java, (home / "bin/java").resolve())
            env = ci.clean_environment()
            env["JAVA_HOME"] = str(resolved_home)
            with patch.object(ci, "run") as run:
                ci.export_toolchain("gradle", env, resolved_home, root / "reports")
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0][1], "-Dorg.gradle.java.home=" + str(resolved_home))
            self.assertEqual(run.call_args.kwargs["env"]["JAVA_HOME"], str(resolved_home))
            self.assertEqual(env["JAVA_HOME"], str(resolved_home))
            with self.assertRaisesRegex(RuntimeError, "lost its JAVA_HOME binding"):
                ci.export_toolchain("gradle", {}, resolved_home, root / "reports")
            with self.assertRaisesRegex(RuntimeError, "lost its JAVA_HOME binding"):
                ci.export_toolchain("gradle", {"JAVA_HOME": "/wrong"}, resolved_home, root / "reports")

    def test_java_home_rejects_path_java_without_explicit_binding(self):
        with patch.dict(os.environ, {"JAVA_HOME": ""}, clear=False):
            with self.assertRaisesRegex(RuntimeError, "Missing explicit hosted JAVA_HOME"):
                ci.java_home()

    def test_clean_environment_removes_inherited_overrides_then_binds_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            lib = root / "bundle/lib"
            lib.mkdir(parents=True)
            with patch.dict(os.environ, {"LD_PRELOAD": "/evil.so", "LUA_PATH": "/evil/?.lua",
                                         "LD_LIBRARY_PATH": "/evil/lib"}, clear=False):
                env = ci.clean_environment(lib, root / "bundle")
            self.assertNotIn("LD_PRELOAD", env)
            self.assertNotIn("LUA_PATH", env)
            self.assertEqual(env["LD_LIBRARY_PATH"], str(lib) + os.pathsep + str(root / "bundle"))
            self.assertEqual(env["LD_BIND_NOW"], "1")

    def test_failure_report_is_never_release_eligible(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            identity = {"source_commit": "a" * 40, "github_run_id": "12345", "github_run_attempt": "1"}
            with patch.object(ci, "ROOT", root), \
                    patch.object(ci, "source_identity", return_value=identity), \
                    patch.object(ci, "host", side_effect=RuntimeError("hosted fixture failure")), \
                    patch.object(ci.app, "annotate_command_failure"), \
                    patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}, clear=False), \
                    patch.object(ci.sys, "argv", ["ci_toolchain_build.py", "host"]), \
                    patch.object(ci.sys, "platform", "linux"):
                with self.assertRaisesRegex(RuntimeError, "hosted fixture failure"):
                    ci.main()
            report = json.loads((root / "build/toolchain-validation/host/validation.json").read_text(
                encoding="utf-8"))
            self.assertEqual(report["verification"], "failed")
            self.assertEqual(report["scope"], "nonpromotable_validation_only")
            self.assertIs(report["release_eligible"], False)
            self.assertEqual(report["host_tests"], "not_run")
            self.assertEqual(report["next_uid_execution"], "not_run")
            self.assertEqual(report["error"], "hosted fixture failure")
            self.assertEqual(report["error_type"], "RuntimeError")
            self.assertEqual(report["signing"], "not_verified")

    def test_failure_report_preserves_tool_evidence_when_gradle_export_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            identity = {"source_commit": "a" * 40, "github_run_id": "12345", "github_run_attempt": "1"}
            home = root / "hosted-jdk"
            pre_export_tools = {
                "gradle": {"version": ci.GRADLE_VERSION, "version_output_source": "verbatim runner output"},
                "java": {"java_home": str(home), "version_source": "JAVA_HOME/bin/java -version"},
                "java_home_binding": "JAVA_HOME and -Dorg.gradle.java.home use one resolved JDK 17 home",
            }

            def fail_during_export(output, report, _identity):
                # Supply synthetic pre-export evidence, not an Android build.
                report["tools"] = pre_export_tools
                ci.export_toolchain("gradle", {"JAVA_HOME": str(home)}, home, output / "reports")

            with patch.object(ci, "ROOT", root), \
                    patch.object(ci, "source_identity", return_value=identity), \
                    patch.object(ci, "android", side_effect=fail_during_export), \
                    patch.object(ci, "run", side_effect=RuntimeError("gradle export fixture failure")) as run, \
                    patch.object(ci.app, "annotate_command_failure"), \
                    patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}, clear=False), \
                    patch.object(ci.sys, "argv", ["ci_toolchain_build.py", "android"]), \
                    patch.object(ci.sys, "platform", "linux"):
                with self.assertRaisesRegex(RuntimeError, "gradle export fixture failure"):
                    ci.main()
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][-1], "exportToolchainRelease")
            report = json.loads((root / "build/toolchain-validation/android/validation.json").read_text(
                encoding="utf-8"))
            self.assertEqual(report["command"], "android")
            self.assertEqual(report["verification"], "failed")
            self.assertIs(report["release_eligible"], False)
            self.assertEqual(report["android_execution"], "not_run")
            self.assertEqual(report["next_uid_execution"], "not_run")
            self.assertEqual(report["signing"], "not_verified")
            self.assertEqual(report["tools"], pre_export_tools)
            self.assertNotIn("runtime_symbols", report)
            self.assertIn("gradle export fixture failure", (root / "build/toolchain-validation/android"
                                                            "/reports/failure.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

"""Regression tests for package rejection and non-destructive CI boundaries."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import plistlib
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import ci_app_build as ci
from ci_toolchain_package import canonical_json, capability_document
from inspect_lua_hap import OHOS_CAPABILITIES_MEMBER


_SOURCE_CAPABILITIES = object()


def ohos_capability_bytes():
    source = Path(__file__).resolve().parents[1] / "toolchain/capabilities.json"
    return canonical_json(capability_document(source.read_bytes()))


def ohos_hap(*, bundle_name=ci.OHOS_BUNDLE_NAME, pack_info=None,
             payload=b"verified flutter payload", capabilities=_SOURCE_CAPABILITIES):
    if capabilities is _SOURCE_CAPABILITIES:
        capabilities = ohos_capability_bytes()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("module.json", json.dumps({"app": {"bundleName": bundle_name}}))
        archive.writestr("pack.info", json.dumps(pack_info or {"summary": {"app": {
            "bundleName": bundle_name}}}))
        archive.writestr("entry/resources/payload.bin", payload)
        if capabilities is not None:
            archive.writestr(OHOS_CAPABILITIES_MEMBER, capabilities)
    return buffer.getvalue()


def ohos_app(embedded_hap, *, bundle_name=None, pack_info=None):
    with zipfile.ZipFile(io.BytesIO(embedded_hap)) as embedded:
        metadata = embedded.read("pack.info")
    if pack_info is not None:
        metadata = json.dumps(pack_info).encode("utf-8")
    elif bundle_name is not None:
        metadata = json.dumps({"summary": {"app": {"bundleName": bundle_name}}}).encode("utf-8")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("pack.info", metadata)
        archive.writestr("entry-default-unsigned.hap", embedded_hap)
    return buffer.getvalue()


def receiver_source_fixture(root):
    """Synthetic source bytes stand in for the runner's exact Core tool output."""
    source = {
        "index.ets": b"export { Fixture } from './nested/fixture';\n",
        "nested/fixture.ets": b"export class Fixture {}\r\n",
    }
    record = {"schema": 1, "sourceRevision": ci.CORE_COMMIT,
              "sourcePath": "interop/ohos/receiver/v1", "files": [
                  {"path": name, "length": len(content), "sha256": hashlib.sha256(content).hexdigest()}
                  for name, content in sorted(source.items())]}
    source["CORE-SOURCE-MANIFEST.json"] = json.dumps(
        record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    source["CORE-SOURCE.sha256"] = (
        hashlib.sha256(source["CORE-SOURCE-MANIFEST.json"]).hexdigest() + "\n").encode("ascii")
    destination = root / "ohos/entry/src/main/ets/interop/shared/core"
    for name, content in source.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return source


_FLUTTER_DARWIN_X64_DART_URL = (
    "https://flutter-ohos.obs.cn-south-1.myhuaweicloud.com/"
    "flutter_infra_release/flutter/"
    "4cbeea6a36f7aea39a60f2c5d57b1ffd84bfd106/dart-sdk-darwin-x64.zip"
)
_FLUTTER_IOS_SKY_ENGINE_URL = (
    "https://flutter-ohos.obs.cn-south-1.myhuaweicloud.com/"
    "flutter_infra_release/flutter/"
    "4cbeea6a36f7aea39a60f2c5d57b1ffd84bfd106/sky_engine.zip"
)


def _flutter_ios_precache_dns_failure(url=_FLUTTER_IOS_SKY_ENGINE_URL,
                                      host="flutter-ohos.obs.cn-south-1.myhuaweicloud.com",
                                      extra=""):
    return (
        "Flutter assets will be downloaded from https://storage.googleapis.com. "
        "Make sure you trust this source!\n"
        "Downloading Material fonts...                     405ms\n"
        "Downloading Gradle Wrapper...                      13ms\n"
        "Downloading ios tools...                           8.0s\n"
        "Downloading ios-profile tools...                   5.8s\n"
        "Downloading ios-release tools...                  10.3s\n"
        "Downloading package sky_engine...               1,222ms\n"
        "Downloading package sky_engine...                  14ms\n"
        f"Failed to download {url}. Ensure you have network connectivity and then try again.\n"
        f"SocketException: Failed host lookup: '{host}' "
        "(OS Error: nodename nor servname provided, or not known, errno = 8)\n"
        + extra
    )


def _flutter_dart_dns_failure(url=_FLUTTER_DARWIN_X64_DART_URL, code=6,
                              detail="Could not resolve host: flutter-ohos.obs.cn-south-1.myhuaweicloud.com",
                              extra=""):
    curl_failure = f"curl: ({code}) {detail}\n"
    warning_1 = "Warning: Problem : timeout. Retrying in 1 seconds. 3 retries left.\n"
    warning_2 = "Warning: Problem : timeout. Retrying in 2 seconds. 2 retries left.\n"
    warning_4 = "Warning: Problem : timeout. Retrying in 4 seconds. 1 retries left.\n"
    retry_group = (curl_failure + warning_1 + curl_failure + warning_2
                   + curl_failure + warning_4 + curl_failure)
    shell_return = (
        "/Users/runner/work/_temp/qfli-flutter-oh/bin/internal/update_dart_sdk.sh: "
        "line 162: return: can only " + chr(96) + "return' from a function or sourced script\n"
    )
    return (
        "Downloading Darwin x64 Dart SDK from Flutter engine "
        "4cbeea6a36f7aea39a60f2c5d57b1ffd84bfd106...\n"
        f"dart-sdk-url: {url}\n"
        + retry_group
        + shell_return
        + retry_group
        + f"Failed to retrieve the Dart SDK from: {url}\n"
        + extra
    )


class ApplicationPackageTests(unittest.TestCase):
    def test_windows_longpaths_is_enabled_before_application_and_core_checkout(self):
        workflow = (ci.ROOT / ".github/workflows/apps.yml").read_text(encoding="utf-8")
        steps = workflow.split("    steps:\n", 1)[1]
        prerequisite = (
            "      - name: Enable long Git paths on the Windows runner\n"
            "        if: matrix.platform == 'windows'\n"
            "        shell: pwsh\n"
            "        working-directory: ${{ github.workspace }}\n"
            "        run: git config --global core.longpaths true\n"
        )
        self.assertTrue(steps.startswith(prerequisite))
        self.assertLess(steps.index("git config --global core.longpaths true"),
                        steps.index("name: Check out application source"))
        self.assertLess(steps.index("git config --global core.longpaths true"),
                        steps.index("name: Check out the pinned shared core"))

    def test_linux_runner_installs_and_checks_the_required_libsecret_development_files(self):
        workflow = (ci.ROOT / ".github/workflows/apps.yml").read_text(encoding="utf-8")
        step = workflow.split("      - name: Install Linux application build tools\n", 1)[1]
        step = step.split("      - name:", 1)[0]
        self.assertIn("        if: matrix.platform == 'linux'\n", step)
        self.assertRegex(step, r"sudo apt-get install -y[^\n]*\blibsecret-1-dev\b")
        self.assertIn("pkg-config --atleast-version=0.18.4 libsecret-1", step)

    def test_approved_core_pin_is_exact_in_workflow_helper_and_spec(self):
        expected = "97cad7ed134f6f9f3f1dae00a1a4a51586b4a524"
        self.assertEqual(ci.CORE_COMMIT, expected)
        workflow = (ci.ROOT / ".github/workflows/apps.yml").read_text(encoding="utf-8")
        checkout = workflow.split("repository: azurekiln2333/qflistudio-core\n", 1)[1]
        self.assertEqual(checkout.splitlines()[0].strip(), "ref: " + expected)
        spec = (ci.ROOT / ".trellis/spec/backend/application-ci.md").read_text(encoding="utf-8")
        self.assertIn(expected, spec)

    def test_build_rejects_an_arbitrary_core_revision_before_any_command(self):
        args = argparse.Namespace(platform="ios")
        with patch.object(ci, "git_head", return_value="b" * 40), patch.object(ci, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "Core checkout differs from the pinned revision"):
                ci.build(args, {})
        run.assert_not_called()

    def test_failed_command_annotation_escapes_workflow_data(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "build.log"

            def failed(*args, **kwargs):
                kwargs["stdout"].write("Compiler failed at 50%\n::warning::literal source\n")
                return subprocess.CompletedProcess(args[0], 7)

            with patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
                with patch.object(ci.subprocess, "run", side_effect=failed), patch("builtins.print") as printed:
                    with self.assertRaisesRegex(RuntimeError, "Command failed \\(7\\)"):
                        ci.run(["fixture-compiler"], log)
            annotations = [call.args[0] for call in printed.call_args_list
                           if call.args[0].startswith("::error::")]
            self.assertEqual(len(annotations), 1)
            self.assertIn("Compiler failed at 50%25%0A::warning::literal source%0A", annotations[0])
            self.assertNotIn("\n", annotations[0])
            self.assertIn("Compiler failed", log.read_text(encoding="utf-8"))

    def test_failure_annotation_redacts_before_truncation_and_stays_bounded(self):
        output = ("Command: fixture\n\n" + "earlier diagnostics\n" * 500
                  + "password=" + "PRIVATE_VALUE" * 500 + "\n"
                  + "Authorization: Bearer private-bearer\n"
                  + '"storePassword": "private-signing-password"\n'
                  + "https://user:private-userinfo@example.invalid/path?sig=private-signature\n"
                  + "-----BEGIN PRIVATE KEY-----\nprivate-key-body\n-----END PRIVATE KEY-----\n"
                  + "final failure 100%\r\n")
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}), patch("builtins.print") as printed:
            ci.annotate_command_failure(Path("compiler.log"), 1, output)
        annotation = printed.call_args.args[0]
        for secret in ("PRIVATE_VALUE", "private-bearer", "private-signing-password",
                       "private-userinfo", "private-signature", "private-key-body"):
            self.assertNotIn(secret, annotation)
        decoded = annotation.removeprefix("::error::").replace("%0D", "\r").replace("%0A", "\n").replace("%25", "%")
        self.assertLessEqual(len(decoded), 4100)
        self.assertTrue(annotation.endswith("final failure 100%25%0D%0A"))

    def test_successful_and_local_commands_do_not_emit_failure_annotations(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "build.log"

            def succeeded(*args, **kwargs):
                kwargs["stdout"].write("Build succeeded\n")
                return subprocess.CompletedProcess(args[0], 0)

            with patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
                with patch.object(ci.subprocess, "run", side_effect=succeeded), patch("builtins.print") as printed:
                    self.assertEqual(ci.run(["fixture-compiler"], log), "Build succeeded\n")
            self.assertFalse(any(call.args[0].startswith("::error::") for call in printed.call_args_list))
            with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}), patch("builtins.print") as printed:
                ci.annotate_command_failure(log, 1, "Local failure")
            printed.assert_not_called()

    def test_retryable_command_keeps_failure_bytes_without_an_error_annotation(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "build.log"

            def failed(*args, **kwargs):
                kwargs["stdout"].write("HTTP 429 diagnostic\n")
                return subprocess.CompletedProcess(args[0], 1)

            with patch.object(ci.subprocess, "run", side_effect=failed), \
                    patch.object(ci, "annotate_command_failure") as annotate:
                with self.assertRaisesRegex(RuntimeError, "Command failed"):
                    ci.run(["fixture-compiler"], log, annotate_failure=False)
            annotate.assert_not_called()
            self.assertIn("HTTP 429 diagnostic", log.read_text(encoding="utf-8"))

    def test_android_maven_rate_limit_retries_with_backoff_and_distinct_logs(self):
        for target in ("apk", "appbundle"):
            with self.subTest(target=target), tempfile.TemporaryDirectory() as directory:
                args = argparse.Namespace(platform="android", output=Path(directory),
                                          flutter_root=Path(directory) / "sdk")
                manifest, logs = {}, []

                def command(argv, log, **options):
                    self.assertEqual(argv, [ci.flutter(args), "build", target, "--release"])
                    self.assertIs(options["env"], env)
                    self.assertFalse(options["annotate_failure"])
                    log.parent.mkdir(parents=True, exist_ok=True)
                    logs.append(log)
                    if len(logs) < 3:
                        log.write_text("Could not GET 'https://repo.maven.apache.org/maven2/fixture.pom'. "
                                       "Received status code 429 from server: Too Many Requests\n",
                                       encoding="utf-8")
                        raise RuntimeError("Command failed (1)")
                    log.write_text("Build succeeded\n", encoding="utf-8")
                    return "Build succeeded\n"

                env = {"CI": "true"}
                with patch.object(ci, "run", side_effect=command), \
                        patch.object(ci.time, "sleep") as sleep, \
                        patch.object(ci, "annotate_command_failure") as annotate:
                    self.assertEqual(ci.run_flutter_build(args, [target, "--release"], manifest, env),
                                     "Build succeeded\n")
                self.assertEqual([call.args[0] for call in sleep.call_args_list], [30, 90])
                annotate.assert_not_called()
                self.assertEqual([log.name for log in logs], [f"build-{target}.log",
                    f"build-{target}-attempt-2.log", f"build-{target}-attempt-3.log"])
                attempts = manifest["android_build_attempts"]
                self.assertEqual([row["status"] for row in attempts], ["failed", "failed", "passed"])
                self.assertEqual([row["attempt"] for row in attempts], [1, 2, 3])
                self.assertEqual(attempts[0]["retry_reason"], "maven_central_http_429")
                self.assertTrue(all(log.is_file() for log in logs))

    def test_android_rate_limit_exhaustion_and_compiler_errors_remain_fatal(self):
        for output, count in (("Could not GET 'https://repo.maven.apache.org/maven2/fixture.pom'. "
                               "Received status code 429 from server: Too Many Requests", 3),
                              ("error: use of undeclared identifier", 1),
                              ("Could not GET 'https://repo.maven.apache.org/maven2/fixture.pom'. "
                               "Received status code 429 from server: Too Many Requests\n"
                               "source.c:12:7: error: use of undeclared identifier", 1),
                              ("Could not HEAD 'https://repo.maven.apache.org/maven2/fixture.pom'. "
                               "Received status code 429 from server: Too Many Requests\n"
                               "Execution failed for task ':app:compileReleaseKotlin'.\n"
                               "> Compilation error. See log for more details", 1),
                              ("Could not GET 'https://untrusted.invalid/fixture.pom'. "
                               "Received status code 429 from server: Too Many Requests", 1),
                              ("Could not GET 'https://repo.maven.apache.org/maven2/fixture.pom'. "
                               "Received status code 404 from server: Not Found", 1)):
            with self.subTest(output=output), tempfile.TemporaryDirectory() as directory:
                args = argparse.Namespace(platform="android", output=Path(directory),
                                          flutter_root=Path(directory) / "sdk")
                manifest = {}

                def command(argv, log, **options):
                    log.parent.mkdir(parents=True, exist_ok=True)
                    log.write_text(output, encoding="utf-8")
                    raise RuntimeError("Command failed (1)")

                with patch.object(ci, "run", side_effect=command) as run, \
                        patch.object(ci.time, "sleep") as sleep, \
                        patch.object(ci, "annotate_command_failure") as annotate:
                    with self.assertRaisesRegex(RuntimeError, "Command failed"):
                        ci.run_flutter_build(args, ["apk", "--release"], manifest, {})
                self.assertEqual(run.call_count, count)
                self.assertEqual(sleep.call_count, count - 1)
                annotate.assert_called_once()
                self.assertEqual(manifest["android_build_attempts"][-1]["status"], "failed")
                self.assertNotIn("retry_reason", manifest["android_build_attempts"][-1])

    def test_non_android_build_errors_are_not_retried(self):
        args = argparse.Namespace(platform="ios", output=Path("artifact"), flutter_root=Path("sdk"))
        with patch.object(ci, "run", side_effect=RuntimeError("Xcode compiler error")) as run, \
                patch.object(ci.time, "sleep") as sleep:
            with self.assertRaisesRegex(RuntimeError, "Xcode compiler error"):
                ci.run_flutter_build(args, ["ios", "--no-codesign"], {}, {})
        run.assert_called_once()
        sleep.assert_not_called()

    def test_init_refusal_preserves_an_existing_successful_run(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "artifact"
            (output / "packages").mkdir(parents=True)
            (output / "packages/previous.tar.gz").write_bytes(b"previous successful package")
            (output / "manifest.json").write_bytes(b'{"status":"passed","application_package":true}\n')
            (output / "SHA256SUMS").write_bytes(b"previous checksums\n")
            before = {p.relative_to(output): p.read_bytes() for p in output.rglob("*") if p.is_file()}
            argv = ["ci_app_build.py", "init", "--platform", "android", "--arch", "universal",
                    "--output-dir", str(output)]
            with patch.object(sys, "argv", argv), patch.object(ci, "annotate_command_failure") as annotate:
                with self.assertRaisesRegex(RuntimeError, "Refusing to reuse existing application packages"):
                    ci.main()
            annotate.assert_not_called()
            after = {p.relative_to(output): p.read_bytes() for p in output.rglob("*") if p.is_file()}
            self.assertEqual(after, before)

    def test_main_validation_failure_emits_sanitized_annotation(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "artifact"
            (output / "reports").mkdir(parents=True)
            manifest_path = output / "manifest.json"
            ci.write_json(manifest_path, {"status": "pending", "packages": []})
            argv = ["ci_app_build.py", "build", "--platform", "windows", "--arch", "x86_64",
                    "--output-dir", str(output)]
            error = ValueError("Missing native runtime 50%\npassword=private-fixture-value")
            with patch.object(sys, "argv", argv), patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
                with patch.object(ci, "build", side_effect=error), patch("builtins.print") as printed:
                    with self.assertRaisesRegex(ValueError, "Missing native runtime"):
                        ci.main()
            annotations = [call.args[0] for call in printed.call_args_list
                           if call.args[0].startswith("::error::")]
            self.assertEqual(len(annotations), 1)
            self.assertIn("build-failure.txt", annotations[0])
            self.assertIn("Missing native runtime 50%25%0A", annotations[0])
            self.assertNotIn("private-fixture-value", annotations[0])
            self.assertNotIn("\n", annotations[0])
            self.assertEqual(json.loads(manifest_path.read_text())["status"], "failed")
            self.assertIn("Missing native runtime", (output / "reports/build-failure.txt").read_text())

    def test_flutter_bootstrap_retries_only_the_exact_pinned_macos_x64_sdk_dns_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = argparse.Namespace(platform="macos", arch="x86_64",
                                      flutter_root=root / "sdk", output=root / "artifact")
            reports = args.output / "reports"
            manifest = {"flutter": {}}
            env = {"CI": "true"}
            calls = []

            def command(argv, log, **options):
                calls.append((argv, log, options))
                self.assertEqual(argv, [ci.flutter(args), "config", "--no-analytics",
                                         "--no-enable-ohos"])
                self.assertIs(options["env"], env)
                self.assertFalse(options["annotate_failure"])
                log.parent.mkdir(parents=True, exist_ok=True)
                if len(calls) == 1:
                    log.write_text(_flutter_dart_dns_failure(), encoding="utf-8")
                    raise RuntimeError("Command failed (1); see flutter-config.log")
                log.write_text("Flutter config complete\n", encoding="utf-8")
                return "Flutter config complete\n"

            with (
                patch.object(ci, "run", side_effect=command),
                patch.object(ci.time, "sleep") as sleep,
                patch.object(ci, "annotate_command_failure") as annotate,
            ):
                result = ci.run_flutter_bootstrap_config(args, manifest, reports, env,
                                                        "--no-enable-ohos")

            self.assertEqual(result, "Flutter config complete\n")
            self.assertEqual(len(calls), 2)
            self.assertEqual([entry[1].name for entry in calls],
                             ["flutter-config.log", "flutter-config-attempt-2.log"])
            self.assertEqual([call.args[0] for call in sleep.call_args_list], [60])
            annotate.assert_not_called()
            attempts = manifest["flutter"]["bootstrap_attempts"]
            self.assertEqual([entry["status"] for entry in attempts], ["failed", "passed"])
            self.assertEqual(attempts[0]["retry_reason"],
                             "pinned_darwin_x64_dart_sdk_curl6_dns")
            self.assertEqual(attempts[0]["retry_delay_seconds"], 60)
            self.assertTrue((reports / "flutter-config.log").is_file())
            self.assertTrue((reports / "flutter-config-attempt-2.log").is_file())
            self.assertIn(_FLUTTER_DARWIN_X64_DART_URL,
                          (reports / "flutter-config.log").read_text(encoding="utf-8"))

    def test_flutter_bootstrap_dns_retry_exhaustion_is_fatal_after_two_logged_attempts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = argparse.Namespace(platform="macos", arch="x86_64",
                                      flutter_root=root / "sdk", output=root / "artifact")
            reports = args.output / "reports"
            manifest = {"flutter": {}}
            calls = []

            def command(argv, log, **options):
                calls.append(log)
                log.parent.mkdir(parents=True, exist_ok=True)
                log.write_text(_flutter_dart_dns_failure(), encoding="utf-8")
                raise RuntimeError(f"Command failed (1); see {log.name}")

            with (
                patch.object(ci, "run", side_effect=command),
                patch.object(ci.time, "sleep") as sleep,
                patch.object(ci, "annotate_command_failure") as annotate,
            ):
                with self.assertRaisesRegex(RuntimeError, "flutter-config-attempt-2.log"):
                    ci.run_flutter_bootstrap_config(args, manifest, reports, {"CI": "true"},
                                                   "--no-enable-ohos")

            self.assertEqual([log.name for log in calls],
                             ["flutter-config.log", "flutter-config-attempt-2.log"])
            self.assertEqual([call.args[0] for call in sleep.call_args_list], [60])
            annotate.assert_called_once()
            self.assertEqual(annotate.call_args.args[0], calls[-1])
            self.assertEqual(annotate.call_args.args[1], 1)
            attempts = manifest["flutter"]["bootstrap_attempts"]
            self.assertEqual([entry["status"] for entry in attempts], ["failed", "failed"])
            self.assertEqual(len(attempts), 2)
            self.assertTrue(all(log.is_file() for log in calls))

    def test_flutter_bootstrap_does_not_retry_mixed_or_unmatched_failures(self):
        cases = (
            ("mixed TLS error", _flutter_dart_dns_failure(extra="TLS certificate verification failed\n"),
             "macos", "x86_64"),
            ("mixed checksum error", _flutter_dart_dns_failure(extra="SHA256 checksum mismatch\n"),
             "macos", "x86_64"),
            ("mixed hash error", _flutter_dart_dns_failure(extra="fatal: hash mismatch\n"),
             "macos", "x86_64"),
            ("mixed MD5 error", _flutter_dart_dns_failure(extra="MD5 hash mismatch\n"),
             "macos", "x86_64"),
            ("mixed disk-full error", _flutter_dart_dns_failure(extra="No space left on device\n"),
             "macos", "x86_64"),
            ("mixed storage error", _flutter_dart_dns_failure(extra="storage error: write failed\n"),
             "macos", "x86_64"),
            ("mixed timeout", _flutter_dart_dns_failure(extra="Operation timed out\n"),
             "macos", "x86_64"),
            ("retry warning with appended TLS error",
             _flutter_dart_dns_failure(extra=(
                 "Warning: Problem : timeout. Retrying in 1 seconds. 3 retries left. "
                 "TLS certificate verification failed\n")), "macos", "x86_64"),
            ("mixed pub error", _flutter_dart_dns_failure(extra="Pub get failed resolving dependencies\n"),
             "macos", "x86_64"),
            ("mixed compiler error", _flutter_dart_dns_failure(extra="compiler error: build failed\n"),
             "macos", "x86_64"),
            ("mixed config error", _flutter_dart_dns_failure(extra="Flutter config failed\n"),
             "macos", "x86_64"),
            ("wrong host", _flutter_dart_dns_failure(
                url=_FLUTTER_DARWIN_X64_DART_URL.replace("flutter-ohos.obs.cn-south-1.myhuaweicloud.com",
                                                         "example.invalid"),
                detail="Could not resolve host: example.invalid"), "macos", "x86_64"),
            ("wrong artifact", _flutter_dart_dns_failure(
                url=_FLUTTER_DARWIN_X64_DART_URL.replace("dart-sdk-darwin-x64.zip",
                                                         "dart-sdk-darwin-arm64.zip")),
             "macos", "x86_64"),
            ("wrong engine", _flutter_dart_dns_failure(
                url=_FLUTTER_DARWIN_X64_DART_URL.replace(
                    "4cbeea6a36f7aea39a60f2c5d57b1ffd84bfd106", "0" * 40)),
             "macos", "x86_64"),
            ("curl connection refused", _flutter_dart_dns_failure(code=7,
                                                                   detail="Failed to connect"),
             "macos", "x86_64"),
            ("curl timeout", _flutter_dart_dns_failure(code=28,
                                                       detail="Operation timed out"),
             "macos", "x86_64"),
            ("wrong architecture", _flutter_dart_dns_failure(), "macos", "arm64"),
            ("wrong platform", _flutter_dart_dns_failure(), "ios", "x86_64"),
        )
        for label, output, platform, arch in cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                args = argparse.Namespace(platform=platform, arch=arch,
                                          flutter_root=root / "sdk", output=root / "artifact")
                reports = args.output / "reports"
                manifest = {"flutter": {}}
                calls = []

                def command(argv, log, **options):
                    calls.append(log)
                    log.parent.mkdir(parents=True, exist_ok=True)
                    log.write_text(output, encoding="utf-8")
                    raise RuntimeError("Command failed (1)")

                with (
                    patch.object(ci, "run", side_effect=command),
                    patch.object(ci.time, "sleep") as sleep,
                    patch.object(ci, "annotate_command_failure") as annotate,
                ):
                    with self.assertRaisesRegex(RuntimeError, "Command failed"):
                        ci.run_flutter_bootstrap_config(args, manifest, reports, {"CI": "true"},
                                                       "--no-enable-ohos")
                self.assertEqual([log.name for log in calls], ["flutter-config.log"])
                sleep.assert_not_called()
                annotate.assert_called_once()
                self.assertEqual(annotate.call_args.args[0], calls[0])
                self.assertEqual(manifest["flutter"]["bootstrap_attempts"][0]["status"], "failed")

    def test_flutter_bootstrap_timeout_is_fatal_without_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = argparse.Namespace(platform="macos", arch="x86_64",
                                      flutter_root=root / "sdk", output=root / "artifact")
            reports = args.output / "reports"
            manifest = {"flutter": {}}
            calls = []

            def command(argv, log, **options):
                calls.append(log)
                log.parent.mkdir(parents=True, exist_ok=True)
                log.write_text("Flutter config timed out\n", encoding="utf-8")
                raise subprocess.TimeoutExpired(argv, 3600)

            with (
                patch.object(ci, "run", side_effect=command),
                patch.object(ci.time, "sleep") as sleep,
                patch.object(ci, "annotate_command_failure") as annotate,
            ):
                with self.assertRaises(subprocess.TimeoutExpired):
                    ci.run_flutter_bootstrap_config(args, manifest, reports, {"CI": "true"},
                                                   "--no-enable-ohos")

            self.assertEqual([log.name for log in calls], ["flutter-config.log"])
            sleep.assert_not_called()
            annotate.assert_called_once()
            self.assertEqual(annotate.call_args.args[:2], (calls[0], 124))
            self.assertEqual(manifest["flutter"]["bootstrap_attempts"][0]["status"], "failed")

    def test_flutter_setup_recovers_ios_precache_without_changing_pinned_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = argparse.Namespace(platform="ios", arch="arm64",
                                      flutter_root=root / "sdk", output=root / "artifact")
            sdk = args.flutter_root
            (sdk / ".git").mkdir(parents=True)
            (sdk / "bin/internal").mkdir(parents=True)
            for name, value in (("engine.version", "42d3d75a56efe1a2e9902f52dc8006099c45d937"),
                                ("engine.ohos.version", "4cbeea6a36f7aea39a60f2c5d57b1ffd84bfd106"),
                                ("engine.ohos.har.version", "4cbeea6a36f7aea39a60f2c5d57b1ffd84bfd106")):
                (sdk / "bin/internal" / name).write_text(value, encoding="utf-8")
            (sdk / "packages/flutter_tools").mkdir(parents=True)
            lock = "packages:\n" + "".join(
                f"  {package}:\n    description:\n      resolved-ref: {ci.TOOLING_COMMIT}\n"
                for package in ("code_assets", "hooks_runner"))
            (sdk / "packages/flutter_tools/pubspec.lock").write_text(lock, encoding="utf-8")
            reports = args.output / "reports"
            reports.mkdir(parents=True)
            manifest = {"flutter": {}}
            env = {"CI": "true", "FLUTTER_STORAGE_BASE_URL": "https://storage.googleapis.com",
                   "FLUTTER_OHOS_STORAGE_BASE_URL": "https://flutter-ohos.obs.cn-south-1.myhuaweicloud.com",
                   "fixture": "unchanged"}
            original_env = env.copy()
            version = {"frameworkRevision": "62357a93d653bf844f730bb1f4b7cc9e2139d14e",
                       "frameworkVersion": "3.41.9+ohos-1.0.2", "dartSdkVersion": "3.11.5"}
            calls, precache_logs = [], []

            def command(argv, log, **options):
                calls.append(argv)
                self.assertIs(options["env"], env)
                output = "Flutter config complete\n"
                if argv[1:] == ["--version", "--machine"]:
                    output = json.dumps(version)
                elif argv[1:] == ["precache", "--ios"]:
                    precache_logs.append(log)
                    self.assertFalse(options["annotate_failure"])
                    output = (_flutter_ios_precache_dns_failure() if len(precache_logs) == 1
                              else "Flutter precache complete\n")
                else:
                    self.assertIn(argv[1:], (["config", "--no-analytics", "--no-enable-ohos"],
                                            ["config", "--list"]))
                log.write_text("Command: " + repr(list(map(str, argv))) + "\n\n" + output,
                               encoding="utf-8")
                if argv[1:] == ["precache", "--ios"] and len(precache_logs) == 1:
                    raise RuntimeError("Command failed (1); see flutter-precache.log")
                return output

            with (
                patch.object(ci, "checkout_flutter_release") as checkout,
                patch.object(ci, "publish_environment"),
                patch.object(ci, "environment", return_value=env),
                patch.object(ci, "run", side_effect=command),
                patch.object(ci.time, "sleep") as sleep,
                patch.object(ci, "annotate_command_failure") as annotate,
            ):
                ci.setup_flutter(args, manifest)

            checkout.assert_called_once_with(sdk, reports)
            self.assertEqual(calls, [
                [ci.flutter(args), "config", "--no-analytics", "--no-enable-ohos"],
                [ci.flutter(args), "--version", "--machine"],
                [ci.flutter(args), "config", "--list"],
                [ci.flutter(args), "precache", "--ios"],
                [ci.flutter(args), "precache", "--ios"],
            ])
            self.assertEqual(env, original_env)
            self.assertEqual(ci.FLUTTER_COMMIT, version["frameworkRevision"])
            self.assertEqual(ci.CORE_COMMIT, "97cad7ed134f6f9f3f1dae00a1a4a51586b4a524")
            self.assertEqual(ci.TOOLING_COMMIT, "9d2eaf45940e5042637b3387b18292ed39223a4a")
            self.assertEqual(manifest["flutter"]["version"], version)
            self.assertTrue(manifest["flutter"]["tooling_overrides_verified_in_lock"])
            self.assertEqual([row["status"] for row in manifest["flutter"]["bootstrap_attempts"]],
                             ["passed"])
            self.assertEqual([log.name for log in precache_logs],
                             ["flutter-precache.log", "flutter-precache-attempt-2.log"])
            self.assertEqual(manifest["flutter"]["precache_attempts"], [
                {"attempt": 1, "log": "reports/flutter-precache.log", "status": "failed",
                 "retry_reason": "pinned_ios_sky_engine_socket_dns", "retry_delay_seconds": 60},
                {"attempt": 2, "log": "reports/flutter-precache-attempt-2.log", "status": "passed"},
            ])
            self.assertIn(_FLUTTER_IOS_SKY_ENGINE_URL, precache_logs[0].read_text(encoding="utf-8"))
            self.assertIn("Flutter precache complete", precache_logs[1].read_text(encoding="utf-8"))
            sleep.assert_called_once_with(60)
            annotate.assert_not_called()

    def test_ios_precache_retry_exhaustion_propagates_terminal_failure_and_log(self):
        for terminal_output in (_flutter_ios_precache_dns_failure(),
                                "TLS certificate verification failed\n"):
            with self.subTest(output=terminal_output), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                args = argparse.Namespace(platform="ios", arch="arm64", flutter_root=root / "sdk")
                reports = root / "reports"
                env, manifest, calls = {"CI": "true"}, {"flutter": {}}, []
                terminal_error = RuntimeError("Command failed (7); see flutter-precache-attempt-2.log")

                def command(argv, log, **options):
                    calls.append(log)
                    self.assertEqual(argv, [ci.flutter(args), "precache", "--ios"])
                    self.assertIs(options["env"], env)
                    self.assertFalse(options["annotate_failure"])
                    log.parent.mkdir(parents=True, exist_ok=True)
                    log.write_text(_flutter_ios_precache_dns_failure() if len(calls) == 1
                                   else terminal_output, encoding="utf-8")
                    if len(calls) == 1:
                        raise RuntimeError("Command failed (1); see flutter-precache.log")
                    raise terminal_error

                with (
                    patch.object(ci, "run", side_effect=command),
                    patch.object(ci.time, "sleep") as sleep,
                    patch.object(ci, "annotate_command_failure") as annotate,
                ):
                    with self.assertRaises(RuntimeError) as failure:
                        ci.run_flutter_precache(args, manifest, reports, env)

                self.assertIs(failure.exception, terminal_error)
                self.assertEqual([log.name for log in calls],
                                 ["flutter-precache.log", "flutter-precache-attempt-2.log"])
                self.assertTrue(all(log.is_file() for log in calls))
                self.assertEqual(calls[0].read_text(encoding="utf-8"), _flutter_ios_precache_dns_failure())
                attempts = manifest["flutter"]["precache_attempts"]
                self.assertEqual([row["status"] for row in attempts], ["failed", "failed"])
                self.assertNotIn("retry_reason", attempts[1])
                sleep.assert_called_once_with(60)
                annotate.assert_called_once_with(calls[1], 7, terminal_output)

    def test_ios_precache_does_not_retry_mixed_or_unmatched_failures(self):
        observed = _flutter_ios_precache_dns_failure()
        cases = [
            ("wrong host", _flutter_ios_precache_dns_failure(
                url=_FLUTTER_IOS_SKY_ENGINE_URL.replace(
                    "flutter-ohos.obs.cn-south-1.myhuaweicloud.com", "example.invalid"),
                host="example.invalid")),
            ("wrong engine", _flutter_ios_precache_dns_failure(
                url=_FLUTTER_IOS_SKY_ENGINE_URL.replace(
                    "4cbeea6a36f7aea39a60f2c5d57b1ffd84bfd106", "0" * 40))),
            ("wrong artifact", _flutter_ios_precache_dns_failure(
                url=_FLUTTER_IOS_SKY_ENGINE_URL.replace("sky_engine.zip", "other.zip"))),
            ("URL suffix", _flutter_ios_precache_dns_failure(
                url=_FLUTTER_IOS_SKY_ENGINE_URL + "?fallback=1")),
            ("missing download failure", "\n".join(
                line for line in observed.splitlines() if not line.startswith("Failed to download"))),
            ("missing socket failure", "\n".join(
                line for line in observed.splitlines() if not line.startswith("SocketException"))),
            ("wrong DNS diagnostic", observed.replace("errno = 8", "errno = 7")),
            ("duplicate failure", observed + observed),
        ]
        cases.extend(("mixed " + diagnostic, _flutter_ios_precache_dns_failure(extra=diagnostic + "\n"))
                     for diagnostic in (
                         "TLS certificate verification failed", "SSL handshake failure",
                         "SHA256 checksum mismatch", "MD5 hash mismatch", "integrity violation",
                         "No space left on device", "disk quota exceeded", "storage unavailable",
                         "compiler error: deterministic failure", "Gradle build failed",
                         "Operation timed out", "HTTP 429", "Configuration error",
                         "SocketException: connection reset by peer",
                         "HandshakeException: certificate verification",
                         "Permission denied", "Failed to download https://example.invalid/other.zip",
                     ))
        for label, output in cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                args = argparse.Namespace(platform="ios", arch="arm64", flutter_root=root / "sdk")
                reports, manifest, calls = root / "reports", {"flutter": {}}, []

                def command(argv, log, **options):
                    calls.append(log)
                    log.parent.mkdir(parents=True, exist_ok=True)
                    log.write_text(output, encoding="utf-8")
                    raise RuntimeError("Command failed (1)")

                with (
                    patch.object(ci, "run", side_effect=command),
                    patch.object(ci.time, "sleep") as sleep,
                    patch.object(ci, "annotate_command_failure") as annotate,
                ):
                    with self.assertRaisesRegex(RuntimeError, "Command failed"):
                        ci.run_flutter_precache(args, manifest, reports, {"CI": "true"})

                self.assertEqual([log.name for log in calls], ["flutter-precache.log"])
                sleep.assert_not_called()
                annotate.assert_called_once_with(calls[0], 1, output)
                self.assertEqual(manifest["flutter"]["precache_attempts"], [
                    {"attempt": 1, "log": "reports/flutter-precache.log", "status": "failed"},
                ])

    def test_ios_precache_timeout_and_process_errors_never_retry_dns_output(self):
        for error in (subprocess.TimeoutExpired(["flutter", "precache", "--ios"], 3600),
                      PermissionError("Cannot execute Flutter")):
            with self.subTest(error=error), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                args = argparse.Namespace(platform="ios", arch="arm64", flutter_root=root / "sdk")
                manifest, calls = {"flutter": {}}, []

                def command(argv, log, **options):
                    calls.append(log)
                    log.parent.mkdir(parents=True, exist_ok=True)
                    log.write_text(_flutter_ios_precache_dns_failure(), encoding="utf-8")
                    raise error

                with (
                    patch.object(ci, "run", side_effect=command),
                    patch.object(ci.time, "sleep") as sleep,
                    patch.object(ci, "annotate_command_failure") as annotate,
                ):
                    with self.assertRaises(type(error)) as failure:
                        ci.run_flutter_precache(args, manifest, root / "reports", {})

                self.assertIs(failure.exception, error)
                self.assertEqual(len(calls), 1)
                sleep.assert_not_called()
                code = 124 if isinstance(error, subprocess.TimeoutExpired) else 1
                annotate.assert_called_once_with(calls[0], code, _flutter_ios_precache_dns_failure())
                self.assertEqual(manifest["flutter"]["precache_attempts"][0]["status"], "failed")

    def test_precache_keeps_single_command_behavior_outside_ios_arm64(self):
        for platform, arch in (("macos", "x86_64"), ("android", "universal"),
                               ("ohos", "arm64-v8a"), ("linux", "x64"),
                               ("windows", "x64"), ("web", "web"), ("ios", "x86_64")):
            with self.subTest(platform=platform, arch=arch):
                args = argparse.Namespace(platform=platform, arch=arch, flutter_root=Path("sdk"))
                reports, manifest, env = Path("reports"), {"flutter": {}}, {"CI": "true"}
                self.assertFalse(ci.retryable_ios_precache_dns(
                    _flutter_ios_precache_dns_failure(), platform, arch))
                with (
                    patch.object(ci, "run", side_effect=RuntimeError("Command failed (1)")) as run,
                    patch.object(ci.time, "sleep") as sleep,
                ):
                    with self.assertRaisesRegex(RuntimeError, "Command failed"):
                        ci.run_flutter_precache(args, manifest, reports, env)
                run.assert_called_once_with([ci.flutter(args), "precache", "--" + platform],
                                            reports / "flutter-precache.log", env=env)
                sleep.assert_not_called()
                self.assertEqual(manifest, {"flutter": {}})

    def test_sdk_fetch_preserves_release_tag_for_git_version_discovery(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            upstream = root / "upstream"
            sdk = root / "sdk"
            upstream.mkdir()
            sdk.mkdir()

            def git(cwd, *args):
                return subprocess.check_output(["git", *args], cwd=cwd, text=True,
                                               stderr=subprocess.STDOUT).strip()

            git(upstream, "init")
            git(upstream, "-c", "user.name=CI Test", "-c", "user.email=ci@example.invalid",
                "commit", "--allow-empty", "-m", "Create release fixture")
            git(upstream, "tag", ci.FLUTTER_TAG)
            expected = git(upstream, "rev-parse", "HEAD")
            git(sdk, "init")
            git(sdk, "remote", "add", "origin", str(upstream))
            with patch.object(ci, "FLUTTER_COMMIT", expected):
                ci.checkout_flutter_release(sdk, root / "reports")
            self.assertEqual(git(sdk, "describe", "--tags", "--exact-match"), ci.FLUTTER_TAG)
            self.assertEqual(git(sdk, "rev-parse", "refs/tags/" + ci.FLUTTER_TAG + "^{commit}"), expected)
            self.assertEqual(ci.git_head(sdk), expected)

    def test_sdk_version_rejects_unknown_despite_correct_revision(self):
        version = {"frameworkRevision": ci.FLUTTER_COMMIT,
                   "frameworkVersion": "0.0.0-unknown", "dartSdkVersion": "3.11.5"}
        with self.assertRaisesRegex(RuntimeError, "differs from the pinned release"):
            ci.validate_flutter_version(version)
        version["frameworkVersion"] = ci.FLUTTER_TAG
        ci.validate_flutter_version(version)

    def test_mobile_package_rejects_missing_script_before_staging(self):
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory) / "app-arm64-v8a-release.apk"
            with zipfile.ZipFile(package, "w") as archive:
                for library in ("libflutter.so", "libapp.so", "libqfli_lua.so"):
                    archive.writestr("lib/arm64-v8a/" + library, b"not-yet-inspected")
            with self.assertRaisesRegex(RuntimeError, "Missing arm64-v8a/libqfli_script.so"):
                ci.inspect_mobile(package, argparse.Namespace(platform="android"), Path(directory), ["arm64-v8a"])

    def test_mobile_package_rejects_unrequested_abi(self):
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory) / "app.apk"
            with zipfile.ZipFile(package, "w") as archive:
                archive.writestr("lib/x86_64/libflutter.so", b"not-yet-inspected")
            with self.assertRaisesRegex(RuntimeError, "Unexpected package ABIs"):
                ci.inspect_mobile(package, argparse.Namespace(platform="android"), Path(directory), ["arm64-v8a"])

    def test_android_rejects_4k_arm64_load_alignment(self):
        data = bytearray(120)
        data[:6] = b"\x7fELF\x02\x01"
        struct.pack_into("<HH", data, 16, 3, 183)
        struct.pack_into("<QQQ", data, 24, 0, 64, 120)
        struct.pack_into("<HHHH", data, 54, 56, 1, 64, 0)
        struct.pack_into("<I", data, 64, 1)
        struct.pack_into("<Q", data, 112, 4096)
        with self.assertRaisesRegex(RuntimeError, "below 16 KiB"):
            ci.inspect_elf(data, "arm64-v8a", android=True)
        self.assertEqual(ci.inspect_elf(data, "arm64-v8a")["machine"], 183)

    def test_packaged_assets_must_match_current_source(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "example.lua"
            source.write_text("print('current')", encoding="utf-8")
            with patch.object(ci, "expected_assets", return_value={"example.lua": source}):
                with self.assertRaisesRegex(RuntimeError, "differs from source"):
                    ci.inspect_assets(["data/flutter_assets/example.lua"], lambda _: b"old", Path(directory))

    def test_ohos_profile_refuses_local_developer_execution(self):
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
            with self.assertRaisesRegex(RuntimeError, "requires a GitHub Actions checkout"):
                ci.unsigned_ohos_profile()

    def test_ohos_metadata_requires_structured_api26(self):
        for version in (26, "26"):
            ci.validate_ohos_sdk_metadata({"data": {"apiVersion": version}})
        for metadata in ({"data": {"apiVersion": 24}, "description": "API26"},
                         {"apiVersion": 26}, {"data": []}, {}, None):
            with self.subTest(metadata=metadata):
                with self.assertRaisesRegex(RuntimeError, "expected API26"):
                    ci.validate_ohos_sdk_metadata(metadata)

    def test_ohos_unsigned_profile_preserves_targets_and_unrelated_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "ohos/build-profile.json5"
            path.parent.mkdir()
            profile = {
                "app": {
                    "signingConfigs": [{"name": "fixture", "material": "synthetic-only"}],
                    "products": [
                        {"name": "default", "signingConfig": "fixture",
                         "targetSdkVersion": "6.1.1(24)", "compatibleSdkVersion": "5.1.0(18)",
                         "runtimeOS": "HarmonyOS", "buildOption": {"strictMode": True}},
                        {"name": "alternate", "compileSdkVersion": "6.1.1(24)",
                         "targetSdkVersion": "6.1.1(24)", "compatibleSdkVersion": "5.1.0(18)"},
                    ],
                    "buildModeSet": [{"name": "release"}],
                },
                "modules": [{"name": "entry", "srcPath": "./entry"}],
            }
            ci.write_json(path, profile)
            expected = json.loads(json.dumps(profile))
            expected["app"]["signingConfigs"] = []
            for product in expected["app"]["products"]:
                product.pop("signingConfig", None)
                product.pop("compileSdkVersion", None)
            # Fixtures use JSON, a JSON5 subset. Keep non-OHOS test runners free
            # of the parser installed only in the real OHOS build job.
            with patch.dict(sys.modules, {"json5": json}), patch.object(ci, "ROOT", root):
                with patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
                    with patch.object(ci.subprocess, "check_output", return_value="") as status:
                        ci.unsigned_ohos_profile()
            status.assert_called_once_with(
                ["git", "status", "--porcelain", "--", "ohos/build-profile.json5"],
                cwd=root, text=True)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), expected)

    def test_ohos_profile_rejection_preserves_existing_bytes(self):
        for modified in (True, False):
            with self.subTest(modified=modified), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                path = root / "ohos/build-profile.json5"
                path.parent.mkdir()
                before = (b'{"app":{"signingConfigs":[{"name":"synthetic"}],"products":['
                          b'{"targetSdkVersion":"5.1.0(18)","compatibleSdkVersion":"5.1.0(18)"}]}}\r\n')
                path.write_bytes(before)
                status = " M ohos/build-profile.json5\n" if modified else ""
                error = "modified OHOS build profile" if modified else "Unexpected OHOS SDK targets"
                with patch.dict(sys.modules, {"json5": json}), patch.object(ci, "ROOT", root):
                    with patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
                        with patch.object(ci.subprocess, "check_output", return_value=status):
                            with self.assertRaisesRegex(RuntimeError, error):
                                ci.unsigned_ohos_profile()
                self.assertEqual(path.read_bytes(), before)

    def test_ohos_receiver_requires_hosted_environment_before_commands_or_writes(self):
        environments = ({}, {"GITHUB_ACTIONS": "true"},
                        {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "self-hosted"},
                        {"GITHUB_ACTIONS": "false", "RUNNER_ENVIRONMENT": "github-hosted"})
        for env in environments:
            with self.subTest(env=env), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                args = argparse.Namespace(platform="ohos", output=root / "artifact",
                                          flutter_root=root / "sdk")
                with (
                    patch.object(ci, "ROOT", root), patch.dict(os.environ, env, clear=True),
                    patch.object(ci, "git_head", side_effect=[ci.CORE_COMMIT, ci.FLUTTER_COMMIT]),
                    patch.object(ci, "run") as run,
                    patch.object(ci, "unsigned_ohos_profile") as profile,
                ):
                    with self.assertRaisesRegex(RuntimeError, "GitHub-hosted Actions runner"):
                        ci.build(args, {})
                run.assert_not_called()
                profile.assert_not_called()
                self.assertFalse(args.output.exists())
                self.assertFalse((root / "ohos").exists())

    def test_ohos_receiver_starts_only_after_core_and_flutter_identity_checks(self):
        for heads, message in ((["b" * 40], "Core checkout differs"),
                               ([ci.CORE_COMMIT, "b" * 40], "Flutter checkout differs")):
            with self.subTest(heads=heads):
                args = argparse.Namespace(platform="ohos", flutter_root=Path("synthetic-sdk"))
                with (
                    patch.object(ci, "git_head", side_effect=heads),
                    patch.object(ci, "sync_ohos_receiver") as sync,
                    patch.object(ci, "unsigned_ohos_profile") as profile,
                    patch.object(ci, "run") as run,
                ):
                    with self.assertRaisesRegex(RuntimeError, message):
                        ci.build(args, {})
                sync.assert_not_called()
                profile.assert_not_called()
                run.assert_not_called()

    def test_ohos_receiver_rejects_stale_source_run_attempt_or_core_context(self):
        context = {"source_commit": "a" * 40, "core_commit": ci.CORE_COMMIT,
                   "github_run_id": "123", "github_run_attempt": "2"}
        for field, wrong in (("source_commit", "b" * 40), ("core_commit", "c" * 40),
                             ("github_run_id", "122"), ("github_run_attempt", "1"),
                             ("github_run_attempt", 2)):
            with self.subTest(field=field, wrong=wrong), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                args = argparse.Namespace(output=root / "artifact")
                manifest = {**context, field: wrong}
                with (
                    patch.object(ci, "ROOT", root),
                    patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted",
                                            "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2"}),
                    patch.object(ci, "git_head", return_value=context["source_commit"]),
                    patch.object(ci, "run") as run,
                ):
                    with self.assertRaisesRegex(RuntimeError, "context differs"):
                        ci.sync_ohos_receiver(args, manifest)
                run.assert_not_called()
                self.assertNotIn("ohos_receiver", manifest)
                self.assertFalse(args.output.exists())
                self.assertFalse((root / "ohos").exists())

    def test_ohos_receiver_requires_current_run_and_attempt_without_fallback(self):
        for run_id, attempt in (("", "1"), ("123", ""), ("0", "1"),
                                ("123", "01"), ("123", "true")):
            with self.subTest(run_id=run_id, attempt=attempt), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                args = argparse.Namespace(output=root / "artifact")
                with (
                    patch.object(ci, "ROOT", root),
                    patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted",
                                            "GITHUB_RUN_ID": run_id, "GITHUB_RUN_ATTEMPT": attempt}),
                    patch.object(ci, "git_head", return_value="a" * 40),
                    patch.object(ci, "run") as run,
                ):
                    with self.assertRaisesRegex(RuntimeError, "current Actions run and attempt"):
                        ci.sync_ohos_receiver(args, {})
                run.assert_not_called()
                self.assertFalse(args.output.exists())

    def test_ohos_receiver_sync_or_check_failure_stops_before_hap_and_pass_evidence(self):
        for failed_mode in ("--sync", "--check"):
            with self.subTest(mode=failed_mode), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                args = argparse.Namespace(platform="ohos", output=root / "artifact",
                                          flutter_root=root / "sdk")
                manifest = {"source_commit": "a" * 40, "core_commit": ci.CORE_COMMIT,
                            "github_run_id": "123", "github_run_attempt": "2"}
                calls = []

                def command(argv, log, **options):
                    mode = argv[3]
                    calls.append(mode)
                    log.parent.mkdir(parents=True, exist_ok=True)
                    log.write_text("synthetic " + mode + " diagnostic\n", encoding="utf-8")
                    if mode == failed_mode:
                        raise RuntimeError("synthetic receiver failure")
                    receiver_source_fixture(root)
                    return ""

                with (
                    patch.object(ci, "ROOT", root),
                    patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted",
                                            "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2"}),
                    patch.object(ci, "git_head", side_effect=[ci.CORE_COMMIT, ci.FLUTTER_COMMIT, "a" * 40]),
                    patch.object(ci, "run", side_effect=command),
                    patch.object(ci, "unsigned_ohos_profile") as profile,
                    patch.object(ci, "run_flutter_build") as build,
                ):
                    with self.assertRaisesRegex(RuntimeError, "synthetic receiver failure"):
                        ci.build(args, manifest)
                self.assertEqual(calls, ["--sync"] if failed_mode == "--sync" else ["--sync", "--check"])
                profile.assert_not_called()
                build.assert_not_called()
                self.assertNotIn("ohos_receiver", manifest)
                self.assertFalse((args.output / "reports/ohos-receiver/binding.json").exists())
                self.assertFalse((args.output / "reports/ohos-receiver/core").exists())
                self.assertIn("synthetic", (args.output / "reports/ohos-receiver"
                                           / (failed_mode[2:] + ".log")).read_text(encoding="utf-8"))

    def test_ohos_receiver_withholds_evidence_for_wrong_manifest_pin_or_digest(self):
        for invalid in ("pin", "digest"):
            with self.subTest(invalid=invalid), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                args = argparse.Namespace(output=root / "artifact")
                manifest = {"source_commit": "a" * 40, "core_commit": ci.CORE_COMMIT,
                            "github_run_id": "123", "github_run_attempt": "2"}
                receiver_source_fixture(root)
                source = root / "ohos/entry/src/main/ets/interop/shared/core"
                if invalid == "pin":
                    path = source / "CORE-SOURCE-MANIFEST.json"
                    path.write_bytes(path.read_bytes().replace(ci.CORE_COMMIT.encode("ascii"), b"b" * 40))
                    (source / "CORE-SOURCE.sha256").write_bytes(
                        (hashlib.sha256(path.read_bytes()).hexdigest() + "\n").encode("ascii"))
                else:
                    (source / "CORE-SOURCE.sha256").write_bytes(b"0" * 64 + b"\n")
                with (
                    patch.object(ci, "ROOT", root),
                    patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted",
                                            "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2"}),
                    patch.object(ci, "git_head", return_value="a" * 40),
                    patch.object(ci, "run", return_value=""),
                ):
                    with self.assertRaisesRegex(RuntimeError, "differs from its checked Core binding"):
                        ci.sync_ohos_receiver(args, manifest)
                self.assertNotIn("ohos_receiver", manifest)
                self.assertFalse((args.output / "reports/ohos-receiver/binding.json").exists())
                self.assertFalse((args.output / "reports/ohos-receiver/core").exists())

    def test_ohos_build_runs_flutter_hap_then_pinned_sdk_hvigor_assemble_app(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            args = argparse.Namespace(platform="ohos", arch="arm64-v8a", output=root / "artifact",
                                      flutter_root=root / "sdk")
            source_caps = (ci.ROOT / "toolchain/capabilities.json").read_bytes()
            (root / "toolchain").mkdir()
            (root / "toolchain/capabilities.json").write_bytes(source_caps + b"\n")
            events, copied = [], {}
            manifest = {"source_commit": "a" * 40, "core_commit": ci.CORE_COMMIT,
                        "github_run_id": "123", "github_run_attempt": "2", "device_tests": "not_run"}

            def command(argv, log, **kwargs):
                events.append((argv, log, kwargs))
                if "--sync" in argv:
                    copied.update(receiver_source_fixture(root))
                elif "--check" in argv:
                    self.assertTrue((root / "ohos/entry/src/main/ets/interop/shared/core/index.ets").is_file())
                    self.assertFalse((args.output / "reports/ohos-receiver/core").exists())
                return ""

            with (
                patch.object(ci, "ROOT", root),
                patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted",
                                        "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2"}),
                patch.object(ci, "unsigned_ohos_profile", side_effect=lambda: events.append("profile")) as profile,
                patch.object(ci, "git_head", side_effect=[ci.CORE_COMMIT, ci.FLUTTER_COMMIT, "a" * 40]),
                patch.object(ci, "core_source_binding", return_value=(root, {})),
                patch.object(ci, "run", side_effect=command),
                patch.object(ci.payloads, "capture_app", return_value={"native": "fixture"}),
                patch.object(ci, "collect", side_effect=lambda *unused: events.append("collect")),
            ):
                ci.build(args, manifest)
            profile.assert_called_once_with()
            core = root.parent / "qflistudio-core"
            consumer = root / "ohos/entry/src/main/ets"
            for index, mode in enumerate(("--sync", "--check")):
                self.assertEqual(events[index][0], [
                    sys.executable, "-B", core / "tool/interop/sync_ohos_receiver.py", mode,
                    "--core-root", core, "--core-ref", ci.CORE_COMMIT, "--consumer-root", consumer])
                self.assertEqual(events[index][1], args.output / "reports/ohos-receiver" / (mode[2:] + ".log"))
                self.assertEqual(events[index][2]["cwd"], root)
            self.assertEqual(events[2], "profile")
            retained = args.output / "reports/ohos-receiver/core"
            self.assertEqual({path.relative_to(retained).as_posix(): path.read_bytes()
                              for path in retained.rglob("*") if path.is_file()}, copied)
            source = consumer / "interop/shared/core"
            self.assertEqual({path.relative_to(source).as_posix(): path.read_bytes()
                              for path in source.rglob("*") if path.is_file()}, copied)
            binding = json.loads((args.output / "reports/ohos-receiver/binding.json").read_text(encoding="utf-8"))
            self.assertEqual(binding, manifest["ohos_receiver"])
            self.assertEqual({key: binding[key] for key in ("source_commit", "core_commit", "github_run_id",
                                                           "github_run_attempt")},
                             {"source_commit": "a" * 40, "core_commit": ci.CORE_COMMIT,
                              "github_run_id": "123", "github_run_attempt": "2"})
            self.assertEqual(binding["source_manifest_sha256"],
                             hashlib.sha256(copied["CORE-SOURCE-MANIFEST.json"]).hexdigest())
            resource = root / "ohos/entry/src/main" / ci.OHOS_CAPABILITIES_MEMBER
            expected_caps = ci.canonical_json(ci.capability_document(source_caps))
            self.assertEqual(resource.read_bytes(), expected_caps)
            self.assertEqual(binding["capabilities_sha256"], hashlib.sha256(expected_caps).hexdigest())
            self.assertEqual((args.output / binding["source_manifest"]).read_bytes(),
                             copied["CORE-SOURCE-MANIFEST.json"])
            self.assertEqual((args.output / binding["source_digest"]).read_bytes(), copied["CORE-SOURCE.sha256"])
            self.assertEqual(binding["verification"], "shared_source_synced_and_checked")
            self.assertEqual(binding["runtime_integration"], "not_run")
            self.assertEqual(binding["device_tests"], "not_run")
            self.assertEqual(manifest["device_tests"], "not_run")
            self.assertEqual(events[-1], "collect")
            flutter_calls = [row for row in events if isinstance(row, tuple)
                             and row[0][:3] == [ci.flutter(args), "build", "hap"]]
            self.assertEqual(len(flutter_calls), 1)
            app_calls = [row for row in events if isinstance(row, tuple)
                         and row[0][:2] == ["hvigorw", "assembleApp"]]
            self.assertEqual(len(app_calls), 1)
            argv, log, options = app_calls[0]
            self.assertEqual(argv, [
                "hvigorw", "assembleApp", "--mode", "project", "-p", "product=default",
                "-p", "buildMode=release", "-p", "TARGET_PLATFORM=ohos-arm64",
                "-p", "FLUTTER_TARGET=lib/main.dart", "-p", "TREE_SHAKE_ICONS=true",
                "-p", "TRACK_WIDGET_CREATION=true", "-p", "DART_OBFUSCATION=false",
                "--no-daemon"])
            self.assertEqual(log, args.output / "reports/build-app.log")
            self.assertEqual(options["cwd"], root / "ohos")
            self.assertEqual(options["env"]["FLUTTER_OHOS_STORAGE_BASE_URL"],
                             ci.FLUTTER_OHOS_STORAGE_BASE_URL)
            self.assertEqual(app_calls[0][0][0:2], ["hvigorw", "assembleApp"])

    def test_non_ohos_build_does_not_synchronize_receiver_source(self):
        for platform in ("android", "ios", "macos", "linux", "windows", "web"):
            with self.subTest(platform=platform), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                args = argparse.Namespace(platform=platform, arch="fixture", output=root / "artifact",
                                          flutter_root=root / "sdk")
                with (
                    patch.object(ci, "ROOT", root),
                    patch.object(ci, "git_head", side_effect=[ci.CORE_COMMIT, ci.FLUTTER_COMMIT]),
                    patch.object(ci, "sync_ohos_receiver") as sync,
                    patch.object(ci, "run", return_value=""),
                    patch.object(ci, "core_source_binding", return_value=(root, {})),
                    patch.object(ci.payloads, "capture_app", return_value={}),
                    patch.object(ci.payloads, "capture_app_native", return_value={}),
                    patch.object(ci, "collect"),
                ):
                    manifest = {}
                    ci.build(args, manifest)
                sync.assert_not_called()
                self.assertNotIn("ohos_receiver", manifest)
                self.assertFalse((root / "ohos").exists())

    def test_macos_build_requires_ad_hoc_embedded_framework_signing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = argparse.Namespace(platform="macos", arch="x86_64", output=root / "artifact",
                                      flutter_root=root / "sdk")
            manifest = {}
            with patch.object(ci, "ROOT", root), patch.object(ci, "collect"), \
                    patch.object(ci.payloads, "capture_app", return_value={"native": "fixture", "flutter": "fixture"}):
                with patch.object(ci, "git_head", side_effect=[ci.CORE_COMMIT, ci.FLUTTER_COMMIT]):
                    with patch.object(ci, "core_source_binding", return_value=(root, {})):
                        with patch.object(ci, "run", return_value="") as run:
                            ci.build(args, manifest)
            build_call = next(call for call in run.call_args_list if "build" in call.args[0])
            env = build_call.kwargs["env"]
            self.assertEqual(env["FLUTTER_XCODE_CODE_SIGNING_REQUIRED"], "YES")
            self.assertEqual(env["FLUTTER_XCODE_CODE_SIGN_IDENTITY"], "-")
            self.assertEqual(env["FLUTTER_XCODE_CODE_SIGN_STYLE"], "Manual")

    def test_ios_forwards_project_local_objroot_to_the_actual_flutter_build(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            args = argparse.Namespace(platform="ios", arch="arm64", output=root / "artifact",
                                      flutter_root=root / "sdk")
            manifest = {}
            with patch.object(ci, "ROOT", root), patch.object(ci, "collect"), \
                    patch.object(ci, "git_head", side_effect=[ci.CORE_COMMIT, ci.FLUTTER_COMMIT]), \
                    patch.object(ci, "core_source_binding", return_value=(root, {})), \
                    patch.object(ci.payloads, "capture_app", return_value={}), \
                    patch.object(ci, "run", return_value="") as run:
                ci.build(args, manifest)
            build_call = next(call for call in run.call_args_list if "build" in call.args[0])
            self.assertEqual(build_call.args[0], [ci.flutter(args), "build", "ios", "--release",
                                                "--target", "lib/main.dart", "--no-pub", "--no-codesign",
                                                "--verbose"])
            self.assertEqual(build_call.kwargs["env"]["FLUTTER_XCODE_OBJROOT"],
                             str(root / "build/ios/Intermediates.noindex"))
            self.assertEqual(manifest["status"], "passed")

    def test_failed_intermediate_capture_never_reaches_package_publication(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = argparse.Namespace(platform="linux", arch="x86_64", output=root / "artifact",
                                      flutter_root=root / "sdk")
            manifest = {"packages": [], "installers": [], "application_package": False}
            with patch.object(ci, "ROOT", root), patch.object(ci, "collect") as collect, \
                    patch.object(ci, "git_head", side_effect=[ci.CORE_COMMIT, ci.FLUTTER_COMMIT]), \
                    patch.object(ci, "core_source_binding", return_value=(root, {})), \
                    patch.object(ci, "run", return_value=""), \
                    patch.object(ci.payloads, "capture_app", side_effect=RuntimeError("missing compiler object")):
                with self.assertRaisesRegex(RuntimeError, "missing compiler object"):
                    ci.build(args, manifest)
            collect.assert_not_called()
            self.assertFalse((args.output / "packages").exists())
            self.assertEqual(manifest["packages"], [])
            self.assertFalse(manifest["application_package"])

    def test_android_captures_abi_objects_before_aab_build_and_collection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = argparse.Namespace(platform="android", arch="universal", output=root / "artifact",
                                      flutter_root=root / "sdk")
            manifest, events = {}, []

            def command(argv, *unused, **options):
                if "build" in argv:
                    events.append(argv[argv.index("build") + 1])
                return ""

            def native(*unused, **options):
                events.append("native-capture")
                self.assertEqual(options["phase"], "split_apk_complete_before_aab")
                return "fixture-native"

            def capture(*unused):
                events.append("flutter-capture")
                self.assertEqual(manifest["intermediate_payloads"]["native"], "fixture-native")
                return {"native": "fixture-native", "flutter": "fixture-flutter"}

            with patch.object(ci, "ROOT", root), \
                    patch.object(ci, "git_head", side_effect=[ci.CORE_COMMIT, ci.FLUTTER_COMMIT]), \
                    patch.object(ci, "core_source_binding", return_value=(root, {})), \
                    patch.object(ci, "run", side_effect=command), \
                    patch.object(ci.payloads, "capture_app_native", side_effect=native), \
                    patch.object(ci.payloads, "capture_app", side_effect=capture), \
                    patch.object(ci, "collect", side_effect=lambda *unused: events.append("collect")):
                ci.build(args, manifest)
            self.assertEqual(events, ["apk", "native-capture", "appbundle", "flutter-capture", "collect"])

    def test_macos_package_requires_deep_signature_verification(self):
        for signed in (False, True):
            with self.subTest(signed=signed), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / "pubspec.yaml").write_text("version: 1.0.0+1\n", encoding="utf-8")
                bundle = root / "build/macos/Build/Products/Release/QFLIScript.app"
                for name in ("MacOS/QFLIScript", "Frameworks/FlutterMacOS.framework/FlutterMacOS",
                             "Frameworks/App.framework/App"):
                    path = bundle / "Contents" / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(b"fixture Mach-O")
                (bundle / "Contents/Info.plist").write_bytes(
                    plistlib.dumps({"CFBundleExecutable": "QFLIScript"}))
                output = root / "artifact"
                (output / "reports").mkdir(parents=True)
                args = argparse.Namespace(platform="macos", arch="x86_64", output=output)
                manifest = {"packages": [], "application_package": False}

                def inspect(command, log):
                    if command[0] == "lipo":
                        return "x86_64\n"
                    if command[0] == "nm":
                        return "\n".join("0000 T _" + symbol for symbols in ci.REQUIRED_EXPORTS.values()
                                         for symbol in symbols)
                    if command[:2] == ["codesign", "--verify"] and not signed:
                        raise RuntimeError("App.framework is not signed at all")
                    return "valid on disk\n"

                def image(**job):
                    (job["staging"] / "qfliscript-macos-x86_64.dmg").write_bytes(b"fixture image")
                    return [{"file": "qfliscript-macos-x86_64.dmg", "format": "dmg",
                             "verification": "fixture_verified"}]

                with patch.object(ci, "ROOT", root), patch.object(ci, "inspect_assets", return_value=[]):
                    with patch.object(ci, "run", side_effect=inspect) as run:
                        with patch.object(ci.installers, "create", side_effect=image) as create:
                            if signed:
                                ci.collect(args, manifest, root)
                            else:
                                with self.assertRaisesRegex(RuntimeError, "not signed at all"):
                                    ci.collect(args, manifest, root)
                # An application that fails its inspection never reaches the installer step.
                self.assertEqual(create.call_count, int(signed))
                verify = next(call for call in run.call_args_list
                              if call.args[0][:2] == ["codesign", "--verify"])
                self.assertEqual(verify.args[0], ["codesign", "--verify", "--deep", "--strict",
                                                "--verbose=2", bundle])
                self.assertEqual(verify.args[1], output / "reports/codesign-verification.log")
                self.assertEqual((output / "packages").exists(), signed)
                self.assertEqual(manifest["application_package"], signed)
                if signed:
                    report = json.loads((output / "reports/package-inspection.json").read_text())[0]
                    self.assertEqual(report["signing_verification"],
                                     "deep_strict_verification_passed_not_notarized")
                    job = create.call_args.kwargs
                    self.assertEqual((job["platform"], job["arch"], job["bundle"], job["root"]),
                                     ("macos", "x86_64", bundle, root))
                    self.assertIs(job["run"], run)
                    self.assertEqual([item["path"] for item in manifest["packages"]],
                                     ["packages/qfliscript-macos-x86_64.tar.gz",
                                      "packages/qfliscript-macos-x86_64.dmg"])
                    self.assertEqual(manifest["installers"],
                                     [{"path": "packages/qfliscript-macos-x86_64.dmg", "format": "dmg",
                                       "verification": "fixture_verified"}])

    def test_bridge_check_requires_debugger_and_cancellation_exports(self):
        with self.assertRaisesRegex(RuntimeError, "qfli_lua_debug_new"):
            ci.require_exports(["qfli_lua_version"], "lua")
        with self.assertRaisesRegex(RuntimeError, "qfli_script_token_cancel"):
            ci.require_exports(["qfli_script_version", "qfli_script_process"], "script")

    def test_failed_job_retains_reports_without_success_packages(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "artifact"
            (output / "packages").mkdir(parents=True)
            (output / "packages/app.apk").write_bytes(b"partial")
            (output / "reports").mkdir()
            report = output / "reports/build.log"
            report.write_text("actual failure", encoding="utf-8")
            manifest = {"status": "passed", "application_package": True,
                        "packages": [{"path": "packages/app.apk"}], "verification": "passed",
                        "installers": [{"path": "packages/app.apk"}]}
            ci.finalize(argparse.Namespace(output=output, job_status="failure"), manifest)
            self.assertFalse((output / "packages").exists())
            self.assertEqual(report.read_text(), "actual failure")
            self.assertEqual(manifest["packages"], [])
            self.assertEqual(manifest["installers"], [])
            self.assertFalse(manifest["application_package"])
            self.assertEqual(manifest["status"], "failed")

    def assert_late_finalization_failure(self, fault):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "LICENSE").write_text("License fixture", encoding="utf-8")
            output = root / "artifact"
            (output / "packages").mkdir(parents=True)
            (output / "packages/app.apk").write_bytes(b"candidate package")
            (output / "reports").mkdir()
            (output / "reports/build.log").write_text("Build succeeded", encoding="utf-8")
            (output / "SHA256SUMS").write_text("stale checksums", encoding="utf-8")
            manifest_path = output / "manifest.json"
            ci.write_json(manifest_path, {"status": "passed", "application_package": True,
                                         "packages": [{"path": "packages/app.apk"}],
                                         "installers": [{"path": "packages/app.apk"}],
                                         "verification": "release_compiled_and_package_inspected"})
            argv = ["ci_app_build.py", "finalize", "--platform", "android", "--arch", "universal",
                    "--output-dir", str(output)]
            target = ci.shutil if fault == "copy2" else ci
            with patch.object(ci, "ROOT", root), patch.object(sys, "argv", argv):
                with patch.object(target, fault, side_effect=OSError("injected " + fault + " failure")):
                    with self.assertRaisesRegex(OSError, "injected " + fault + " failure"):
                        ci.main()
            actual = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(actual["status"], "failed")
            self.assertFalse(actual["application_package"])
            self.assertEqual(actual["verification"], "failed_see_reports")
            self.assertEqual(actual["packages"], [])
            self.assertEqual(actual["installers"], [])
            self.assertFalse((output / "packages").exists())
            self.assertFalse((output / "SHA256SUMS").exists())
            self.assertIn("injected " + fault + " failure", (output / "reports/finalize-failure.txt").read_text())
            self.assertEqual((output / "reports/build.log").read_text(), "Build succeeded")

    def test_license_copy_failure_revokes_package_success(self):
        self.assert_late_finalization_failure("copy2")

    def test_checksum_failure_revokes_package_success(self):
        self.assert_late_finalization_failure("digest")

    def test_web_report_distinguishes_source_suite_from_release_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pubspec.yaml").write_text("version: 1.0.0+1\n", encoding="utf-8")
            bundle = root / "build/web"
            (bundle / "assets").mkdir(parents=True)
            for name in ("index.html", "main.dart.js", "flutter_bootstrap.js", "assets/AssetManifest.bin"):
                (bundle / name).write_bytes(b"fixture")
            output = root / "artifact"
            (output / "reports").mkdir(parents=True)
            manifest = {"browser_tests": "flutter_chrome_tests_passed", "release_bundle_browser_tests": "not_run"}
            args = argparse.Namespace(output=output, platform="web", arch="browser")
            with patch.object(ci, "ROOT", root):
                ci.collect(args, manifest, root / "unused-core")
            report = json.loads((output / "reports/package-inspection.json").read_text())[0]
            self.assertEqual(report["browser_tests"], manifest["browser_tests"])
            self.assertEqual(report["release_bundle_browser_tests"], "not_run")
            self.assertEqual(manifest["release_bundle_browser_tests"], "not_run")
            # A browser bundle is deployed, not installed.
            self.assertEqual(manifest["installers"], [])
            self.assertEqual(json.loads((output / "reports/installer-inspection.json").read_text()), [])

    def desktop_fixture(self, root):
        (root / "pubspec.yaml").write_text("name: fixture\nversion: 2.3.4+56\n", encoding="utf-8")
        bundle = root / "build/linux/x64/release/bundle"
        bundle.mkdir(parents=True)
        (bundle / "qfli_lua").write_bytes(b"fixture executable")
        output = root / "artifacts/app-linux-x86_64"
        (output / "reports").mkdir(parents=True)
        return bundle, output, argparse.Namespace(platform="linux", arch="x86_64", output=output)

    def test_installers_are_published_with_the_inspected_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, output, args = self.desktop_fixture(root)
            manifest = {"packages": [], "installers": [], "application_package": False}

            def packages(**job):
                self.assertFalse((output / "packages").exists())
                self.assertTrue(job["work"].is_dir())
                self.assertNotEqual(job["work"], job["staging"])
                created = []
                for suffix in ("rpm", "deb"):
                    name = f"qfliscript-linux-x86_64.{suffix}"
                    (job["staging"] / name).write_bytes(suffix.encode("ascii"))
                    created.append({"file": name, "format": suffix, "verification": "fixture_verified",
                                    "signing": "unsigned_package"})
                return created

            with patch.object(ci, "ROOT", root), patch.object(ci, "inspect_desktop", return_value={}):
                with patch.object(ci.installers, "create", side_effect=packages) as create:
                    ci.collect(args, manifest, root)
            names = ["qfliscript-linux-x86_64.tar.gz", "qfliscript-linux-x86_64.rpm",
                     "qfliscript-linux-x86_64.deb"]
            self.assertEqual([item["path"] for item in manifest["packages"]],
                             ["packages/" + name for name in names])
            for item in manifest["packages"]:
                path = output / item["path"]
                self.assertEqual((item["bytes"], item["sha256"]), (path.stat().st_size, ci.digest(path)))
            self.assertEqual(manifest["installers"],
                             [{"path": "packages/" + name, "format": name.rsplit(".", 1)[1],
                               "verification": "fixture_verified"} for name in names[1:]])
            self.assertEqual(manifest["application_version"], "2.3.4+56")
            self.assertTrue(manifest["application_package"])
            report = json.loads((output / "reports/installer-inspection.json").read_text())
            self.assertEqual([item["file"] for item in report], names[1:])
            job = create.call_args.kwargs
            self.assertEqual((job["platform"], job["arch"], job["bundle"], job["root"]),
                             ("linux", "x86_64", bundle, root))
            self.assertEqual(job["version"], {"name": "2.3.4", "build": "56"})
            self.assertEqual(job["reports"], output / "reports")
            # The staging and scratch directories do not remain next to the artifact.
            self.assertEqual([path.name for path in output.parent.iterdir()], [output.name])

    def test_failed_installer_publishes_no_package(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, output, args = self.desktop_fixture(root)
            manifest = {"packages": [], "installers": [], "application_package": False}

            def partial(**job):
                (job["staging"] / "qfliscript-linux-x86_64.rpm").write_bytes(b"unverified package")
                (job["work"] / "scratch").write_bytes(b"scratch")
                raise RuntimeError("injected installer failure")

            with patch.object(ci, "ROOT", root), patch.object(ci, "inspect_desktop", return_value={}):
                with patch.object(ci.installers, "create", side_effect=partial):
                    with self.assertRaisesRegex(RuntimeError, "injected installer failure"):
                        ci.collect(args, manifest, root)
            # The inspected archive is withheld too: a job publishes all of its packages or none.
            self.assertFalse((output / "packages").exists())
            self.assertEqual([path.name for path in output.parent.iterdir()], [output.name])
            self.assertEqual(manifest, {"packages": [], "installers": [], "application_package": False,
                                        "application_version": "2.3.4+56"})
            self.assertFalse((output / "reports/installer-inspection.json").exists())

    def test_ohos_app_inspector_compares_all_hap_bytes_except_packer_owned_pack_info(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            standalone = root / "entry-default-unsigned.hap"
            app = root / "ohos-default-unsigned.app"
            standalone.write_bytes(ohos_hap(pack_info={"summary": {"app": {
                "bundleName": ci.OHOS_BUNDLE_NAME, "moduleName": "standalone"}}}))
            embedded = ohos_hap(pack_info={"summary": {"app": {
                "bundleName": ci.OHOS_BUNDLE_NAME, "moduleName": "assembled"}}})
            app.write_bytes(ohos_app(embedded))
            report = ci.inspect_ohos_app(app, standalone, ci.OHOS_BUNDLE_NAME)
            self.assertEqual(report["capabilities_sha256"],
                             hashlib.sha256(ohos_capability_bytes()).hexdigest())
            self.assertTrue(report["embedded_hap_payload_matches"])
            self.assertEqual(report["payload_comparison"],
                             "all_hap_member_sha256_except_root_pack.info")
            self.assertEqual(report["app_pack_info_sha256"], report["embedded_pack_info_sha256"])
            app.write_bytes(ohos_app(embedded, pack_info={"summary": {"app": {
                "bundleName": ci.OHOS_BUNDLE_NAME, "moduleName": "changed-inventory"}}}))
            with self.assertRaisesRegex(RuntimeError, "pack.info contents differ"):
                ci.inspect_ohos_app(app, standalone, ci.OHOS_BUNDLE_NAME)

            app.write_bytes(ohos_app(ohos_hap(payload=b"tampered")))
            with self.assertRaisesRegex(RuntimeError, "payload differs from the standalone HAP"):
                ci.inspect_ohos_app(app, standalone, ci.OHOS_BUNDLE_NAME)
            app.write_bytes(ohos_app(embedded, bundle_name="com.example.wrong"))
            with self.assertRaisesRegex(RuntimeError, "pack.info bundleName"):
                ci.inspect_ohos_app(app, standalone, ci.OHOS_BUNDLE_NAME)
            wrong_inner = ohos_hap(
                bundle_name="com.example.wrong",
                pack_info={"summary": {"app": {"bundleName": ci.OHOS_BUNDLE_NAME}}},
            )
            app.write_bytes(ohos_app(wrong_inner))
            with self.assertRaisesRegex(RuntimeError, "Unexpected OHOS bundleName"):
                ci.inspect_ohos_app(app, standalone, ci.OHOS_BUNDLE_NAME)
            app.write_bytes(ohos_app(embedded)[:-22])
            with self.assertRaises((RuntimeError, zipfile.BadZipFile)):
                ci.inspect_ohos_app(app, standalone, ci.OHOS_BUNDLE_NAME)

    def test_ohos_app_inspector_rejects_matching_invalid_capability_resources(self):
        canonical = ohos_capability_bytes()
        document = capability_document(canonical)
        wrong = canonical_json({**document, "revision": document["revision"] + 1})
        cases = (
            ("missing", None, "OHOS HAP is missing resources/rawfile/qfli-toolchain/capabilities.json"),
            ("empty", b"", "capability resource is not the canonical source document"),
            ("trailing-lf", canonical + b"\n", "capability resource is not the canonical source document"),
            ("pretty", json.dumps(document, indent=2).encode("utf-8"),
             "capability resource is not the canonical source document"),
            ("bom", b"\xef\xbb\xbf" + canonical, "capability resource is not the canonical source document"),
            ("escaped", canonical.replace(b'"lua"', b'"\\u006cua"'),
             "capability resource is not the canonical source document"),
            ("wrong-revision", wrong, "capability resource is not the canonical source document"),
            ("invalid-json", b"{", "capability resource is not the canonical source document"),
            ("invalid-utf8", b"\xff", "capability resource is not the canonical source document"),
        )
        for label, capabilities, error in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                hap = ohos_hap(capabilities=capabilities)
                standalone = root / "entry-default-unsigned.hap"
                standalone.write_bytes(hap)
                app = root / "ohos-default-unsigned.app"
                app.write_bytes(ohos_app(hap))
                # Matching HAP copies alone cannot establish canonical source identity.
                with self.assertRaisesRegex(RuntimeError, error):
                    ci.inspect_ohos_app(app, standalone, ci.OHOS_BUNDLE_NAME)

    def test_ohos_app_inspector_rejects_changed_embedded_capability_resources(self):
        for capabilities in (None, ohos_capability_bytes() + b"\n"):
            with self.subTest(capabilities=capabilities), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                standalone = root / "entry-default-unsigned.hap"
                standalone.write_bytes(ohos_hap())
                app = root / "ohos-default-unsigned.app"
                app.write_bytes(ohos_app(ohos_hap(capabilities=capabilities)))
                with self.assertRaisesRegex(RuntimeError, "payload differs from the standalone HAP"):
                    ci.inspect_ohos_app(app, standalone, ci.OHOS_BUNDLE_NAME)

    def test_ohos_collection_retains_the_actual_capability_resource_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pubspec.yaml").write_text("version: 1.0.0+1\n", encoding="utf-8")
            hap = ohos_hap()
            hap_path = root / "build/ohos/hap/entry-default-unsigned.hap"
            hap_path.parent.mkdir(parents=True)
            hap_path.write_bytes(hap)
            app = root / "ohos/build/outputs/default/ohos-default-unsigned.app"
            app.parent.mkdir(parents=True)
            app.write_bytes(ohos_app(hap))
            output = root / "artifacts/app-ohos-arm64-v8a"
            (output / "reports").mkdir(parents=True)
            args = argparse.Namespace(platform="ohos", arch="arm64-v8a", output=output)
            manifest = {}
            with patch.object(ci, "ROOT", root), patch.object(ci, "inspect_mobile", return_value={}):
                ci.collect(args, manifest, root)
            reports = json.loads((output / "reports/package-inspection.json").read_text(encoding="utf-8"))
            with zipfile.ZipFile(output / "packages" / hap_path.name) as archive:
                resource = archive.read(OHOS_CAPABILITIES_MEMBER)
            self.assertEqual(resource, ohos_capability_bytes())
            self.assertEqual(reports[1]["capabilities_sha256"], hashlib.sha256(resource).hexdigest())
            self.assertTrue(manifest["application_package"])

    def test_mobile_packages_are_listed_as_installers_without_the_store_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pubspec.yaml").write_text("version: 1.0.0+1\n", encoding="utf-8")
            abis = ("arm64-v8a", "armeabi-v7a", "x86_64")
            sources = [f"build/app/outputs/flutter-apk/app-{abi}-release.apk" for abi in abis]
            sources += ["build/app/outputs/bundle/release/app-release.aab",
                        "build/ohos/hap/entry-default-unsigned.hap",
                        "ohos/build/outputs/default/ohos-default-unsigned.app",
                        "sdk/build-tools/35.0.0/zipalign"]
            for name in sources:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(name.encode("ascii"))
            expected = {"android": [f"app-{abi}-release.apk" for abi in abis],
                        "ohos": ["entry-default-unsigned.hap", "ohos-default-unsigned.app"]}
            for platform, names in expected.items():
                output = root / "artifacts" / platform
                (output / "reports").mkdir(parents=True)
                args = argparse.Namespace(platform=platform, arch="fixture", output=output)
                manifest = {}
                with patch.object(ci, "ROOT", root), patch.object(ci, "inspect_mobile", return_value={}), \
                        patch.object(ci, "inspect_ohos_app", return_value={"embedded_hap_payload_matches": True}):
                    with patch.object(ci, "run", return_value=""):
                        with patch.dict(os.environ, {"ANDROID_HOME": str(root / "sdk")}):
                            with patch.object(ci.installers, "create") as create:
                                ci.collect(args, manifest, root)
                create.assert_not_called()
                self.assertEqual(manifest["installers"],
                                 [{"path": "packages/" + name, "format": name.rsplit(".", 1)[1],
                                   "verification": "package_inspected_installation_not_run"}
                                  for name in names])
                published = [item["path"] for item in manifest["packages"]]
                self.assertEqual(len(published), len(names) + (platform == "android"))
                self.assertEqual("packages/app-release.aab" in published, platform == "android")
                report = json.loads((output / "reports/installer-inspection.json").read_text())
                self.assertEqual([(item["file"], item["signing"], item["installation"]) for item in report],
                                 [(name, ci.SIGNING[platform], "not_run") for name in names])

    def test_ohos_collection_requires_one_nonempty_app_and_withholds_packages(self):
        cases = (
            ("missing", (), "found 0"),
            ("ambiguous", ("ohos/build/outputs/default/ohos-default-unsigned.app",
                            "build/ohos/app/ohos-default-unsigned.app"), "found 2"),
            ("empty", ("ohos/build/outputs/default/ohos-default-unsigned.app",),
             "Missing or empty application file"),
        )
        for label, app_paths, error in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / "pubspec.yaml").write_text("version: 1.0.0+1\n", encoding="utf-8")
                hap = root / "build/ohos/hap/entry-default-unsigned.hap"
                hap.parent.mkdir(parents=True)
                hap.write_bytes(b"fixture HAP")
                for app_path in app_paths:
                    path = root / app_path
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(b"" if label == "empty" else b"fixture APP")

                output = root / "artifacts/app-ohos-arm64-v8a"
                (output / "reports").mkdir(parents=True)
                args = argparse.Namespace(platform="ohos", arch="arm64-v8a", output=output)
                manifest = {"packages": [], "installers": [], "application_package": False}
                with patch.object(ci, "ROOT", root):
                    with self.assertRaisesRegex(RuntimeError, error):
                        ci.collect(args, manifest, root)

                self.assertFalse((output / "packages").exists())
                self.assertEqual(manifest["packages"], [])
                self.assertEqual(manifest["installers"], [])
                self.assertFalse(manifest["application_package"])

    def test_ohos_collection_accepts_the_relocated_app_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pubspec.yaml").write_text("version: 1.0.0+1\n", encoding="utf-8")
            hap = root / "build/ohos/hap/entry-default-unsigned.hap"
            hap.parent.mkdir(parents=True)
            hap.write_bytes(b"fixture HAP")
            app = root / "build/ohos/app/ohos-default-unsigned.app"
            app.parent.mkdir(parents=True)
            app.write_bytes(b"fixture APP")
            output = root / "artifacts/app-ohos-arm64-v8a"
            (output / "reports").mkdir(parents=True)
            args = argparse.Namespace(platform="ohos", arch="arm64-v8a", output=output)
            manifest = {"packages": [], "installers": [], "application_package": False}
            with patch.object(ci, "ROOT", root), \
                    patch.object(ci, "inspect_mobile", return_value={}), \
                    patch.object(ci, "inspect_ohos_app", return_value={"embedded_hap_payload_matches": True}):
                ci.collect(args, manifest, root)

            self.assertEqual([Path(row["path"]).name for row in manifest["packages"]],
                             ["entry-default-unsigned.hap", "ohos-default-unsigned.app"])
            self.assertTrue(manifest["application_package"])
            self.assertTrue((output / "packages/ohos-default-unsigned.app").is_file())

    def test_ohos_collection_withholds_packages_when_app_payload_is_bad(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pubspec.yaml").write_text("version: 1.0.0+1\n", encoding="utf-8")
            hap = ohos_hap(payload=b"standalone payload")
            hap_path = root / "build/ohos/hap/entry-default-unsigned.hap"
            hap_path.parent.mkdir(parents=True)
            hap_path.write_bytes(hap)
            app_path = root / "ohos/build/outputs/default/ohos-default-unsigned.app"
            app_path.parent.mkdir(parents=True)
            app_path.write_bytes(ohos_app(ohos_hap(payload=b"tampered payload")))
            output = root / "artifacts/app-ohos-arm64-v8a"
            (output / "reports").mkdir(parents=True)
            args = argparse.Namespace(platform="ohos", arch="arm64-v8a", output=output)
            manifest = {"packages": [], "installers": [], "application_package": False}
            with patch.object(ci, "ROOT", root), patch.object(ci, "inspect_mobile", return_value={}):
                with self.assertRaisesRegex(RuntimeError, "payload differs from the standalone HAP"):
                    ci.collect(args, manifest, root)

            self.assertFalse((output / "packages").exists())
            self.assertEqual(manifest["packages"], [])
            self.assertEqual(manifest["installers"], [])
            self.assertFalse(manifest["application_package"])


if __name__ == "__main__":
    unittest.main()

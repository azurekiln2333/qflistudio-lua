"""Source-quality helper regressions; executed only by Actions unittest discovery."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import ci_source_checks as checks


def machine_run(names, *, skipped=(), suite="/checkout/test/example_test.dart", success=True):
    events = [{"type": "suite", "suite": {"id": 0, "path": suite}}]
    for identity, name in enumerate(names):
        events.append({"type": "testStart", "test": {
            "id": identity, "name": name, "suiteID": 0,
        }})
        events.append({"type": "testDone", "testID": identity,
                       "result": "success", "skipped": name in skipped, "hidden": False})
    events.append({"type": "done", "success": success})
    return "compiler startup diagnostic\n" + "\n".join(json.dumps(row) for row in events)


class CloudBoundaryTests(unittest.TestCase):
    def test_refuses_a_local_developer_environment(self):
        for env in ({}, {"GITHUB_ACTIONS": "false", "GITHUB_RUN_ID": "1"},
                    {"GITHUB_ACTIONS": "true"}):
            with self.subTest(env=env), self.assertRaises(RuntimeError):
                checks.require_actions(env)

    def test_accepts_an_actions_environment(self):
        checks.require_actions({"GITHUB_ACTIONS": "true", "GITHUB_RUN_ID": "123"})

    def test_native_contract_has_default_loader_and_compiler_locations(self):
        lua, script, compiled = checks.native_paths("linux", Path("checkout"))
        self.assertEqual(lua, Path("checkout/native/build/linux/libqfli_lua.so"))
        self.assertEqual(script, Path("checkout/native/build/linux/libqfli_script.so"))
        self.assertEqual(compiled, Path("checkout/native/build/linux/script/libqfli_script.so"))
        self.assertTrue(str(checks.native_paths("windows", Path("checkout"))[0]).endswith("libqfli_lua.dll"))

    def test_full_opt_in_and_both_native_bindings_are_in_environment(self):
        with tempfile.TemporaryDirectory() as temporary:
            lua = Path(temporary) / "libqfli_lua.so"
            script = Path(temporary) / "libqfli_script.so"
            lua.write_bytes(b"lua-runtime-placeholder")
            script.write_bytes(b"script-runtime-placeholder")
            with patch.object(checks, "host_platform", return_value="linux"), \
                    patch.object(checks, "native_paths", return_value=(lua, script, script)):
                env = checks.runtime_environment()
        self.assertEqual(env["LUA_CONTENT_FULL"], "1")
        self.assertEqual(env["QFLI_LUA_LIBRARY"], str(lua.resolve()))
        self.assertEqual(env["QFLI_SCRIPT_LIBRARY"], str(script.resolve()))
        self.assertTrue(env["LD_LIBRARY_PATH"].startswith(str(lua.parent.resolve())))

    def test_missing_or_zero_length_native_runtime_is_fatal(self):
        with tempfile.TemporaryDirectory() as temporary:
            lua = Path(temporary) / "libqfli_lua.so"
            script = Path(temporary) / "libqfli_script.so"
            lua.touch()
            with patch.object(checks, "host_platform", return_value="linux"), \
                    patch.object(checks, "native_paths", return_value=(lua, script, script)), \
                    self.assertRaises(RuntimeError):
                checks.runtime_environment()


class OhosProfileTests(unittest.TestCase):
    def test_public_unsigned_profile_has_empty_configs_and_no_material(self):
        profile = """
        {
          "app": {
            "bundleName": "com.example.qfliscript",
            "products": [{"name": "default", "runtimeOS": "OpenHarmony"}],
            "signingConfigs": []
          }
        }
        """
        self.assertEqual(checks.unsigned_ohos_profile_errors(profile), [])

    def test_profile_requires_exact_empty_app_signing_configs(self):
        cases = (
            '{"app":{"products":[],"signingConfigs":[{"name":"default"}]}}',
            '{"app":{"products":[]}}',
            '{"app":{"signingConfigs":{},"products":[]}}',
        )
        for profile in cases:
            with self.subTest(profile=profile):
                errors = checks.unsigned_ohos_profile_errors(profile)
                self.assertTrue(any("signingConfigs" in error for error in errors))

    def test_profile_rejects_bindings_and_credential_material(self):
        cases = (
            '{"app":{"signingConfigs":[],"products":[{"signingConfig":"default"}]}}',
            '{"app":{"signingConfigs":[],"certificate":"fixture-cert"}}',
            '{"app":{"signingConfigs":[],"nested":{"privateKey":"fixture-key"}}}',
            '{"app":{"signingConfigs":[],"nested":{"file":"fixture.p12"}}}',
            '{"app":{"signingConfigs":[],"nested":{"value":"-----BEGIN PRIVATE KEY-----"}}}',
        )
        for profile in cases:
            with self.subTest(profile=profile):
                errors = checks.unsigned_ohos_profile_errors(profile)
                self.assertTrue(errors)
                self.assertTrue(any("signing" in error or "credential" in error for error in errors))

    def test_profile_rejects_duplicate_keys_and_non_json_constants(self):
        for profile in (
            '{"app":{"signingConfigs":[],"signingConfigs":[]}}',
            '{"app":{"signingConfigs":[],"enabled":NaN}}',
            '{"app":{"signingConfigs":[],"enabled":Infinity}}',
            '{"app":{"signingConfigs":[],"enabled":-Infinity}}',
        ):
            with self.subTest(profile=profile):
                self.assertTrue(checks.unsigned_ohos_profile_errors(profile))

    def test_profile_rejects_invalid_structure_without_echoing_input(self):
        for profile in (None, "fixture-private-marker", "[]", "null", "{}",
                        '{"app":[]}', '{"app":null}'):
            with self.subTest(profile=profile):
                errors = checks.unsigned_ohos_profile_errors(profile)
                self.assertTrue(errors)
                self.assertNotIn("fixture-private-marker", " ".join(errors))

    def test_configs_must_be_an_exact_list_and_exist_only_under_app(self):
        for configs in (None, False, {}, "", "[]", ["fixture-config"]):
            with self.subTest(configs=configs):
                errors = checks.unsigned_ohos_profile_errors(json.dumps({
                    "app": {"signingConfigs": configs},
                }))
                self.assertTrue(errors)
        for extra in ({"signingConfigs": []}, {"signing_configs": []}):
            with self.subTest(extra=extra):
                errors = checks.unsigned_ohos_profile_errors(json.dumps({
                    "app": {"signingConfigs": [], "products": [extra]},
                }))
                self.assertTrue(errors)

    def test_even_empty_or_normalized_bindings_are_rejected(self):
        for key in ("signingConfig", "SigningConfig", "signing_config", "signing-config"):
            for value in (None, "", "fixture-config"):
                with self.subTest(key=key, value=value):
                    errors = checks.unsigned_ohos_profile_errors(json.dumps({
                        "app": {"signingConfigs": [], "products": [{key: value}]},
                    }))
                    self.assertTrue(any("bindings" in error for error in errors))
        escaped = '{"app":{"signingConfigs":[],"signing\\u0043onfig":"fixture-config"}}'
        self.assertTrue(checks.unsigned_ohos_profile_errors(escaped))

    def test_credential_fields_are_rejected_recursively_without_values_in_errors(self):
        for key in ("storePassword", "keyPassword", "keyAlias", "storeFile", "certpath",
                    "profile", "material", "signAlg", "apiKey", "accessToken",
                    "credential", "secret", "private_key", "keystoreFile",
                    "certificateData", "signingMaterial"):
            with self.subTest(key=key):
                errors = checks.unsigned_ohos_profile_errors(json.dumps({
                    "app": {"signingConfigs": [], "products": [
                        {"nested": [{key: "fixture-private-marker"}]},
                    ]},
                }))
                self.assertTrue(errors)
                self.assertNotIn("fixture-private-marker", " ".join(errors))

    def test_signing_file_and_pem_values_are_rejected_under_innocuous_keys(self):
        for value in ("fixture.P12", "folder/fixture.p7b", r"C:\fixture\key.pem",
                      "fixture.mobileprovision?fixture=1", "-----BEGIN CERTIFICATE-----",
                      "-----BEGIN ENCRYPTED PRIVATE KEY-----", "-----BEGIN RSA PRIVATE KEY-----"):
            with self.subTest(value=value):
                errors = checks.unsigned_ohos_profile_errors(json.dumps({
                    "app": {"signingConfigs": [], "products": [{"notes": [value]}]},
                }))
                self.assertTrue(errors)
                self.assertNotIn(value, " ".join(errors))

    def test_candidate_guard_reads_only_head_blob_not_baseline_or_working_profile(self):
        for profile, unsigned in (
            ('{"app":{"signingConfigs":[],"products":[]}}', True),
            ('{"app":{"signingConfigs":[],"products":[{"signingConfig":"fixture"}]}}', False),
        ):
            with self.subTest(unsigned=unsigned), patch.object(checks, "git", return_value=profile) as git, \
                    patch.object(Path, "read_text", side_effect=AssertionError("Working files must not be read")):
                errors = checks.committed_ohos_profile_errors()
                self.assertEqual(errors == [], unsigned)
                git.assert_called_once_with("show", "HEAD:ohos/build-profile.json5")


class DartEvidenceTests(unittest.TestCase):
    def test_complete_report_and_required_suite_pass(self):
        report = machine_run(["group required native case"])
        result = checks.validate_dart_events(report, "linux", ("required native case",),
                                             ("test/example_test.dart",))
        self.assertEqual(result["passed_count"], 1)
        self.assertEqual(result["skipped_count"], 0)

    def test_missing_done_or_failed_done_is_fatal(self):
        for report in ("", machine_run(["case"]).rsplit("\n", 1)[0],
                       machine_run(["case"], success=False)):
            with self.subTest(report=report), self.assertRaises(RuntimeError):
                checks.validate_dart_events(report, "linux", ())

    def test_started_but_unfinished_test_is_fatal(self):
        report = machine_run(["case"])
        report = "\n".join(line for line in report.splitlines() if '"type": "testDone"' not in line)
        with self.assertRaises(RuntimeError):
            checks.validate_dart_events(report, "linux", ())

    def test_unregistered_full_acceptance_is_fatal(self):
        with self.assertRaisesRegex(RuntimeError, "unregistered"):
            checks.validate_dart_events(machine_run(["other test"]), "linux",
                                        ("full packaged1282 host runtime acceptance",))

    def test_required_bridge_cannot_be_skipped(self):
        name = checks.MANDATORY_VM[0]
        with self.assertRaises(RuntimeError):
            checks.validate_dart_events(machine_run([name], skipped=(name,)), "linux", (name,))

    def test_all_intentionally_skipped_tests_still_cannot_pass(self):
        name = checks.WINDOWS_REQUIRED[0]
        with self.assertRaisesRegex(RuntimeError, "no visible passing"):
            checks.validate_dart_events(machine_run([name], skipped=(name,)), "linux", ())

    def test_hidden_runner_tests_do_not_establish_visible_execution(self):
        report = machine_run(["runner loading"]).replace('"hidden": false', '"hidden": true')
        with self.assertRaisesRegex(RuntimeError, "no visible passing"):
            checks.validate_dart_events(report, "linux", ())

    def test_one_unfinished_test_is_detected_among_completed_tests(self):
        report = machine_run(["completed case", "unfinished case"])
        report = "\n".join(line for line in report.splitlines()
                           if not ('"type": "testDone"' in line and '"testID": 1' in line))
        with self.assertRaisesRegex(RuntimeError, "did not complete"):
            checks.validate_dart_events(report, "linux", ())

    def test_unknown_skipped_test_is_fatal(self):
        with self.assertRaisesRegex(RuntimeError, "Unexpected skipped"):
            checks.validate_dart_events(machine_run(["visible pass", "silent bridge skip"],
                                                    skipped=("silent bridge skip",)), "linux", ())

    def test_windows_specific_case_may_skip_only_on_linux(self):
        name = checks.WINDOWS_REQUIRED[0]
        report = machine_run(["real executed case", name], skipped=(name,))
        result = checks.validate_dart_events(report, "linux", ("real executed case",))
        self.assertEqual(result["skipped"], [name])
        with self.assertRaises(RuntimeError):
            checks.validate_dart_events(report, "windows", ())

    def test_posix_specific_case_cannot_skip_on_linux(self):
        name = checks.POSIX_REQUIRED[1]
        report = machine_run(["case", name], skipped=(name,))
        checks.validate_dart_events(report, "windows", ("case",))
        with self.assertRaises(RuntimeError):
            checks.validate_dart_events(report, "linux", ())

    def test_absent_file_suite_is_fatal(self):
        with self.assertRaisesRegex(RuntimeError, "did not register a suite"):
            checks.validate_dart_events(machine_run(["case"]), "linux", (), ("test/omitted_test.dart",))

    def test_windows_json_suite_paths_are_normalized(self):
        report = machine_run(["case"], suite="C:\\checkout\\test\\example_test.dart")
        checks.validate_dart_events(report, "windows", ("case",), ("test/example_test.dart",))

    def test_a_failed_visible_test_is_fatal_even_if_done_claims_success(self):
        report = machine_run(["case"]).replace('"result": "success"', '"result": "failure"')
        with self.assertRaisesRegex(RuntimeError, "did not pass"):
            checks.validate_dart_events(report, "linux", ())

    def test_browser_annotation_is_explicit(self):
        self.assertIsNotNone(checks.BROWSER_ANNOTATION.search("@TestOn('browser')\nlibrary;"))
        self.assertIsNone(checks.BROWSER_ANNOTATION.search("import 'package:flutter_test/flutter_test.dart';"))


class PortabilityCoverageTests(unittest.TestCase):
    def fixture(self):
        baseline = {f".trellis/tasks/old/record-{number}.md" for number in range(185)}
        specs = {f".trellis/spec/backend/spec-{number}.md" for number in range(23)}
        groups = {"baselineTasks": sorted(baseline), "specs": sorted(specs),
                  "bootstrapTasks": [".trellis/tasks/00-bootstrap-guidelines/task.json"],
                  "installerTasks": [".trellis/tasks/11-17-app-installer-packages/task.json"],
                  "migrationTasks": [checks.MIGRATION + "task.json"],
                  "runtime": [".trellis/scripts/task.py"],
                  "skills": [".agents/skills/trellis-start/SKILL.md"],
                  "platform": [".codex/hooks.json"]}
        tracked = {name for paths in groups.values() for name in paths}
        return {"schemaVersion": 1, "groups": groups}, tracked, baseline

    def test_complete_tracked_inventory_passes(self):
        document, tracked, baseline = self.fixture()
        self.assertEqual(checks.portable_manifest_errors(document, tracked, baseline), [])

    def test_baseline_must_match_paths_not_only_count(self):
        document, tracked, baseline = self.fixture()
        document["groups"]["baselineTasks"][0] = "some-other-record.md"
        tracked.add("some-other-record.md")
        errors = checks.portable_manifest_errors(document, tracked, baseline)
        self.assertTrue(any("exactly preserve" in error for error in errors))

    def test_new_migration_reports_require_manifest_inclusion(self):
        document, tracked, baseline = self.fixture()
        added = checks.MIGRATION + "research/new-acceptance-report.md"
        tracked.add(added)
        self.assertTrue(any("migrationTasks" in error for error in
                            checks.portable_manifest_errors(document, tracked, baseline)))
        document["groups"]["migrationTasks"].append(added)
        self.assertEqual(checks.portable_manifest_errors(document, tracked, baseline), [])

    def test_manifest_cannot_escape_checkout_or_hide_untracked_file(self):
        document, tracked, baseline = self.fixture()
        document["groups"]["runtime"] = ["../other-product/private.py", "untracked.py"]
        errors = checks.portable_manifest_errors(document, tracked, baseline)
        self.assertTrue(any("Noncanonical" in error for error in errors))
        self.assertTrue(any("not tracked" in error for error in errors))

    def test_all_existing_project_specs_must_be_listed(self):
        document, tracked, baseline = self.fixture()
        document["groups"]["specs"].pop()
        self.assertTrue(any("specs must" in error for error in
                            checks.portable_manifest_errors(document, tracked, baseline)))

    def progress(self):
        return {"schemaVersion": 1, "sessions": [
            {"id": identity, "date": "2026-11-17", "title": f"Historical session {identity}",
             "sourceCommits": [], "evidence": ["preserved receipt"],
             "limits": ["historical, not final acceptance"], "outstanding": []}
            for identity in range(1, 8)], "activeTasks": ["unfinished-task"],
            "preservation": {"journals": "local originals retained"}}

    def test_seven_complete_historical_sessions_pass(self):
        self.assertEqual(checks.progress_errors(self.progress()), [])

    def test_missing_or_duplicated_session_is_fatal(self):
        document = self.progress()
        document["sessions"][-1]["id"] = 6
        self.assertTrue(checks.progress_errors(document))

    def test_limits_and_outstanding_cannot_be_silently_omitted(self):
        document = self.progress()
        document["sessions"][0].pop("outstanding")
        document["sessions"][1]["limits"] = []
        self.assertTrue(checks.progress_errors(document))


class PublicPrivateClosureTests(unittest.TestCase):
    def test_private_and_generated_paths_are_rejected(self):
        for path in (".tmp_bytecode_block.txt", ".trellis/workspace/dev/journal-1.md",
                     ".trellis/.runtime/sessions/session.json", ".trellis/.developer",
                     ".trellis/.current-task", "android/local.properties",
                     "android/private.keystore", "ohos/signing/private.p12",
                     "build/package.apk", "native/build/host/lib.so",
                     "tools/__pycache__/helper.pyc", "ohos/oh_modules/module/index.ts"):
            with self.subTest(path=path):
                self.assertTrue(checks.private_source_path(path))

    def test_public_source_and_instructions_remain_allowed(self):
        for path in ("native/src/qfli_lua.c", ".trellis/project-progress.json",
                     ".trellis/tasks/task/research/evidence.json", "AGENTS.md",
                     ".agents/skills/trellis-start/SKILL.md", "tools/ci_source_checks.py"):
            with self.subTest(path=path):
                self.assertFalse(checks.private_source_path(path))

    def test_minimum_closure_does_not_depend_on_unreferenced_modules(self):
        tracked = checks.REQUIRED_RUNTIME | checks.REQUIRED_SKILLS | checks.REQUIRED_PLATFORM
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in tracked:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("", encoding="utf-8")
            self.assertEqual(checks.public_closure_errors(tracked, root), [])
            entry = root / ".trellis/scripts/task.py"
            entry.write_text("from common.missing_dependency import entry\n", encoding="utf-8")
            errors = checks.public_closure_errors(tracked, root)
            self.assertTrue(any("missing_dependency" in error for error in errors))

    def test_relative_common_import_must_be_tracked(self):
        tracked = checks.REQUIRED_RUNTIME | checks.REQUIRED_SKILLS | checks.REQUIRED_PLATFORM
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in tracked:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("", encoding="utf-8")
            (root / ".trellis/scripts/common/__init__.py").write_text(
                "from .private_missing import run\n", encoding="utf-8")
            errors = checks.public_closure_errors(tracked, root)
            self.assertTrue(any("private_missing" in error for error in errors))


class ChineseScopeTests(unittest.TestCase):
    def test_new_and_replaced_lines_are_checked(self):
        self.assertEqual(checks.added_line_numbers("keep\nold\n", "keep\nnew\nadded\n"), {2, 3})

    def test_unchanged_historical_lines_are_not_new_debt(self):
        self.assertEqual(checks.added_line_numbers("historical\n", "historical\n"), set())

    def test_deletions_do_not_create_new_line_checks(self):
        self.assertEqual(checks.added_line_numbers("keep\ndeleted\n", "keep\n"), set())


if __name__ == "__main__":
    unittest.main()

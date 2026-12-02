"""Source-quality helper regressions; executed only by Actions unittest discovery."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import ci_source_checks as checks


_HOOK_SPEC = importlib.util.spec_from_file_location(
    "trellis_inject_subagent_context",
    checks.ROOT / ".codex/hooks/inject-subagent-context.py",
)
assert _HOOK_SPEC is not None and _HOOK_SPEC.loader is not None
_HOOK = importlib.util.module_from_spec(_HOOK_SPEC)
_HOOK_SPEC.loader.exec_module(_HOOK)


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


class HelperDiscoveryTests(unittest.TestCase):
    def test_portability_regressions_run_in_both_python_modes(self):
        modules = {"tools/test_ci_app_build.py", "tools/test_ci_app_installers.py",
                   "tools/test_ci_payloads.py", "tools/test_ci_source_checks.py",
                   "tools/test_ci_portability.py"}
        with patch.object(checks, "tracked_paths", return_value=modules), \
                patch.object(checks, "run", return_value="Ran 1 test in 0.001s\nOK") as run, \
                patch.object(checks, "write_json") as write:
            checks.helper_tests()
        self.assertEqual(run.call_count, 2)
        self.assertNotIn("-S", run.call_args_list[0].args[0])
        self.assertIn("-S", run.call_args_list[1].args[0])
        for result in write.call_args.args[1]:
            self.assertIn("tools/test_ci_portability.py", result["modules"])

    def test_missing_portability_regression_module_fails_before_execution(self):
        modules = {"tools/test_ci_app_build.py", "tools/test_ci_app_installers.py",
                   "tools/test_ci_payloads.py", "tools/test_ci_source_checks.py"}
        with patch.object(checks, "tracked_paths", return_value=modules), \
                patch.object(checks, "run") as run, \
                self.assertRaisesRegex(RuntimeError, "test_ci_portability"):
            checks.helper_tests()
        run.assert_not_called()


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


class HookCheckoutIntegrationTests(unittest.TestCase):
    def test_actual_implement_context_includes_both_complete_pinned_core_blobs(self):
        self.assertEqual(_HOOK.PINNED_CORE_COMMIT, checks.CORE_COMMIT)
        self.assertEqual(_HOOK.PINNED_CORE_CONTEXT_MANIFEST,
                         ".trellis/tasks/10-09-terminal-polish/implement.jsonl")
        self.assertEqual(_HOOK.PINNED_CORE_CONTEXT_FILES, {
            "../qflistudio-core/lib/editor/terminal_pane.dart": "lib/editor/terminal_pane.dart",
            "../qflistudio-core/lib/services/studio_profile.dart": "lib/services/studio_profile.dart",
        })
        limits = {"max_file_bytes": 0, "max_artifact_bytes": 0, "max_total_bytes": 0}
        with patch.object(_HOOK, "_get_limits", return_value=limits):
            context = _HOOK.get_implement_context(
                str(checks.ROOT), ".trellis/tasks/10-09-terminal-polish"
            )
        core = checks.ROOT.parent / "qflistudio-core"
        for path, relative in _HOOK.PINNED_CORE_CONTEXT_FILES.items():
            expected = checks.git("show", f"{checks.CORE_COMMIT}:{relative}", cwd=core)
            self.assertTrue(expected)
            self.assertIn(f"=== {path} ===", context)
            self.assertIn(expected, context)


class HookContextMaterializationTests(unittest.TestCase):
    OWNER = ".trellis/tasks/10-09-terminal-polish"
    LIMITS = {"max_file_bytes": 0, "max_artifact_bytes": 0, "max_total_bytes": 0}

    def setUp(self):
        # Runner-only fixtures exercise the real reader and formatter. Only
        # read-only Git process responses and the budget config are substituted.
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = (Path(temporary.name) / "repo").resolve()
        self.root.mkdir()
        self.core = self.root.parent / "qflistudio-core"
        (self.core / ".git").mkdir(parents=True)
        self.task = self.root / self.OWNER
        self.task.mkdir(parents=True)
        (self.root / "local.md").write_text("LOCAL_CONTEXT_MARKER", encoding="utf-8")
        (self.task / "prd.md").write_text("TASK_ARTIFACT_MARKER", encoding="utf-8")
        self.rows = [{"file": "local.md", "reason": "local context"}]
        self.blobs = {}
        for number, (path, relative) in enumerate(_HOOK.PINNED_CORE_CONTEXT_FILES.items()):
            target = self.core / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("UNCOMMITTED_CORE_WORKTREE_MARKER", encoding="utf-8")
            self.blobs[relative] = f"PINNED_CORE_CONTENT_{number}\n".encode("utf-8")
            # Exercise both schema spellings through actual materialization.
            self.rows.append({"path" if number == 0 else "file": path, "reason": "core contract"})
        self.write_manifest()
        self.identity_root = self.core
        self.identity_commit = checks.CORE_COMMIT
        self.git_error = None

    def write_manifest(self, rows=None, *, task=None, name="implement.jsonl"):
        directory = self.task if task is None else task
        directory.mkdir(parents=True, exist_ok=True)
        (directory / name).write_text(
            "\n".join(json.dumps(row) for row in (self.rows if rows is None else rows)) + "\n",
            encoding="utf-8",
        )

    def git_response(self, command, **options):
        self.assertEqual(command[:3], ["git", "--no-optional-locks", "--no-replace-objects"])
        self.assertEqual(options["cwd"], self.core)
        self.assertEqual(options["timeout"], 2)
        self.assertTrue(options["check"])
        self.assertEqual(options["env"]["GIT_OPTIONAL_LOCKS"], "0")
        if self.git_error is not None:
            raise self.git_error
        if command[3:] == ["rev-parse", "--show-toplevel", "HEAD"]:
            output = f"{self.identity_root}\n{self.identity_commit}\n".encode("utf-8")
        else:
            self.assertEqual(command[3], "show")
            self.assertTrue(command[4].startswith(checks.CORE_COMMIT + ":"))
            output = self.blobs[command[4].split(":", 1)[1]]
        return subprocess.CompletedProcess(command, 0, stdout=output, stderr=b"")

    def materialize(self, task_dir=OWNER, *, check=False):
        getter = _HOOK.get_check_context if check else _HOOK.get_implement_context
        with patch.object(_HOOK, "_get_limits", return_value=self.LIMITS), \
                patch.object(_HOOK.subprocess, "run", side_effect=self.git_response) as git:
            context = getter(str(self.root), task_dir)
        self.git_calls = git
        self.assertIn("LOCAL_CONTEXT_MARKER", context)
        return context

    def assert_no_core(self, context):
        for content in self.blobs.values():
            self.assertNotIn(content.decode("utf-8"), context)
        self.assertNotIn("UNCOMMITTED_CORE_WORKTREE_MARKER", context)

    def assert_unavailable(self, context, paths=None):
        for path in (_HOOK.PINNED_CORE_CONTEXT_FILES if paths is None else paths):
            self.assertIn(
                f"[Trellis: unavailable context — {path}; "
                "approved pinned-core input could not be verified or loaded]",
                context,
            )
        self.assertNotIn(str(self.root.parent), context)

    def symlink(self, link, target, *, directory=False):
        try:
            link.symlink_to(target, target_is_directory=directory)
        except (NotImplementedError, OSError):
            if os.name == "nt":
                self.skipTest("Windows runner does not permit fixture symlinks")
            raise

    def test_actual_materialization_includes_both_blobs_not_worktree_bytes(self):
        context = self.materialize()
        self.assertIn("TASK_ARTIFACT_MARKER", context)
        for path, relative in _HOOK.PINNED_CORE_CONTEXT_FILES.items():
            self.assertIn(f"=== {path} ===", context)
            self.assertIn(self.blobs[relative].decode("utf-8"), context)
        self.assertNotIn("UNCOMMITTED_CORE_WORKTREE_MARKER", context)
        self.assertNotIn("unavailable context", context)
        self.assertEqual(self.git_calls.call_count, 4)

    def test_other_tasks_and_manifest_path_aliases_cannot_authorize_core(self):
        other = ".trellis/tasks/other"
        self.write_manifest(task=self.root / other)
        for task_dir in (other, self.OWNER + "/.", self.OWNER + "/../10-09-terminal-polish",
                         str(self.task)):
            with self.subTest(task_dir=task_dir):
                self.assert_no_core(self.materialize(task_dir))
                self.git_calls.assert_not_called()

    def test_check_manifest_and_unowned_direct_reads_cannot_authorize_core(self):
        self.write_manifest(name="check.jsonl")
        self.assert_no_core(self.materialize(check=True))
        self.git_calls.assert_not_called()
        for path in _HOOK.PINNED_CORE_CONTEXT_FILES:
            self.assertIsNone(_HOOK._read_file_bytes(str(self.root), path))

    def test_external_file_aliases_absolute_paths_and_traversal_remain_denied(self):
        other = self.core / "lib/editor/other.dart"
        other.write_text("OTHER_EXTERNAL_MARKER", encoding="utf-8")
        cases = (
            "../qflistudio-core/lib/editor/other.dart",
            "../qflistudio-core/lib/editor/./terminal_pane.dart",
            "../qflistudio-core/lib/editor/../editor/terminal_pane.dart",
            r"..\qflistudio-core\lib\editor\terminal_pane.dart",
            str(self.core / "lib/editor/terminal_pane.dart"),
        )
        for path in cases:
            with self.subTest(path=path):
                self.write_manifest([self.rows[0], {"file": path, "reason": "not approved"}])
                context = self.materialize()
                self.assert_no_core(context)
                self.assertNotIn("OTHER_EXTERNAL_MARKER", context)
                self.git_calls.assert_not_called()

    def test_external_directory_entries_do_not_inherit_file_authorization(self):
        (self.core / "lib/editor/context.md").write_text("DIRECTORY_ESCAPE_MARKER", encoding="utf-8")
        self.write_manifest([self.rows[0], {
            "file": "../qflistudio-core/lib/editor", "type": "directory", "reason": "not approved",
        }])
        context = self.materialize()
        self.assertNotIn("DIRECTORY_ESCAPE_MARKER", context)
        self.git_calls.assert_not_called()

    def test_core_revision_and_repository_root_must_match(self):
        for root, commit in ((self.core, "0" * 40), (self.root, checks.CORE_COMMIT)):
            with self.subTest(root=root, commit=commit):
                self.identity_root, self.identity_commit = root, commit
                context = self.materialize()
                self.assert_no_core(context)
                self.assert_unavailable(context)
                self.assertEqual(self.git_calls.call_count, 2)
                self.assertTrue(all(call.args[0][3] == "rev-parse"
                                    for call in self.git_calls.call_args_list))

    def test_git_probe_failure_or_timeout_fails_closed(self):
        for error in (OSError("PRIVATE_ERROR_MARKER"), subprocess.TimeoutExpired("git", 2),
                      subprocess.CalledProcessError(1, "git", stderr="PRIVATE_ERROR_MARKER")):
            with self.subTest(error=type(error).__name__):
                self.git_error = error
                context = self.materialize()
                self.assert_no_core(context)
                self.assert_unavailable(context)
                self.assertNotIn("PRIVATE_ERROR_MARKER", context)

    def test_missing_approved_file_has_notice_without_losing_other_context(self):
        target = self.core / "lib/editor/terminal_pane.dart"
        target.rename(target.with_suffix(".missing"))
        context = self.materialize()
        self.assert_unavailable(context, ("../qflistudio-core/lib/editor/terminal_pane.dart",))
        self.assertIn(self.blobs["lib/services/studio_profile.dart"].decode("utf-8"), context)
        self.assertEqual(self.git_calls.call_count, 2)

    def test_approved_core_file_symlink_escape_is_denied(self):
        outside = self.root.parent / "outside.dart"
        outside.write_text("EXTERNAL_SYMLINK_MARKER", encoding="utf-8")
        target = self.core / "lib/editor/terminal_pane.dart"
        target.rename(target.with_suffix(".original"))
        self.symlink(target, outside)
        context = self.materialize()
        self.assertNotIn(self.blobs["lib/editor/terminal_pane.dart"].decode("utf-8"), context)
        self.assertNotIn("EXTERNAL_SYMLINK_MARKER", context)
        self.assert_unavailable(context, ("../qflistudio-core/lib/editor/terminal_pane.dart",))
        self.assertIn(self.blobs["lib/services/studio_profile.dart"].decode("utf-8"), context)
        self.assertEqual(self.git_calls.call_count, 2)

    def test_core_directory_symlink_cannot_redirect_the_checkout(self):
        redirected = self.root.parent / "redirected-core"
        self.core.rename(redirected)
        self.symlink(self.core, redirected, directory=True)
        context = self.materialize()
        self.assert_no_core(context)
        self.assert_unavailable(context)
        self.git_calls.assert_not_called()

    def test_approved_file_parent_symlink_escape_is_denied(self):
        library = self.core / "lib"
        redirected = self.root.parent / "redirected-lib"
        library.rename(redirected)
        self.symlink(library, redirected, directory=True)
        context = self.materialize()
        self.assert_no_core(context)
        self.assert_unavailable(context)
        self.git_calls.assert_not_called()

    def test_redirected_owner_manifest_cannot_authorize_core(self):
        manifest = self.task / "implement.jsonl"
        redirected = self.root / "redirected-manifest.jsonl"
        manifest.rename(redirected)
        self.symlink(manifest, redirected)
        context = self.materialize()
        self.assert_no_core(context)
        self.assert_unavailable(context)
        self.git_calls.assert_not_called()

    def test_repository_symlink_and_symlink_traversal_escape_stay_denied(self):
        self.symlink(self.root / "core-link", self.core, directory=True)
        for path in ("core-link/lib/editor/terminal_pane.dart",
                     "core-link/../qflistudio-core/lib/editor/terminal_pane.dart"):
            with self.subTest(path=path):
                self.write_manifest([self.rows[0], {"file": path, "reason": "symlink escape"}])
                self.assert_no_core(self.materialize())
                self.git_calls.assert_not_called()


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
                  "runtime": [".trellis/scripts/task.py", *sorted(checks.TRELLIS_METADATA)],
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

    def test_public_metadata_must_remain_named_in_runtime_inventory(self):
        for metadata in checks.TRELLIS_METADATA:
            document, tracked, baseline = self.fixture()
            document["groups"]["runtime"].remove(metadata)
            with self.subTest(metadata=metadata):
                errors = checks.portable_manifest_errors(document, tracked, baseline)
                self.assertTrue(any("runtime omits" in error and metadata in error
                                    for error in errors))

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
                     ".trellis/.current-task", ".trellis/.agents/session.json",
                     ".trellis/.ralph-state.json", ".trellis/.agent-log",
                     ".trellis/.session-id", ".trellis/.plan-log", "android/local.properties",
                     "android/private.keystore", "ohos/signing/private.p12",
                     "build/package.apk", "native/build/host/lib.so",
                     "tools/__pycache__/helper.pyc", "ohos/oh_modules/module/index.ts"):
            with self.subTest(path=path):
                self.assertTrue(checks.private_source_path(path))

    def test_public_source_and_instructions_remain_allowed(self):
        for path in ("native/src/qfli_lua.c", ".trellis/project-progress.json",
                     ".trellis/tasks/task/research/evidence.json", "AGENTS.md",
                     ".trellis/.version", ".trellis/.template-hashes.json",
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

    def test_approved_trellis_metadata_is_required_in_public_closure(self):
        tracked = checks.REQUIRED_RUNTIME | checks.REQUIRED_SKILLS | checks.REQUIRED_PLATFORM
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in tracked:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("", encoding="utf-8")
            for metadata in (".trellis/.version", ".trellis/.template-hashes.json"):
                with self.subTest(metadata=metadata):
                    self.assertIn(metadata, tracked)
                    errors = checks.public_closure_errors(tracked - {metadata}, root)
                    self.assertTrue(any(metadata in error for error in errors))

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
    def test_user_chinese_readmes_are_targets_but_english_readme_is_not(self):
        class Linter:
            HARD = "hard"

            @staticmethod
            def Options():
                return None

            @staticmethod
            def analyze(content, name, options):
                analyzed.append(name)
                return []

        analyzed = []
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in ("README.md", "docs/README.zh-CN.md", "docs/README.zh-TW.md",
                         "docs/other.md"):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("中文示例\n", encoding="utf-8")
            with patch.object(checks, "ROOT", root), \
                    patch.object(checks, "git", side_effect=["", "README.md\ndocs/other.md"]), \
                    patch.object(checks, "run"), \
                    patch.object(checks, "load_module", return_value=Linter), \
                    patch.object(checks, "write_json") as write:
                checks.chinese_checks()
        self.assertEqual(analyzed, ["docs/README.zh-CN.md", "docs/README.zh-TW.md",
                                    "docs/other.md"])
        self.assertEqual([row["path"] for row in write.call_args.args[1]["files"]], analyzed)

    def test_new_and_replaced_lines_are_checked(self):
        self.assertEqual(checks.added_line_numbers("keep\nold\n", "keep\nnew\nadded\n"), {2, 3})

    def test_unchanged_historical_lines_are_not_new_debt(self):
        self.assertEqual(checks.added_line_numbers("historical\n", "historical\n"), set())

    def test_deletions_do_not_create_new_line_checks(self):
        self.assertEqual(checks.added_line_numbers("keep\ndeleted\n", "keep\n"), set())

    def test_hard_failures_expose_path_line_rule_without_source_text(self):
        failure = {"path": "docs/示例.md", "line": 12, "col": 3,
                   "rule": "semicolon", "severity": "hard",
                   "message": "分号连接两个动作", "match": "先开票；再发货"}
        lines = checks.chinese_failure_diagnostics([failure])
        self.assertEqual(lines, [
            "Chinese hard violation: docs/示例.md:12:3 rule=semicolon 分号连接两个动作"])
        self.assertEqual(len(lines), 1)
        self.assertNotIn(failure["match"], lines[0])

    def test_every_hard_failure_gets_its_own_diagnostic_line(self):
        failures = [{"path": "b.md", "line": 2, "col": 1, "rule": "long-sentence",
                     "severity": "hard", "message": "句子过长", "match": "长句"},
                    {"path": "a.md", "line": 5, "col": 4, "rule": "nominalization",
                     "severity": "hard", "message": "虚动词结构", "match": "进行分析"}]
        lines = checks.chinese_failure_diagnostics(failures)
        self.assertEqual(len(lines), len(failures))
        self.assertIn("a.md:5:4 rule=nominalization", lines[1])
        self.assertIn("b.md:2:1 rule=long-sentence", lines[0])


if __name__ == "__main__":
    unittest.main()

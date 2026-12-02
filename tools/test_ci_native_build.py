"""Native build identity regressions; executed only by GitHub Actions."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import ci_native_build as ci


CHECKOUT_SHA = "a" * 40
PR_MERGE_SHA = "b" * 40


class SourceIdentityTests(unittest.TestCase):
    def test_build_manifest_uses_checkout_head_even_with_pr_merge_github_sha(self):
        for event_sha in (PR_MERGE_SHA, None):
            with self.subTest(event_sha=event_sha), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                output = root / "artifacts"
                args = argparse.Namespace(platform="linux", arch="x86_64",
                                          build_dir=root / "objects", output_dir=output,
                                          cmake_args=[])
                environment = {"GITHUB_RUN_ID": "123456789"}
                if event_sha is not None:
                    environment["GITHUB_SHA"] = event_sha
                with patch.dict(os.environ, environment, clear=True), \
                        patch.object(ci.subprocess, "check_output",
                                     return_value=CHECKOUT_SHA + "\n") as check_output, \
                        patch.object(ci, "run", side_effect=RuntimeError("fixture build failure")) as run:
                    with self.assertRaisesRegex(RuntimeError, "fixture build failure"):
                        ci.build(args)

                check_output.assert_called_once_with(
                    ["git", "rev-parse", "HEAD"], cwd=ci.ROOT, text=True,
                )
                run.assert_called_once_with(["cmake", "--version"], output / "reports/cmake-version.txt")
                manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(manifest["source_commit"], CHECKOUT_SHA)
                self.assertNotEqual(manifest["source_commit"], PR_MERGE_SHA)
                self.assertEqual(manifest["github_run_id"], "123456789")
                self.assertEqual(manifest["platform"], "linux")
                self.assertEqual(manifest["architecture"], "x86_64")
                self.assertEqual(manifest["status"], "failed")
                self.assertEqual(manifest["verification"], "not_completed")
                self.assertFalse(manifest["application_package"])

    def test_git_identity_failure_does_not_fall_back_to_pr_merge_sha(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = argparse.Namespace(platform="linux", arch="x86_64",
                                      build_dir=root / "objects", output_dir=root / "artifacts")
            with patch.dict(os.environ, {"GITHUB_SHA": PR_MERGE_SHA}, clear=True), \
                    patch.object(ci.subprocess, "check_output", side_effect=subprocess.CalledProcessError(
                        128, ["git", "rev-parse", "HEAD"])) as check_output, \
                    patch.object(ci, "run") as run:
                with self.assertRaises(subprocess.CalledProcessError):
                    ci.build(args)

            check_output.assert_called_once_with(
                ["git", "rev-parse", "HEAD"], cwd=ci.ROOT, text=True,
            )
            run.assert_not_called()
            self.assertFalse((root / "artifacts/manifest.json").exists())


if __name__ == "__main__":
    unittest.main()

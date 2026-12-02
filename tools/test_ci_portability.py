"""Regressions for public Trellis metadata and the user documentation layout."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import check_clone_portability as ci


class PortabilityContractTests(unittest.TestCase):
    def test_metadata_does_not_require_ignored_template_files(self):
        ledger = {"__version": 2, "hashes": {".pi/agents/example.md": "a" * 64}}
        self.assertEqual(ci.trellis_metadata_errors("0.6.17\n", ledger), [])

    def test_clean_metadata_read_does_not_open_ignored_templates(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            metadata = root / ".trellis"
            metadata.mkdir()
            (metadata / ".version").write_text("0.6.17\n", encoding="utf-8")
            (metadata / ".template-hashes.json").write_text(json.dumps({
                "__version": 2, "hashes": {".pi/agents/example.md": "a" * 64},
            }), encoding="utf-8")
            with patch.object(ci, "ROOT", root):
                ci.check_trellis_metadata()
            self.assertFalse((root / ".pi").exists())

    def test_metadata_rejects_nonportable_paths_and_invalid_hashes(self):
        for name in ("../outside", "/absolute", "C:/absolute", "a\\b", "a/../b",
                     ".", "./a", "a//b", "a/"):
            with self.subTest(name=name):
                self.assertTrue(ci.trellis_metadata_errors("0.6.17", {
                    "__version": 2, "hashes": {name: "a" * 64}}))
        for version, ledger in (("0.6.16", {"__version": 2, "hashes": {"a": "a" * 64}}),
                                ("0.6.17", {"__version": 1, "hashes": {"a": "a" * 64}}),
                                ("0.6.17", {"__version": 2, "hashes": {"a": "bad"}})):
            self.assertTrue(ci.trellis_metadata_errors(version, ledger))

    def test_metadata_requires_nonempty_schema_two_hash_map(self):
        for ledger in (None, [], {}, {"__version": 2, "hashes": {}},
                       {"__version": 2, "hashes": []},
                       {"__version": 2, "hashes": {"a": "a" * 64}, "extra": True}):
            with self.subTest(ledger=ledger):
                self.assertTrue(ci.trellis_metadata_errors("0.6.17", ledger))

    def documents(self):
        return {name: "# QFLIScript\n" + "\n" * 39
                + ("Developer documentation: [docs/development.md](docs/development.md)\n"
                   if name == "README.md" else "开发文档：[development.md](development.md)\n")
                for name in ci.USER_READMES}

    def test_user_docs_link_to_developer_notes_without_checkout_instructions(self):
        tracked = {*ci.USER_READMES, ci.DEVELOPMENT_DOC}
        self.assertEqual(ci.readme_layout_errors(tracked, self.documents()), [])

    def test_user_docs_reject_old_location_and_broken_developer_link(self):
        tracked = {*ci.USER_READMES, ci.DEVELOPMENT_DOC}
        self.assertTrue(ci.readme_layout_errors(tracked | {"README.zh-CN.md"}, self.documents()))
        docs = self.documents()
        docs["README.md"] = docs["README.md"].replace("(docs/development.md)", "(../development.md)")
        self.assertTrue(ci.readme_layout_errors(tracked, docs))
        self.assertTrue(ci.readme_layout_errors(tracked - {ci.DEVELOPMENT_DOC}, self.documents()))

    def test_readme_content_and_line_limits_are_required(self):
        tracked = {*ci.USER_READMES, ci.DEVELOPMENT_DOC}
        for content in (None, "", "# Too short\n[Development](docs/development.md)\n",
                        "# Too long\n" + "\n" * 100
                        + "[Development](docs/development.md)\n"):
            docs = self.documents()
            if content is None:
                docs.pop("README.md")
            else:
                docs["README.md"] = content
            with self.subTest(content=content):
                self.assertTrue(ci.readme_layout_errors(tracked, docs))

    def test_user_readmes_reject_developer_checkout_paths(self):
        tracked = {*ci.USER_READMES, ci.DEVELOPMENT_DOC}
        for path in ("../qflistudio-core", "../qflistudio-core/vendor/re_editor",
                     "../qfli_studio_core/vendor/re_editor"):
            docs = self.documents()
            docs["README.md"] = docs["README.md"].replace("# QFLIScript", "# " + path)
            with self.subTest(path=path):
                self.assertTrue(ci.readme_layout_errors(tracked, docs))

    def test_readmes_require_literal_final_markdown_developer_link(self):
        tracked = {*ci.USER_READMES, ci.DEVELOPMENT_DOC}
        docs = self.documents()
        docs["README.md"] = docs["README.md"].replace(
            "[docs/development.md](docs/development.md)", "docs/development.md")
        self.assertTrue(ci.readme_layout_errors(tracked, docs))
        docs = self.documents()
        docs["README.md"] += "More instructions after the developer link.\n"
        self.assertTrue(ci.readme_layout_errors(tracked, docs))


if __name__ == "__main__":
    unittest.main()

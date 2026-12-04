"""Hosted-only executable protocol regressions. Not a Next-UID/device gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import tempfile
import time
import unittest

DRIVER: Path
PROTOCOL = "qfli-toolchain/1"
REJECTION = b"qfli-toolchain: invalid request\n"
SESSION = "0123456789abcdef0123456789abcdef"
COMMON = {"protocol", "sessionId", "seq", "event"}
EVENT_FIELDS = {
    "accepted": {"lease"},
    "stdout": {"text"},
    "stderr": {"text"},
    "artifact": {"artifact"},
    "done": {"exitCode", "outputTruncated"},
    "error": {"code", "text", "exitCode", "outputTruncated"},
}


class DriverTests(unittest.TestCase):
    # Next design.md §2 frozen catalog applicationIds. The driver has no catalog
    # knowledge, so A46 asserts only that these lexically valid names parse.
    FROZEN_PACKAGES = (
        "com.azurekiln.qfli.cpp.toolchain",
        "com.azurekiln.qfli.dart.toolchain",
        "com.azurekiln.qfli.go.toolchain",
        "com.azurekiln.qfli.java.toolchain",
        "com.azurekiln.qfli.json.toolchain",
        "com.azurekiln.qfli.script.toolchain",
        "com.azurekiln.qfli.note.toolchain",
        "com.azurekiln.qfli.pyflow.toolchain",
        "com.azurekiln.qfli.rust.toolchain",
        "com.azurekiln.qfli.sql.toolchain",
        "com.azurekiln.qfli.web.toolchain",
    )

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="qfli-driver-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.project = self.root / "project"
        self.project.mkdir(mode=0o700)
        self.session = self.root / "session"
        self.session.mkdir(mode=0o700)
        self.output = self.session / "output"
        self.output.mkdir(mode=0o700)
        self.assets = self.root / "assets"
        self.assets.mkdir(mode=0o700)
        self.request_path = self.session / "request.json"
        self.entry = self.project / "main.lua"
        self.entry.write_text("io.write('ok\\n')", encoding="utf-8")
        self.request = {
            "protocol": PROTOCOL,
            "sessionId": SESSION,
            "action": "run",
            "language": "lua",
            "projectRoot": str(self.project),
            "entry": "main.lua",
            "outputDir": str(self.output),
            "assetsRoot": str(self.assets),
            "timeoutMs": 3000,
            "stdinPresent": False,
            "argv": [],
            "lease": {
                "packageName": "com.azurekiln.qfli.script.toolchain",
                "longVersionCode": "1",
                "abi": "arm64-v8a" if platform.machine() in {"aarch64", "arm64"} else "x86_64",
                "manifestSha256": "a" * 64,
            },
        }

    def request_bytes(self) -> bytes:
        return json.dumps(self.request, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    def write_request(self, raw: bytes | None = None) -> None:
        self.request_path.write_bytes(self.request_bytes() if raw is None else raw)
        self.request_path.chmod(0o600)

    @staticmethod
    def cleanup_process(process: subprocess.Popen[bytes]) -> None:
        # start() owns a fresh PGID equal to this leader PID. Descendants may
        # retain it after the leader exits or after communicate() succeeds.
        if getattr(process, "_qfli_group_cleaned", False):
            return
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=5)
        process._qfli_group_cleaned = True

    def start(self, raw: bytes | None = None, mode: int = 0o600) -> subprocess.Popen[bytes]:
        self.write_request(raw)
        self.request_path.chmod(mode)
        process = subprocess.Popen(
            [str(DRIVER), "--qfli-request", str(self.request_path)],
            cwd=self.project,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
        self.addCleanup(self.cleanup_process, process)
        return process

    def invoke(self, data: bytes = b"", raw: bytes | None = None, mode: int = 0o600):
        process = self.start(raw, mode)
        try:
            stdout, stderr = process.communicate(data, timeout=10)
            return process.returncode, stdout, stderr
        finally:
            self.cleanup_process(process)

    def events(self, result, expected_lease=None):
        code, stdout, stderr = result
        self.assertEqual(stderr, b"")
        self.assertTrue(stdout.endswith(b"\n"))
        self.assertLessEqual(len(stdout), 1048576)
        lines = stdout.splitlines(keepends=True)
        self.assertLessEqual(len(lines), 8192)
        frames = []
        retained = 0
        terminals = 0
        for seq, line in enumerate(lines, 1):
            self.assertLessEqual(len(line), 65536)
            self.assertTrue(line.endswith(b"\n"))
            frame = json.loads(line.decode("utf-8", "strict"))
            kind = frame["event"]
            self.assertIn(kind, EVENT_FIELDS)
            self.assertEqual(set(frame), COMMON | EVENT_FIELDS[kind])
            self.assertEqual(frame["protocol"], PROTOCOL)
            self.assertEqual(frame["sessionId"], SESSION)
            self.assertIs(type(frame["seq"]), int)
            self.assertEqual(frame["seq"], seq)
            if kind in {"stdout", "stderr", "error"}:
                text_bytes = frame["text"].encode("utf-8")
                retained += len(text_bytes)
                if kind != "error":
                    self.assertLessEqual(len(text_bytes), 4096)
            if kind in {"done", "error"}:
                terminals += 1
                self.assertEqual(seq, len(lines))
                self.assertIs(type(frame["exitCode"]), int)
                self.assertEqual(frame["exitCode"], code)
                self.assertIs(type(frame["outputTruncated"]), bool)
            frames.append(frame)
        self.assertEqual(terminals, 1)
        self.assertLessEqual(retained, 131072)
        self.assertEqual(frames[0]["event"], "accepted")
        if expected_lease is None:
            expected_lease = self.request["lease"]
        self.assertEqual(frames[0]["lease"], expected_lease)
        self.assertEqual(sum(f["event"] == "accepted" for f in frames), 1)
        return frames

    @staticmethod
    def text(frames, stream="stdout") -> str:
        return "".join(frame["text"] for frame in frames if frame["event"] == stream)

    def assert_rejection(self, result) -> None:
        code, stdout, stderr = result
        self.assertEqual(code, 2)
        self.assertEqual(stdout, b"")
        self.assertEqual(stderr, REJECTION)
        self.assertLessEqual(len(stderr), 4096)
        self.assertFalse((self.project / "side-effect").exists())
        self.assertEqual(list(self.output.iterdir()), [])

    def test_preaccept_closed_correlation_and_fixed_rejection(self) -> None:
        self.entry.write_text("io.open('side-effect','w'):write('bad')", encoding="utf-8")
        base = self.request_bytes()
        vectors = [
            b"[]", b"{", base + b"x", b"\xef\xbb\xbf" + base,
            base.replace(b'"protocol":"qfli-toolchain/1",', b""),
            base.replace(b'"sessionId":"' + SESSION.encode() + b'",', b""),
            base.replace(b'"qfli-toolchain/1"', b'"qfli-toolchain/2"'),
            base.replace(SESSION.encode(), b"0123456789abcdef0123456789abcdeF"),
            base.replace(SESSION.encode(), b"short"),
            base.replace(b'"lease":{', b'"lease":{"unknown":1,'),
            base.replace(b'"longVersionCode":"1",', b""),
            base.replace(b'"longVersionCode":"1"', b'"longVersionCode":1'),
            base.replace(b'"longVersionCode":"1"', b'"longVersionCode":"01"'),
            base.replace(b'"abi":"x86_64"', b'"abi":"other"').replace(b'"abi":"arm64-v8a"', b'"abi":"other"'),
            base.replace(b'"manifestSha256":"' + b"a" * 64 + b'"', b'"manifestSha256":"wrong"'),
            base.replace(b'"protocol":', b'"extra":0,"protocol":', 1),
            base.replace(b'"language":"lua"', b'"language":"lua","language":"lua"'),
            base.replace(b'"language":"lua"', b'"language":"\\ud800"'),
            base.replace(b'"language":"lua"', b'"language":"\xff"'),
            base.replace(b'"lease":', b'"lease":null,"ignored":', 1),
            base.replace(b'"packageName":"com.azurekiln.qfli.script.toolchain"', b'"packageName":"invalid-name"'),
            base.replace(b'"packageName":"com.azurekiln.qfli.script.toolchain"', b'"packageName":"bad\\u0000name"'),
            base + b" " * 65536,
        ]
        for raw in vectors:
            with self.subTest(raw=raw[:120]):
                self.assert_rejection(self.invoke(raw=raw))
        self.assert_rejection(self.invoke(mode=0o644))
        self.session.chmod(0o755)
        self.assert_rejection(self.invoke())
        self.session.chmod(0o700)
        self.write_request()
        saved = self.session / "saved.json"
        self.request_path.rename(saved)
        self.request_path.symlink_to(saved)
        # Invoke directly so start() cannot replace the symlink contents.
        process = subprocess.run(
            [str(DRIVER), "--qfli-request", str(self.request_path)], input=b"",
            capture_output=True, cwd=self.project, timeout=10,
        )
        self.assert_rejection((process.returncode, process.stdout, process.stderr))

    def test_lease_decimal_bounds_compiled_abi_and_semantic_nul(self) -> None:
        for version in ("0", "01", "-1", "+1", " 1", "1 ", "1.0", "1e3", "9223372036854775808", "9" * 20):
            with self.subTest(version=version):
                self.request["lease"]["longVersionCode"] = version
                self.assert_rejection(self.invoke())
        self.request["lease"]["longVersionCode"] = "9223372036854775807"
        self.assertEqual(self.events(self.invoke())[-1]["exitCode"], 0)
        self.request["lease"]["abi"] = "x86_64" if self.request["lease"]["abi"] == "arm64-v8a" else "arm64-v8a"
        self.assert_rejection(self.invoke())
        self.request["lease"]["abi"] = "arm64-v8a" if platform.machine() in {"aarch64", "arm64"} else "x86_64"
        for field, value in (("entry", "main\0.lua"), ("argv", ["a\0b"])):
            with self.subTest(field=field):
                original = self.request[field]
                self.request[field] = value
                frames = self.events(self.invoke())
                self.assertEqual([f["event"] for f in frames], ["accepted", "error"])
                self.assertEqual(frames[-1]["code"], "bad_request")
                self.request[field] = original

    def test_byte_derived_parser_budget_duplicates_and_numeric_tokens(self) -> None:
        base = self.request_bytes()
        for token in (b"1000.5", b"1000.0", b"1e3", b"1E+3", b"9223372036854775808"):
            with self.subTest(token=token):
                frames = self.events(self.invoke(raw=base.replace(b'"timeoutMs":3000', b'"timeoutMs":' + token)))
                self.assertEqual([f["event"] for f in frames], ["accepted", "error"])
                self.assertEqual(frames[-1]["code"], "bad_request")
        for value in (b"[" * 12000 + b"0" + b"]" * 12000, b"[" + b"0," * 12000 + b"0]"):
            raw = base[:-1] + b',"options":{"unknown":' + value + b"}}"
            self.assertLessEqual(len(raw), 65536)
            frames = self.events(self.invoke(raw=raw))
            self.assertEqual([f["event"] for f in frames], ["accepted", "error"])
            self.assertEqual(frames[-1]["code"], "bad_request")
        deep_duplicate = b"[" * 4000 + b'{"a":1,"\\u0061":2}' + b"]" * 4000
        for value in (deep_duplicate, b'{"a\\u0000b":1,"a\\u0000b":2}', b'[{"x":0,"x":1}]'):
            self.assert_rejection(self.invoke(raw=base[:-1] + b',"options":{"x":' + value + b"}}"))
        exact = base + b" " * (65536 - len(base))
        self.assertEqual(self.events(self.invoke(raw=exact))[-1]["exitCode"], 0)
        self.assert_rejection(self.invoke(raw=exact + b" "))

    def test_package_name_a46_grammar_and_stages(self) -> None:
        # Accepted execution must preserve the sealed project snapshot.
        self.entry.write_text("io.write('ran')", encoding="utf-8")
        base = self.request_bytes()
        marker = b'"packageName":"com.azurekiln.qfli.script.toolchain"'
        self.assertIn(marker, base)

        def raw_for(literal: bytes) -> bytes:
            assert marker in base
            return base.replace(marker, b'"packageName":' + literal, 1)

        def assert_rejection_raw(raw: bytes) -> None:
            (self.project / "side-effect").unlink(missing_ok=True)
            result = self.invoke(raw=raw)
            self.assert_rejection(result)
            # Fixed preaccept tuple: no JSONL, one bounded raw diagnostic, no effect.
            self.assertEqual(result[1], b"")
            self.assertEqual(len(result[2]), len(REJECTION))
            self.assertFalse((self.project / "side-effect").exists())
            self.assertEqual(list(self.output.iterdir()), [])

        def assert_accepted_raw(raw: bytes, expected: dict) -> None:
            (self.project / "side-effect").unlink(missing_ok=True)
            try:
                frames = self.events(self.invoke(raw=raw), expected_lease=expected)
                self.assertEqual(frames[0]["event"], "accepted")
                self.assertEqual(frames[0]["lease"], expected)
                self.assertEqual(self.text(frames), "ran")
                self.assertEqual(frames[-1]["event"], "done")
                self.assertEqual(frames[-1]["exitCode"], 0)
            finally:
                (self.project / "side-effect").unlink(missing_ok=True)

        def assert_manifest_invalid_raw(raw: bytes, expected: dict) -> None:
            (self.project / "side-effect").unlink(missing_ok=True)
            frames = self.events(self.invoke(raw=raw), expected_lease=expected)
            self.assertEqual([frame["event"] for frame in frames], ["accepted", "error"])
            self.assertEqual(frames[0]["lease"], expected)
            self.assertEqual(self.text(frames), "")
            self.assertEqual(frames[-1]["code"], "manifest_invalid")
            self.assertEqual(frames[-1]["exitCode"], 2)
            self.assertFalse((self.project / "side-effect").exists())

        def assert_semantic_after_accept(raw: bytes, expected: dict, code: str) -> None:
            frames = self.events(self.invoke(raw=raw))
            self.assertEqual(frames[0]["event"], "accepted")
            self.assertEqual(frames[0]["lease"], expected)
            self.assertEqual(self.text(frames), "")
            self.assertEqual(frames[-1]["event"], "error")
            self.assertEqual(frames[-1]["code"], code)
            self.assertEqual(frames[-1]["exitCode"], 2)
            self.assertFalse((self.project / "side-effect").exists())

        def lease_for(package: str) -> dict:
            expected = dict(self.request["lease"])
            expected["packageName"] = package
            return expected

        def escaped(name: str) -> bytes:
            # Every character as an uppercase four-digit \uXXXX escape, no literal ASCII.
            return b'"' + b"".join(b"\\u%04X" % ord(c) for c in name) + b'"'

        # --- Accepted: 3-byte minimum, case, underscore/digit continuations,
        # keyword-shaped names and the eleven frozen catalog IDs. All are
        # echoed exactly with no identity assumption.
        for name in ("a.b", "A.B0_", "com.Example_tool.V2", "a.class", "a.android",
                     *self.FROZEN_PACKAGES):
            with self.subTest(positive=name):
                self.assertLessEqual(len(name.encode()), 223)
                self.assertGreaterEqual(len(name.encode()), 3)
                expected = lease_for(name)
                raw = raw_for(json.dumps(name).encode())
                if name == self.request["lease"]["packageName"]:
                    assert_accepted_raw(raw, expected)
                else:
                    assert_manifest_invalid_raw(raw, expected)

        # --- Lexically valid 222 and 223 decoded byte ceilings. The current
        # Lua driver then reports manifest_invalid for a non-owner package.
        for count, size in ((220, 222), (221, 223)):
            name = "a." + "a" * count
            with self.subTest(bytes=size):
                self.assertEqual(len(name.encode()), size)
                assert_manifest_invalid_raw(raw_for(json.dumps(name).encode()), lease_for(name))

        # --- Escape spelling is not the limit. Literal 3-byte and entirely
        # escaped 223-byte names pass the lexical stage, then correlate as owner
        # mismatches in this Lua driver.
        assert_manifest_invalid_raw(raw_for(b'"a.b"'), lease_for("a.b"))
        assert_manifest_invalid_raw(raw_for(b'"\\u0061\\u002eb"'), lease_for("a.b"))
        wide = "a." + "A" * 221
        self.assertEqual(len(wide.encode()), 223)
        self.assertEqual(len(escaped(wide)), 6 * 223 + 2)
        assert_manifest_invalid_raw(raw_for(escaped(wide)), lease_for(wide))

        # Preaccept probes must reveal any accidental entry execution.
        # Keep valid lexical-stage probes snapshot-stable. A project write would
        # correctly become payload_integrity after execution, obscuring the
        # package-name admission/correlation assertions.
        self.entry.write_text("io.write('ran')", encoding="utf-8")
        # --- Preaccept rejection: 224 and 256 decoded bytes, escaped 224 as well.
        for count, size in ((222, 224), (254, 256)):
            name = "a." + "a" * count
            with self.subTest(over=size):
                self.assertEqual(len(name.encode()), size)
                assert_rejection_raw(raw_for(json.dumps(name).encode()))
        over_escaped = "a." + "A" * 222
        self.assertEqual(len(over_escaped.encode()), 224)
        assert_rejection_raw(raw_for(escaped(over_escaped)))

        # --- Preaccept rejection: length/segment shape.
        for name in ("", "a", "ab", ".a", "a.", "a..b", ".", "..", "a.b.", ".a.b"):
            with self.subTest(shape=name):
                assert_rejection_raw(raw_for(json.dumps(name).encode()))

        # --- Preaccept rejection: segment start is an ASCII letter only.
        for name in ("1a.b", "_a.b", "a.1b", "a._b", "a.$b"):
            with self.subTest(start=name):
                assert_rejection_raw(raw_for(json.dumps(name).encode()))

        # --- Preaccept rejection: punctuation outside the package grammar.
        for name in ("a.b-c", "a.b+c", "a/b", "a\\b", "a:b", "a.\"b", "a.b'", "a.b$", "a/b.c"):
            with self.subTest(punctuation=name):
                assert_rejection_raw(raw_for(json.dumps(name).encode()))

        # --- Preaccept rejection: whitespace, controls and DEL, including a
        # 3-byte valid name plus a trailing LF (no trimming).
        for name in ("a.b ", " a.b", "a .b", "a. b", "a\tb", "a\rb", "a\nb",
                     "a.b\n", "a.b\r\n", "a\x00b", "a\x1fb", "a\x7fb", "a.b\x7f"):
            with self.subTest(control=name):
                assert_rejection_raw(raw_for(json.dumps(name).encode()))

        # --- Preaccept rejection: escapes decoding to controls/slash/backslash
        # cannot bypass the same grammar.
        for literal in (b'"a\\u0000b"', b'"a\\u002eb\\u0020"', b'"a.b\\u000a"',
                        b'"a.b\\u000d"', b'"a\\tb"', b'"a\\u002fb"', b'"a\\\\b"',
                        b'"\\u002ea.b"', b'"a.b\\u007f"'):
            with self.subTest(escape=literal):
                assert_rejection_raw(raw_for(literal))

        # --- Preaccept rejection: non-ASCII regardless of UTF-8 length.
        for name in ("é.b", "a.中", "ａ.b", "a．b", "a.b\u2028", "a.b\u2029", "a.\U0001f600b"):
            with self.subTest(non_ascii=name):
                assert_rejection_raw(raw_for(json.dumps(name).encode()))
                assert_rejection_raw(raw_for(json.dumps(name, ensure_ascii=False).encode()))
        assert_rejection_raw(raw_for(b'"\\u00e9.b"'))

        # --- Preaccept rejection: escaping is not a validity bypass for a
        # leading dot, and no percent/URI decoding happens.
        assert_rejection_raw(raw_for(b'"\\u002eab"'))
        assert_rejection_raw(raw_for(b'"a%2eb"'))

        # --- Preaccept rejection: wrong JSON types and missing key.
        for literal in (b"null", b"1", b"true", b"false", b"[]", b'["a.b"]', b"{}", b'{"a":1}'):
            with self.subTest(wrong_type=literal):
                assert_rejection_raw(raw_for(literal))
        assert_rejection_raw(base.replace(marker + b",", b"", 1))

        # --- Preaccept rejection: duplicate lease packageName keys, literal and
        # escape-equivalent spelling, both directions.
        for duplicate in (b'"packageName":"a.b",',
                          b'"\\u0070ackageName":"a.b",',
                          b'"packageNam\\u0065":"a.b",'):
            with self.subTest(duplicate=duplicate):
                assert_rejection_raw(base.replace(
                    marker + b",", marker + b"," + duplicate, 1))
                assert_rejection_raw(base.replace(
                    marker + b",", duplicate + marker + b",", 1))
        self.assert_rejection(self.invoke(raw=base.replace(
            b'"packageName":"com.azurekiln.qfli.script.toolchain"',
            b'"packageName":"a.b","packageName":"a.b"', 1)))

        # --- Correlation: a lexically valid different package is echoed exactly.
        # The driver has no catalog, host-app or installed-identity knowledge.
        self.entry.write_text("io.write('ran')", encoding="utf-8")
        for name in ("com.example.other", "a.B", "android" + ".x"):
            with self.subTest(correlatable=name):
                expected = lease_for(name)
                assert_manifest_invalid_raw(raw_for(json.dumps(name).encode()), expected)
        self.assertEqual(lease_for("a.B")["packageName"], "a.B")
        self.assertNotEqual(lease_for("a.B")["packageName"], "a.b")
        self.assertNotEqual(lease_for("a.b")["packageName"], "a.B")

        # --- Later semantic invalidity stays correlated after accepted, with the
        # accepted lease already carrying the exactly echoed package name.
        name = self.request["lease"]["packageName"]
        expected = lease_for(name)
        assert_semantic_after_accept(
            raw_for(json.dumps(name).encode()).replace(b'"entry":"main.lua"', b'"entry":"\\u0000"', 1),
            expected, "bad_request")
        assert_semantic_after_accept(
            raw_for(json.dumps(name).encode()).replace(b'"action":"run"', b'"action":"cthulhu"', 1),
            expected, "unsupported_action")
        assert_semantic_after_accept(
            raw_for(json.dumps(name).encode()).replace(b'"language":"lua"', b'"language":"cobol"', 1),
            expected, "unsupported_language")

    def test_entry_utf8_bytes_components_and_absolute_ancestors(self) -> None:
        # Absolute traversal includes unrelated ancestors and has no 64-component
        # project-relative ceiling, even for the request file itself.
        request_parent = self.session.joinpath(*(["r"] * 64))
        request_parent.mkdir(mode=0o700, parents=True)
        self.request_path = request_parent / "request.json"
        self.assertGreater(len(self.request_path.parts), 64)
        self.entry.unlink()
        directory = self.project.joinpath(*(["d"] * 63))
        directory.mkdir(parents=True)
        self.entry = directory / "e.lua"
        self.entry.write_text("io.write('deep')", encoding="utf-8")
        self.request["entry"] = self.entry.relative_to(self.project).as_posix()
        self.assertEqual(len(Path(self.request["entry"]).parts), 64)
        self.assertGreater(len(self.entry.parts), 64)
        self.assertEqual(self.text(self.events(self.invoke())), "deep")
        self.request["entry"] = "/".join(["d"] * 64 + ["e.lua"])
        self.assertEqual(self.events(self.invoke())[-1]["code"], "bad_request")
        self.request["entry"] = self.entry.relative_to(self.project).as_posix()
        # 76 two-byte scalars + 84 ASCII bytes + suffix = 240 UTF-8 bytes.
        name = "é" * 76 + "a" * 84 + ".lua"
        self.assertEqual(len(name.encode()), 240)
        moved = self.project / name
        self.entry.rename(moved)
        # Remove only hosted fixture directories now empty after the move.
        while directory != self.project:
            directory.rmdir()
            directory = directory.parent
        self.entry = moved
        self.request["entry"] = name
        self.assertEqual(self.events(self.invoke())[-1]["exitCode"], 0)
        self.request["entry"] = "a" + name
        self.assertEqual(self.events(self.invoke())[-1]["code"], "bad_request")
        for invalid in ("/main.lua", "C:main.lua", "a\\\\main.lua", "a//main.lua", "./main.lua", "a/../main.lua", "a/./main.lua", "a/", "a\x1f.lua", "a\x7f.lua"):
            self.request["entry"] = invalid
            self.assertEqual(self.events(self.invoke())[-1]["code"], "bad_request")

    def test_nonroot_search_only_ancestors_and_final_checks(self) -> None:
        self.assertNotEqual(os.geteuid(), 0, "A41 must run as the hosted non-root runner user")
        self.addCleanup(self.root.chmod, 0o700)
        self.root.chmod(0o111)
        self.assertEqual(self.events(self.invoke())[-1]["exitCode"], 0)
        self.request_path.chmod(0o644)
        # start() restores request mode, so request unsafe mode explicitly.
        self.assert_rejection(self.invoke(mode=0o644))
        self.root.chmod(0o700)

    def test_snapshot_complete_inventory_bytes_sdk_and_integrity(self) -> None:
        self.request["timeoutMs"] = 120000
        (self.project / "module.lua").write_text("return 'staged'", encoding="utf-8")
        self.entry.write_text(
            "local module=require('module'); assert(module=='staged'); io.write(module)",
            encoding="utf-8",
        )
        # SDK inventory is a separate leased resource, not project-budget input.
        with (self.assets / "sdk.data").open("wb") as stream:
            stream.truncate(33554433)
        self.assertEqual(self.text(self.events(self.invoke())), "staged")
        with (self.project / "data").open("wb") as stream:
            stream.truncate(33554432 - self.entry.stat().st_size - (self.project / "module.lua").stat().st_size)
        self.assertEqual(self.events(self.invoke())[-1]["exitCode"], 0)
        with (self.project / "data").open("ab") as stream:
            stream.write(b"x")
        self.assertEqual(self.events(self.invoke())[-1]["code"], "payload_too_large")
        (self.project / "data").unlink()
        self.entry.write_text("assert(io.open('module.lua','w')):write('return 2')", encoding="utf-8")
        self.assertEqual(self.events(self.invoke())[-1]["code"], "payload_integrity")

    def test_snapshot_file_count_and_empty_directory_rule(self) -> None:
        self.request["timeoutMs"] = 120000
        for i in range(4095):
            (self.project / f"file-{i:04}").write_bytes(b"")
        self.assertEqual(self.events(self.invoke())[-1]["exitCode"], 0)
        extra = self.project / "one-too-many"
        extra.write_bytes(b"")
        self.assertEqual(self.events(self.invoke())[-1]["code"], "payload_too_large")
        extra.unlink()
        (self.project / "empty").mkdir()
        self.assertEqual(self.events(self.invoke())[-1]["code"], "bad_request")

    def test_semantic_errors_are_correlated_before_any_action_effect(self) -> None:
        self.entry.write_text("io.open('side-effect','w'):write('bad')", encoding="utf-8")
        base = self.request_bytes()
        vectors = [
            (base.replace(b'"action":"run",', b""), "bad_request"),
            (base.replace(b'"action":"run"', b'"action":"analyze"'), "unsupported_action"),
            (base.replace(b'"language":"lua"', b'"language":"js"'), "unsupported_language"),
            (base.replace(b'"language":"lua"', b'"language":"lu\\u0000a"'), "bad_request"),
            (base.replace(b'"stdinPresent":false,', b""), "bad_request"),
            (base.replace(b'"stdinPresent":false', b'"stdinPresent":"false"'), "bad_request"),
            (base.replace(b'"stdinPresent":false', b'"stdinPresent":0'), "bad_request"),
            (base.replace(b'"timeoutMs":3000', b'"timeoutMs":3000.0'), "bad_request"),
            (base.replace(b'"timeoutMs":3000', b'"timeoutMs":true'), "bad_request"),
            (base.replace(b'"entry":"main.lua"', b'"entry":"../main.lua"'), "bad_request"),
            (base.replace(b'"argv":[]', b'"argv":["\\u0000"]'), "bad_request"),
            (base.replace(b'"argv":[]', b'"options":{"strip":true},"argv":[]'), "bad_request"),
        ]
        for raw, error in vectors:
            with self.subTest(error=error, raw=raw[:120]):
                frames = self.events(self.invoke(raw=raw))
                self.assertEqual([f["event"] for f in frames], ["accepted", "error"])
                self.assertEqual(frames[-1]["code"], error)
                self.assertFalse((self.project / "side-effect").exists())
                self.assertEqual(list(self.output.iterdir()), [])

    def test_source_argv_varargs_and_raw_stream_preservation(self) -> None:
        self.entry.write_text(
            "assert(arg[0]=='main.lua'); assert(arg[1]=='空 格'); "
            "assert(arg[2]==''); local a,b=...; assert(a==arg[1] and b==''); "
            "io.write('第一\\r\\n第二\\n\\0end\\n'); io.stderr:write('err\\r\\n')",
            encoding="utf-8",
        )
        self.request["argv"] = ["空 格", ""]
        frames = self.events(self.invoke())
        self.assertEqual(self.text(frames), "第一\r\n第二\n\0end\n")
        self.assertEqual(self.text(frames, "stderr"), "err\r\n")
        self.assertEqual(frames[-1]["exitCode"], 0)

    def test_absent_explicit_empty_and_nonempty_finite_stdin(self) -> None:
        self.entry.write_text("io.write(io.read('*a')); assert(io.read(1)==nil)", encoding="utf-8")
        (self.project / "input.txt").write_bytes("项目\r\n".encode())
        self.assertEqual(self.text(self.events(self.invoke())), "项目\r\n")
        self.request["stdinPresent"] = True
        self.assertEqual(self.text(self.events(self.invoke())), "")
        self.assertEqual(self.text(self.events(self.invoke(b"raw\x00\r\n"))), "raw\0\r\n")
        self.request["stdinPresent"] = False
        frames = self.events(self.invoke(b"not absent"))
        self.assertEqual(frames[-1]["code"], "bad_request")

    def test_oversize_finite_stdin_never_executes(self) -> None:
        self.entry.write_text("io.open('side-effect','w'):close()", encoding="utf-8")
        self.request["stdinPresent"] = True
        frames = self.events(self.invoke(b"x" * 1048577))
        self.assertEqual(frames[-1]["code"], "payload_too_large")
        self.assertFalse((self.project / "side-effect").exists())

    def test_bom_shebang_and_project_module_paths(self) -> None:
        source = self.project / "src"
        source.mkdir()
        (source / "module.lua").write_text("return 'module'", encoding="utf-8")
        self.entry.write_bytes(b"\xef\xbb\xbf#!/usr/bin/env lua\nassert(require('module')=='module'); io.write('loaded')")
        frames = self.events(self.invoke())
        self.assertEqual(frames[-1]["exitCode"], 0)
        self.assertEqual(self.text(frames), "loaded")

    def test_missing_input_eof_and_nonregular_fallback_rejection(self) -> None:
        self.entry.write_text("assert(io.read(1)==nil)", encoding="utf-8")
        self.assertEqual(self.events(self.invoke())[-1]["exitCode"], 0)
        (self.project / "input.txt").mkdir()
        self.assertEqual(self.events(self.invoke())[-1]["code"], "bad_request")

    def test_symlink_entry_and_fallback_reject(self) -> None:
        other = self.root / "outside.lua"
        other.write_text("error('must not run')", encoding="utf-8")
        (self.project / "link.lua").symlink_to(other)
        self.request["entry"] = "link.lua"
        self.assertEqual(self.events(self.invoke())[-1]["code"], "bad_request")
        self.request["entry"] = "main.lua"
        # Every snapshot member is checked before fallback selection.
        (self.project / "link.lua").unlink()
        (self.project / "input.txt").symlink_to(other)
        self.assertEqual(self.events(self.invoke())[-1]["code"], "payload_integrity")

    def test_no_execution_compile_and_source_free_bytecode_rerun(self) -> None:
        side_effect = self.output / "side-effect"
        self.entry.write_text(
            "assert(io.open(" + json.dumps(str(side_effect)) + ",'w')):write('yes'); io.write('bytecode\\n')",
            encoding="utf-8",
        )
        self.request["action"] = "compile"
        frames = self.events(self.invoke())
        self.assertEqual(frames[-1]["exitCode"], 0)
        self.assertFalse(side_effect.exists())
        self.assertEqual(self.text(frames), "")
        artifacts = [f["artifact"] for f in frames if f["event"] == "artifact"]
        self.assertEqual(len(artifacts), 1)
        descriptor = artifacts[0]
        self.assertEqual(set(descriptor), {"id", "path", "type", "size", "sha256", "abi", "runMode"})
        self.assertEqual(descriptor["type"], "lua-bytecode")
        self.assertEqual(descriptor["runMode"], "vm")
        self.assertEqual(descriptor["abi"], self.request["lease"]["abi"])
        data = (self.output / descriptor["path"]).read_bytes()
        self.assertTrue(data.startswith(b"\x1bLua\x54\0"))
        self.assertEqual(descriptor["size"], len(data))
        self.assertEqual(descriptor["sha256"], hashlib.sha256(data).hexdigest())
        # Move the source outside the project without deleting the hosted fixture.
        self.entry.rename(self.root / "source.saved")
        (self.project / "main.luac").write_bytes(data)
        self.request.update(action="run", entry="main.luac")
        frames = self.events(self.invoke())
        self.assertEqual(frames[-1]["exitCode"], 0)
        self.assertEqual(self.text(frames), "bytecode\n")
        self.assertTrue(side_effect.exists())
        invalid = bytearray(data)
        invalid[4] ^= 1
        (self.project / "main.luac").write_bytes(invalid)
        frames = self.events(self.invoke())
        self.assertEqual(frames[-1]["code"], "run_failed")
        self.assertIn("version mismatch", self.text(frames, "stderr"))

    def test_compile_error_never_delivers_stale_artifact(self) -> None:
        self.request["action"] = "compile"
        self.entry.write_text("not valid Lua!!!", encoding="utf-8")
        frames = self.events(self.invoke())
        self.assertEqual(frames[-1]["code"], "compile_failed")
        self.assertFalse(any(f["event"] == "artifact" for f in frames))
        self.entry.write_text("io.write('no execution')", encoding="utf-8")
        frames = self.events(self.invoke())  # O_EXCL prevents reuse after the failed compile.
        self.assertEqual(frames[-1]["code"], "compile_failed")
        self.assertFalse(any(f["event"] == "artifact" for f in frames))

    def test_incremental_utf8_replacement_and_output_retention(self) -> None:
        self.entry.write_text(
            "io.write(string.char(0xe4)); io.write(string.char(0xb8)); "
            "io.write(string.char(0xad)); io.write(string.char(0xe2,0x82)); "
            "io.write('X'); io.write(string.char(0xff)); io.write(string.rep('中',70000))",
            encoding="utf-8",
        )
        frames = self.events(self.invoke())
        text = self.text(frames)
        self.assertTrue(text.startswith("中\ufffdX\ufffd"))
        self.assertNotIn("\ufffd", text[4:])
        self.assertTrue(frames[-1]["outputTruncated"])
        self.assertEqual(frames[-1]["exitCode"], 0)

    def test_output_owned_temporary_files(self) -> None:
        temporary_root = str(self.output / ".qfli-tmp") + "/"
        self.entry.write_text(
            "local p=os.tmpname(); assert(p:find(" + json.dumps(temporary_root) + ",1,true)==1); "
            "assert(io.open(p,'rb')):close(); os.remove(p); "
            "local f=assert(io.tmpfile()); f:write('yes'); f:seek('set'); "
            "assert(f:read('*a')=='yes'); assert(f:close())",
            encoding="utf-8",
        )
        frames = self.events(self.invoke())
        self.assertEqual(frames[-1]["exitCode"], 0)
        self.assertEqual(list(self.project.iterdir()), [self.entry])
        self.assertEqual(list((self.output / ".qfli-tmp").iterdir()), [])
        self.assertEqual((self.output / ".qfli-tmp").stat().st_mode & 0o7777, 0o700)

    def test_ordinary_exit_codes_are_not_reclassified(self) -> None:
        for code in (1, 124, 130):
            with self.subTest(code=code):
                self.entry.write_text(f"os.exit({code})", encoding="utf-8")
                frames = self.events(self.invoke())
                self.assertEqual(frames[-1]["event"], "done")
                self.assertEqual(frames[-1]["exitCode"], code)
        self.entry.write_text("error('ordinary failure')", encoding="utf-8")
        frames = self.events(self.invoke())
        self.assertEqual(frames[-1]["code"], "run_failed")
        self.assertEqual(frames[-1]["exitCode"], 1)

    def wait_marker(self, path: Path) -> None:
        until = time.monotonic() + 5
        while not path.exists() and time.monotonic() < until:
            time.sleep(0.01)
        self.assertTrue(path.exists(), f"Hosted fixture did not rendezvous: {path.name}")

    def test_standard_stream_close_refusals_do_not_end_live_worker(self) -> None:
        # Lua's standard streams use io_noclose. Verify those refusals instead
        # of asserting that close succeeded before the timeout loop starts.
        # Actual worker-pipe EOF coverage lives in the hosted C syscall fixture.
        self.entry.write_text(
            "local closed,message=io.stdout:close(); "
            "assert(not closed and message=='cannot close standard file'); "
            "closed,message=io.stderr:close(); "
            "assert(not closed and message=='cannot close standard file'); "
            "io.stdout:write('stdout-open'); io.stderr:write('stderr-open'); while true do end",
            encoding="utf-8",
        )
        self.request["timeoutMs"] = 1000
        started = time.monotonic()
        frames = self.events(self.invoke())
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(self.text(frames), "stdout-open")
        self.assertEqual(self.text(frames, "stderr"), "stderr-open")
        self.assertEqual(frames[-1]["code"], "timeout")
        self.assertEqual(frames[-1]["exitCode"], 124)

    def test_descendant_held_streams_finalize_utf8_before_terminal(self) -> None:
        # Each invocation owns its process group. Descendants are deliberately
        # left to the fixture's group cleanup, not represented as confirmedStop.
        for quota in (False, True):
            with self.subTest(quota=quota):
                marker = self.output / ("held-quota" if quota else "held")
                command = "sleep 30 & printf ready > " + str(marker)
                self.entry.write_text(
                    ("io.write(string.rep('x',131070)); " if quota else "")
                    + "io.write(string.char(0xe2,0x82)); io.stderr:write(string.char(0xf0,0x9f)); "
                    + "assert(os.execute(" + json.dumps(command) + ")); os.exit(0)", encoding="utf-8",
                )
                self.request["timeoutMs"] = 1000
                started = time.monotonic()
                process = self.start()
                try:
                    stdout, stderr = process.communicate(b"", timeout=6)
                    self.assertLess(time.monotonic() - started, 5)
                    frames = self.events((process.returncode, stdout, stderr))
                    self.assertTrue(marker.exists())
                    self.assertEqual(frames[-1]["code"], "timeout")
                    self.assertEqual(frames[-1]["exitCode"], 124)
                    self.assertTrue(frames[-1]["outputTruncated"])
                    if quota:
                        self.assertEqual(self.text(frames), "x" * 131070)
                        self.assertEqual(self.text(frames, "stderr"), "")
                    else:
                        self.assertEqual(self.text(frames), "\ufffd")
                        self.assertEqual(self.text(frames, "stderr"), "\ufffd")
                finally:
                    self.cleanup_process(process)

    def test_exited_leader_surviving_descendant_owned_group_cleanup(self) -> None:
        marker = self.output / "descendant.pid"
        # Redirect the descendant's inherited pipes so communicate() completes
        # while its dedicated owned group is demonstrably still alive.
        command = "sleep 30 </dev/null >/dev/null 2>&1 & echo $! > " + str(marker)
        self.entry.write_text("assert(os.execute(" + json.dumps(command) + "))", encoding="utf-8")
        process = self.start()
        stdout, stderr = process.communicate(b"", timeout=5)
        self.assertEqual(self.events((process.returncode, stdout, stderr))[-1]["exitCode"], 0)
        self.assertIsNotNone(process.poll())
        descendant = int(marker.read_text(encoding="ascii").strip())
        self.assertEqual(os.getpgid(descendant), process.pid)
        os.kill(descendant, 0)
        self.cleanup_process(process)
        until = time.monotonic() + 3
        while time.monotonic() < until:
            try:
                stat = Path(f"/proc/{descendant}/stat").read_text(encoding="ascii")
            except FileNotFoundError:
                break
            # A dead orphan may briefly await the runner init's reap.
            if stat.rsplit(") ", 1)[1].split()[0] == "Z":
                break
            time.sleep(0.01)
        else:
            self.fail("Owned descendant survived test-group cleanup after leader exit")

    def test_deadline_is_typed_124(self) -> None:
        self.entry.write_text("while true do end", encoding="utf-8")
        self.request["timeoutMs"] = 1000
        frames = self.events(self.invoke())
        self.assertEqual(frames[-1]["code"], "timeout")
        self.assertEqual(frames[-1]["exitCode"], 124)

    def test_cancel_is_typed_130_after_worker_exit(self) -> None:
        marker = self.output / "ready"
        self.entry.write_text("io.open(" + json.dumps(str(marker)) + ",'w'):close(); while true do end", encoding="utf-8")
        process = self.start()
        assert process.stdin is not None
        process.stdin.close()
        process.stdin = None
        # The file is a fixture rendezvous, never a driver PID/control file.
        until = time.monotonic() + 5
        while not marker.exists() and time.monotonic() < until:
            time.sleep(0.01)
        self.assertTrue(marker.exists())
        process.send_signal(signal.SIGTERM)
        stdout, stderr = process.communicate(timeout=5)
        frames = self.events((process.returncode, stdout, stderr))
        self.assertEqual(frames[-1]["code"], "cancelled")
        self.assertEqual(frames[-1]["exitCode"], 130)


def main() -> None:
    if os.environ.get("GITHUB_ACTIONS") != "true" or sys.platform != "linux":
        raise SystemExit("Run these executable regressions only on a GitHub-hosted Linux runner")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, required=True)
    args, remaining = parser.parse_known_args()
    global DRIVER
    DRIVER = args.driver.resolve(strict=True)
    unittest.main(argv=[sys.argv[0], *remaining])


if __name__ == "__main__":
    main()

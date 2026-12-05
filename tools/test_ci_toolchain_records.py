"""SYNTHETIC record/member tests, discovered by test_ci_*.py on hosted CI only.

Run through the existing ordinary and -S helper gates. All identities, pins,
source descriptors, signing fingerprints and APK payloads here are invented.
These tests establish no API/OIDC/uploader authenticity, inspected APK/runtime,
real job/attempt truth, integration success or release eligibility. No fixtures
read private inputs, use the network, write files or execute a candidate.
"""

import copy
import hashlib
import io
import json
import unittest
from unittest.mock import patch
import zipfile

import ci_toolchain_records as ci


_DEFAULT = object()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def descriptor(path, data):
    return {"path": path, "size": len(data), "sha256": digest(data)}


def producer():
    return {"repository": "azurekiln2333/qflistudio-lua", "repositoryId": 1,
            "repositoryOwnerId": 1, "workflowPath": ".github/workflows/apps.yml",
            "workflowId": 1, "sourceSha": "1" * 40, "branch": "main", "event": "push",
            "runId": 1, "runAttempt": 1}


def pins():
    # The frozen contract is real; both implementation pins are SYNTHETIC ONLY.
    return {"contractSha": "67b384e0be946af43796852ceb920f15ee0b5c42",
            "coreSha": "2" * 40, "nextSha": "3" * 40}


def runtime(name="lua"):
    return {"id": name,
            "source": {"kind": "archive", "uri": "https://example.invalid/lua-5.4.8.tar.gz",
                       "revision": "5.4.8", "sha256": "a" * 64},
            "buildInputs": {"repository": producer()["repository"], "sourceSha": "1" * 40,
                            "path": "toolchain/synthetic-build-inputs.json", "size": 1,
                            "sha256": "b" * 64},
            "producer": None,
            "outputs": [{"abi": abi, "path": f"lib/{abi}/libqfli_{name}.so",
                         "size": 1, "sha256": "c" * 64} for abi in ci.ABIS]}


def record(apk=b"SYNTHETIC APK A"):
    value = {**producer(), "schema": 1, "recordType": "qfli-toolchain-provenance",
             "toolchainId": "lua", "version": "1.2.3", "applicationId": ci.APPLICATION_ID,
             "longVersionCode": "10203", "abis": ["arm64-v8a", "x86_64"],
             "apk": descriptor("packages/qfli-toolchain-script-1.2.3-android-arm64-x64.apk", apk),
             "manifestSha256": "d" * 64, "capabilitiesSha256": "e" * 64,
             "payloadSha256": "f" * 64, "runtimeInputs": [runtime()],
             "signing": {"state": "unsigned", "currentSignerSha256": []}, "pins": pins()}
    return value


def sums_for(value, wire):
    rows = [(value["apk"]["path"], value["apk"]["sha256"]),
            ("toolchain-provenance.json", digest(wire))]
    return "".join(f"{sha}  {path}\n" for path, sha in sorted(rows)).encode("utf-8")


def members_for(value=None, *, apk=b"SYNTHETIC APK A", wire=None, sums=None):
    value = record(apk) if value is None else value
    wire = ci.canonical_json(value) if wire is None else wire
    sums = sums_for(value, wire) if sums is None else sums
    return [(value["apk"]["path"], apk), ("toolchain-provenance.json", wire), ("SHA256SUMS", sums)]


def candidate_for(value=None, *, wire=None, sums=None):
    value = record() if value is None else value
    wire = ci.canonical_json(value) if wire is None else wire
    sums = sums_for(value, wire) if sums is None else sums
    return {"artifact": {"id": 1,
                         "name": f"qfli-toolchain-script-android-candidate-{value['runId']}-{value['runAttempt']}",
                         "size": 1, "sha256": "9" * 64},
            "provenance": descriptor("toolchain-provenance.json", wire),
            "checksums": descriptor("SHA256SUMS", sums),
            "buildJob": {"jobKey": "toolchain_candidate", "jobId": 1,
                         "jobName": "Synthetic candidate", "conclusion": "success"},
            "uploadStepId": "upload_candidate"}


def at(value, path):
    for part in path:
        value = value[part]
    return value


def changed(value, path, replacement):
    result = copy.deepcopy(value)
    at(result, path[:-1])[path[-1]] = replacement
    return result


def objects(value, path=()):
    """Every synthetic dict depth, without importing a schema/dependency."""
    if type(value) is dict:
        yield path, value
        for key, item in value.items():
            yield from objects(item, path + (key,))
    elif type(value) is list:
        for index, item in enumerate(value):
            yield from objects(item, path + (index,))


class SyntheticRecordTests(unittest.TestCase):
    def validate(self, value=_DEFAULT, *, expected_producer=_DEFAULT, expected_pins=_DEFAULT):
        value = record() if value is _DEFAULT else value
        wire = value if type(value) is bytes else ci.canonical_json(value)
        return ci.validate_provenance(
            wire,
            expected_producer=producer() if expected_producer is _DEFAULT else expected_producer,
            expected_pins=pins() if expected_pins is _DEFAULT else expected_pins)

    def reference(self, value=_DEFAULT, *, provenance=_DEFAULT, expected_job_id=1, output_run_attempt=1):
        value = candidate_for() if value is _DEFAULT else value
        wire = value if type(value) is bytes else ci.canonical_json(value)
        return ci.validate_candidate_reference(
            wire, provenance=self.validate() if provenance is _DEFAULT else provenance,
            expected_job_id=expected_job_id, output_run_attempt=output_run_attempt)

    def rejects(self, value, message=None, **kwargs):
        if message is None:
            with self.assertRaises(ci.RecordError):
                self.validate(value, **kwargs)
        else:
            with self.assertRaisesRegex(ci.RecordError, message):
                self.validate(value, **kwargs)

    def test_valid_synthetic_unsigned_debug_and_dispatch(self):
        unsigned = self.validate()
        self.assertIs(type(unsigned), ci.ValidatedProvenance)
        self.assertEqual(unsigned.wire, ci.canonical_json(record()))
        value = record()
        value["event"] = "workflow_dispatch"
        value["signing"] = {"state": "debug", "currentSignerSha256": ["0" * 64, "f" * 64]}
        expected = producer()
        expected["event"] = "workflow_dispatch"
        self.validate(value, expected_producer=expected)
        value["runtimeInputs"][0]["source"]["kind"] = "git"
        value["runtimeInputs"][0]["source"]["revision"] = "7" * 40
        self.validate(value, expected_producer=expected)

    def test_required_trusted_expectations_have_no_pin_or_job_defaults(self):
        wire = ci.canonical_json(record())
        with self.assertRaises(TypeError):
            ci.validate_provenance(wire)
        with self.assertRaises(TypeError):
            ci.validate_provenance(wire, expected_producer=producer())
        with self.assertRaises(TypeError):
            ci.validate_provenance(wire, expected_pins=pins())
        with self.assertRaises(TypeError):
            ci.validate_candidate_reference(candidate_for(), provenance=self.validate())
        with self.assertRaises(TypeError):
            ci.validate_candidate_reference(candidate_for(), provenance=self.validate(), expected_job_id=1)

    def test_every_provenance_object_rejects_each_missing_and_unknown_key(self):
        original = record()
        for path, obj in objects(original):
            for key in obj:
                with self.subTest(path=path, missing=key):
                    value = copy.deepcopy(original)
                    del at(value, path)[key]
                    self.rejects(value, "missing or unknown fields")
            with self.subTest(path=path, extra=True):
                value = copy.deepcopy(original)
                at(value, path)["unexpected"] = 1
                self.rejects(value, "missing or unknown fields")

    def test_every_nested_object_rejects_literal_and_decoded_duplicate_keys(self):
        contexts = (
            ("provenance", record(), lambda wire: ci.validate_provenance(
                wire, expected_producer=producer(), expected_pins=pins())),
            ("candidate", candidate_for(), self.reference),
            ("expected producer", producer(), lambda wire: self.validate(expected_producer=wire)),
            ("expected pins", pins(), lambda wire: self.validate(expected_pins=wire)),
        )
        for label, value, check in contexts:
            wire = ci.canonical_json(value)
            for path, obj in objects(value):
                fragment = ci.canonical_json(obj)
                self.assertEqual(wire.count(fragment), 1, "Duplicate fixture target must be unambiguous")
                key = sorted(obj)[0]
                escaped = f'"\\u{ord(key[0]):04x}{key[1:]}"'.encode("ascii")
                for spelling in (ci.canonical_json(key), escaped):
                    pair = spelling + b":" + ci.canonical_json(obj[key])
                    bad = wire.replace(fragment, b"{" + pair + b"," + fragment[1:], 1)
                    with self.subTest(context=label, path=path, spelling=spelling), \
                            self.assertRaisesRegex(ci.RecordError, "Duplicate JSON key"):
                        check(bad)

    def test_amendment5_pin_keeps_release_named_ids_and_tokens_unchanged(self):
        """A45 opaque IDs are not runtimeInput IDs or numeric Actions artifact IDs."""
        self.assertEqual(ci.CONTRACT_SHA, "67b384e0be946af43796852ceb920f15ee0b5c42")
        for old in ("bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd",
                    "2ceb001003b4185b01544242116bb7fb0d07e1e4"):
            self.rejects(changed(record(), ("pins", "contractSha"), old), "contractSha")
            self.rejects(record(), "contractSha", expected_pins={**pins(), "contractSha": old})
        for opaque in ("!", "/", "\\", ":", '"', "Lua", "lua/id", "lua:id"):
            with self.subTest(runtime_id=opaque):
                self.rejects(changed(record(), ("runtimeInputs", 0, "id"), opaque), "runtimeInput id")
            with self.subTest(artifact_id=opaque), self.assertRaisesRegex(ci.RecordError, "artifact ID"):
                self.reference(changed(candidate_for(), ("artifact", "id"), opaque))

    def test_closed_expected_producer_and_pins(self):
        for label, expected in (("producer", producer()), ("pins", pins())):
            keyword = "expected_" + label
            for key in expected:
                value = dict(expected)
                del value[key]
                with self.subTest(label=label, missing=key):
                    self.rejects(record(), "missing or unknown fields", **{keyword: value})
            value = {**expected, "unexpected": 1}
            self.rejects(record(), "missing or unknown fields", **{keyword: value})
            for value in ([], None, True, 1, "object"):
                with self.subTest(label=label, wrong_type=value), self.assertRaises(ci.RecordError):
                    kwargs = {"expected_producer": producer(), "expected_pins": pins(), keyword: value}
                    ci.validate_provenance(ci.canonical_json(record()), **kwargs)

    def test_expected_catalog_and_source_are_validated_even_when_both_sides_agree(self):
        for key, bad in (("repository", "azurekiln2333/qflistudio-next"),
                         ("repository", True), ("workflowPath", ".github/workflows/native.yml"),
                         ("workflowPath", None), ("sourceSha", "A" * 40),
                         ("sourceSha", "main")):
            expected = {**producer(), key: bad}
            with self.subTest(key=key, value=bad):
                self.rejects(changed(record(), (key,), bad), expected_producer=expected)
        with self.assertRaisesRegex(ci.RecordError, "Lua catalog"):
            ci.validate_provenance(b"not JSON", expected_producer={**producer(), "repository": "bad/repo"},
                                   expected_pins=pins())
        with self.assertRaisesRegex(ci.RecordError, "coreSha"):
            ci.validate_provenance(b"not JSON", expected_producer=producer(),
                                   expected_pins={**pins(), "coreSha": True})

    def test_expected_wire_requires_canonical_bytes_before_context_comparison(self):
        wire = ci.canonical_json(record())
        checked = ci.validate_provenance(wire, expected_producer=ci.canonical_json(producer()),
                                         expected_pins=ci.canonical_json(pins()))
        self.assertEqual(checked.wire, wire)
        for keyword, value in (("expected_producer", producer()), ("expected_pins", pins())):
            good = ci.canonical_json(value)
            reordered = dict(reversed(sorted(value.items())))
            invalid = [good + b"\n", good + b" ", b" " + good, b"\xef\xbb\xbf" + good,
                       json.dumps(value).encode("utf-8"),
                       json.dumps(reordered, separators=(",", ":")).encode("utf-8"),
                       good.replace(b':"', b':"\\ud800', 1),
                       good.replace(b':"', b':"\\u0000', 1),
                       good.replace(b':"', b':"\xff', 1), b"[]", b"null", b"true", b"1"]
            for bad in invalid:
                with self.subTest(keyword=keyword, wire=bad[:80]), self.assertRaises(ci.RecordError):
                    ci.validate_provenance(wire, **{"expected_producer": producer(),
                                                   "expected_pins": pins(), keyword: bad})
        for key in pins():
            for bad in (True, False, 1, "A" * 40, "1" * 39, "1" * 41, None, [], {}):
                with self.subTest(pin=key, value=bad):
                    self.rejects(record(), expected_pins={**pins(), key: bad})

    def test_closed_objects_reject_wrong_container_types_at_every_depth(self):
        original = record()
        for path, unused in objects(original):
            if not path:
                continue
            for replacement in (None, True, 1, "object", []):
                with self.subTest(path=path, replacement=replacement):
                    self.rejects(changed(original, path, replacement))
        for value in (b"[]", b"null", b"true", b"1", b'"object"'):
            with self.subTest(root=value), self.assertRaises(ci.RecordError):
                ci.validate_provenance(value, expected_producer=producer(), expected_pins=pins())

    def test_numeric_wire_slots_reject_boolean_and_bounds(self):
        paths = [("schema",)] + [(key,) for key in
                 ("repositoryId", "repositoryOwnerId", "workflowId", "runId", "runAttempt")]
        paths += [("apk", "size"), ("runtimeInputs", 0, "buildInputs", "size")]
        paths += [("runtimeInputs", 0, "outputs", index, "size") for index in (0, 1)]
        for path in paths:
            maximum = 1 if path == ("schema",) else (ci.MAX_FILE if path[-1] == "size" else ci.MAX_ID)
            for replacement in (True, False, 0, -1, maximum + 1, "1", None, [], {}):
                with self.subTest(path=path, replacement=replacement):
                    self.rejects(changed(record(), path, replacement))

    def test_expected_numeric_slots_are_strict_even_when_true_equals_one(self):
        for key in ("repositoryId", "repositoryOwnerId", "workflowId", "runId", "runAttempt"):
            for replacement in (True, False, 0, -1, ci.MAX_ID + 1, "1", None):
                expected = {**producer(), key: replacement}
                with self.subTest(key=key, replacement=replacement):
                    self.rejects(record(), expected_producer=expected)
        for replacement in (True, False, 0, -1, ci.MAX_ID + 1, "1", 1.0, None):
            for keyword in ("expected_job_id", "output_run_attempt"):
                with self.subTest(keyword=keyword, replacement=replacement), self.assertRaises(ci.RecordError):
                    self.reference(**{keyword: replacement})

    def test_inclusive_integer_bounds_without_allocating_payloads(self):
        value, expected = record(), producer()
        for key in ("repositoryId", "repositoryOwnerId", "workflowId", "runId", "runAttempt"):
            value[key] = expected[key] = ci.MAX_ID
        value["longVersionCode"] = "9223372036854775807"
        value["apk"]["size"] = ci.MAX_FILE
        value["runtimeInputs"][0]["buildInputs"]["size"] = ci.MAX_FILE
        for output in value["runtimeInputs"][0]["outputs"]:
            output["size"] = ci.MAX_FILE
        validated = self.validate(value, expected_producer=expected)
        candidate = candidate_for(value)
        candidate["artifact"]["id"] = ci.MAX_ID
        candidate["artifact"]["size"] = ci.MAX_ARTIFACT
        candidate["buildJob"]["jobId"] = ci.MAX_ID
        self.reference(candidate, provenance=validated, expected_job_id=ci.MAX_ID,
                       output_run_attempt=ci.MAX_ID)

    def test_canonical_int64_string_version_code(self):
        for replacement in (True, 1, None, "", "0", "01", "+1", "-1", " 1", "1 ",
                            "1.0", "1e1", "١", "9223372036854775808", "1" * 20):
            with self.subTest(replacement=replacement):
                self.rejects(changed(record(), ("longVersionCode",), replacement), "longVersionCode")
        self.validate(changed(record(), ("longVersionCode",), "1"))

    def test_exact_catalog_version_filename_and_abi_array(self):
        mutations = [("recordType", "qfli-runtime-build"), ("recordType", True),
                     ("toolchainId", "script"), ("toolchainId", "cpp"),
                     ("repository", "azurekiln2333/qflistudio-next"),
                     ("workflowPath", ".github/workflows/native.yml"),
                     ("applicationId", "com.azurekiln.qfli.lua.toolchain"),
                     ("applicationId", "com.azurekiln.qfli.script"),
                     ("version", "v1.2.3"), ("version", "1" * 65),
                     ("abis", ["x86_64", "arm64-v8a"]), ("abis", ["arm64-v8a"]),
                     ("abis", ["arm64-v8a", "x86_64", "x86_64"]),
                     ("abis", "arm64-v8a,x86_64"), ("abis", [True, "x86_64"])]
        for key, replacement in mutations:
            with self.subTest(key=key, replacement=replacement):
                self.rejects(changed(record(), (key,), replacement))
        for path in ("packages/qfli-toolchain-lua-1.2.3-android-arm64-x64.apk",
                     "packages/qfli-toolchain-script-1.2.4-android-arm64-x64.apk",
                     "qfli-toolchain-script-1.2.3-android-arm64-x64.apk"):
            self.rejects(changed(record(), ("apk", "path"), path), "filename")

    def test_wrong_source_ids_pins_run_and_attempt_are_not_replayable(self):
        mutations = {"repositoryId": 2, "repositoryOwnerId": 2, "workflowId": 2,
                     "sourceSha": "4" * 40, "runId": 2, "runAttempt": 2}
        for key, replacement in mutations.items():
            with self.subTest(key=key):
                self.rejects(changed(record(), (key,), replacement), "trusted expectations")
                self.rejects(record(), "trusted expectations",
                             expected_producer={**producer(), key: replacement})
        for key in pins():
            with self.subTest(pin=key):
                self.rejects(changed(record(), ("pins", key), "4" * 40))
                self.rejects(record(), expected_pins={**pins(), key: "4" * 40})
        for replacement in ("A" * 40, "1" * 39, "1" * 41, "main", True, None):
            self.rejects(changed(record(), ("sourceSha",), replacement))
            for key in pins():
                self.rejects(changed(record(), ("pins", key), replacement))

    def test_pr_contexts_fail_without_rewrite_even_when_both_sides_agree(self):
        for key, replacement in (("event", "pull_request"), ("event", "pull_request_target"),
                                 ("event", "merge_group"), ("branch", "refs/pull/1/merge"),
                                 ("branch", "refs/heads/main"), ("branch", "feature")):
            value, expected = changed(record(), (key,), replacement), {**producer(), key: replacement}
            before = copy.deepcopy(expected)
            with self.subTest(key=key, replacement=replacement):
                self.rejects(value, "main push/workflow_dispatch", expected_producer=expected)
                self.rejects(record(), "main push/workflow_dispatch", expected_producer=expected)
                self.rejects(value, "main push/workflow_dispatch")
                self.assertEqual(expected, before)

    def test_digest_fields_require_lowercase_exact_hex(self):
        paths = [(key,) for key in ("manifestSha256", "capabilitiesSha256", "payloadSha256")]
        paths += [("apk", "sha256"), ("runtimeInputs", 0, "source", "sha256"),
                  ("runtimeInputs", 0, "buildInputs", "sha256")]
        paths += [("runtimeInputs", 0, "outputs", index, "sha256") for index in (0, 1)]
        for path in paths:
            for replacement in ("A" * 64, "0" * 63, "g" * 64, "sha256:" + "a" * 64, True, 1, None):
                with self.subTest(path=path, replacement=replacement):
                    self.rejects(changed(record(), path, replacement), "sha256|Sha256")

    def test_signing_state_current_set_rules(self):
        values = [
            {"state": "release", "currentSignerSha256": []},
            {"state": True, "currentSignerSha256": []},
            {"state": "unsigned", "currentSignerSha256": ["a" * 64]},
            {"state": "debug", "currentSignerSha256": []},
            {"state": "debug", "currentSignerSha256": ["a" * 64, "a" * 64]},
            {"state": "debug", "currentSignerSha256": ["b" * 64, "a" * 64]},
            {"state": "debug", "currentSignerSha256": [f"{number:064x}" for number in range(17)]},
            {"state": "debug", "currentSignerSha256": [True]},
            {"state": "debug", "currentSignerSha256": "a" * 64},
            {"state": "debug", "currentSignerSha256": ["A" * 64]},
        ]
        for value in values:
            with self.subTest(value=value):
                self.rejects(changed(record(), ("signing",), value))
        self.validate(changed(record(), ("signing",), {
            "state": "debug", "currentSignerSha256": [f"{number:064x}" for number in range(16)]}))

    def test_same_producer_build_inputs_bind_declared_repository_and_source(self):
        for key, replacement in (("repository", "azurekiln2333/qflistudio-next"),
                                 ("sourceSha", "4" * 40)):
            self.rejects(changed(record(), ("runtimeInputs", 0, "buildInputs", key), replacement),
                         "buildInputs repository/sourceSha mismatch")
        for value in ({}, {"identity": producer()}, producer(), True, False, 0, [], "producer"):
            with self.subTest(non_null=value):
                self.rejects(changed(record(), ("runtimeInputs", 0, "producer"), value), "unsupported")

    def test_runtime_source_types_versions_and_credential_free_https(self):
        for key, replacements in {
            "kind": ["tag", True, None],
            "uri": ["http://example.invalid/a", "https://u:p@example.invalid/a",
                    "https://example.invalid/a@b", "https:///a", "https://example.invalid:bad/a",
                    "https://example.invalid:99999/a", "https://example.invalid/has space",
                    "https://example.invalid/\\a", "https://[bad/a", "https://" + "a" * 2048,
                    "https://example.invalid/\n", True],
            "revision": ["", "main/branch", "v" * 129, True],
        }.items():
            for replacement in replacements:
                with self.subTest(key=key, replacement=replacement):
                    self.rejects(changed(record(), ("runtimeInputs", 0, "source", key), replacement))
        value = record()
        value["runtimeInputs"][0]["source"].update(kind="git", revision="v5.4.8")
        self.rejects(value, "git revision")

    def test_named_strings_keep_exact_schema_character_and_token_bounds(self):
        for version in ("0", "01", "1" + "aA9._-" * 10 + "xyz"):
            value = record()
            value["version"] = version
            value["apk"]["path"] = f"packages/qfli-toolchain-script-{version}-android-arm64-x64.apk"
            self.validate(value)
        for bad in ("", "1+2", "1/2", "1:2", "1\\2", "1\n", "１", True, None):
            with self.subTest(version=bad):
                self.rejects(changed(record(), ("version",), bad), "version")
        name = "a" + "0._-" * 15 + "xyz"
        self.assertEqual(len(name), 64)
        self.validate(changed(record(), ("runtimeInputs",), [runtime(name)]))
        for bad in ("0lua", ".lua", "_lua", "-lua", "lua\n", "luá", False, 1, None, [], {}):
            with self.subTest(runtime_id=bad):
                self.rejects(changed(record(), ("runtimeInputs", 0, "id"), bad), "runtimeInput id")
        revision = "0" + "A0._+-" * 21 + "z"
        self.assertEqual(len(revision), 128)
        self.validate(changed(record(), ("runtimeInputs", 0, "source", "revision"), revision))
        for bad in (revision + "z", "_1", "-1", ".1", "1\n", "é"):
            with self.subTest(revision=bad):
                self.rejects(changed(record(), ("runtimeInputs", 0, "source", "revision"), bad),
                             "runtime source revision")
        self.validate(changed(record(), ("runtimeInputs", 0, "source", "uri"), "https://a"))
        prefix = "https://example.invalid/"
        uri = prefix + "界" * (2048 - len(prefix))
        self.assertEqual(len(uri), 2048)
        self.assertGreater(len(uri.encode("utf-8")), 2048)
        self.validate(changed(record(), ("runtimeInputs", 0, "source", "uri"), uri))
        self.rejects(changed(record(), ("runtimeInputs", 0, "source", "uri"), uri + "界"),
                     "runtime source URI")

    def test_runtime_input_counts_ids_and_order(self):
        for replacement in (None, {}, "runtimes", [], [runtime()] * 129):
            self.rejects(changed(record(), ("runtimeInputs",), replacement), "runtimeInputs")
        for name in ("Lua", "", "lua/x", "x" * 65, True):
            self.rejects(changed(record(), ("runtimeInputs", 0, "id"), name), "runtimeInput id")
        value = record()
        duplicate = runtime()
        duplicate["source"]["sha256"] = "8" * 64
        for output in duplicate["outputs"]:
            output["path"] += ".other"
        value["runtimeInputs"].append(duplicate)
        self.rejects(value, "sorted unique by id")
        value["runtimeInputs"] = [runtime("z"), runtime("a")]
        self.rejects(value, "sorted unique by id")
        value["runtimeInputs"] = [runtime(f"r{number:03d}") for number in range(128)]
        for row in value["runtimeInputs"]:
            for output in row["outputs"]:
                output["path"] = output["path"].replace("libqfli_lua", "libqfli_" + row["id"])
        self.validate(value)

    def test_runtime_outputs_counts_keys_order_and_both_abis(self):
        outputs = runtime()["outputs"]
        for replacement in (None, {}, "outputs", [], outputs[:1], outputs * 4097):
            self.rejects(changed(record(), ("runtimeInputs", 0, "outputs"), replacement), "outputs")
        duplicate = copy.deepcopy(outputs[0])
        duplicate["sha256"] = "8" * 64
        for replacement in (list(reversed(outputs)), [outputs[0], duplicate, outputs[1]]):
            self.rejects(changed(record(), ("runtimeInputs", 0, "outputs"), replacement),
                         "sorted unique|Duplicate")
        missing = copy.deepcopy(outputs)
        missing[1].update(abi="arm64-v8a", path="lib/arm64-v8a/other.so")
        missing.sort(key=lambda row: (row["abi"], row["path"]))
        self.rejects(changed(record(), ("runtimeInputs", 0, "outputs"), missing), "both ABIs")
        for abi in ("armeabi-v7a", "common", True, None):
            self.rejects(changed(record(), ("runtimeInputs", 0, "outputs", 0, "abi"), abi), "ABI")
        many = [{"abi": abi, "path": f"lib/{abi}/r{number:04d}.so", "size": 1,
                 "sha256": "c" * 64} for abi in ci.ABIS for number in range(4096)]
        self.validate(changed(record(), ("runtimeInputs", 0, "outputs"), many))

    def test_shared_output_namespace_duplicates_and_prefix_collisions(self):
        value = record()
        other = runtime("z")
        other["outputs"][0] = {**value["runtimeInputs"][0]["outputs"][0], "sha256": "9" * 64}
        value["runtimeInputs"].append(other)
        self.rejects(value, "Duplicate runtime output")
        for reverse in (False, True):
            outputs = [{"abi": ci.ABIS[0], "path": path, "size": 1, "sha256": "a" * 64}
                       for path in (["lib/arm64-v8a", "lib/arm64-v8a/x"] if not reverse
                                    else ["lib/arm64-v8a/x", "lib/arm64-v8a"])]
            outputs.append(runtime()["outputs"][1])
            self.rejects(changed(record(), ("runtimeInputs", 0, "outputs"), outputs), "prefix collision")
        value = record()
        value["runtimeInputs"].append(runtime("z"))
        value["runtimeInputs"][1]["buildInputs"]["path"] += "/child"
        self.rejects(value, "buildInputs file/directory prefix collision")
        value["runtimeInputs"][1]["buildInputs"]["path"] = value["runtimeInputs"][0]["buildInputs"]["path"]
        value["runtimeInputs"][1]["buildInputs"]["sha256"] = "7" * 64
        self.rejects(value, "Conflicting shared buildInputs")

    def test_paths_use_utf8_bytes_and_forbid_noncanonical_components(self):
        paths = [("runtimeInputs", 0, "buildInputs", "path"),
                 ("runtimeInputs", 0, "outputs", 0, "path")]
        bad = ["", "/root", "C:/a", "a\\b", "a//b", "a/./b", "a/../b", ".", "..", "a/",
               "a\x7fb", "a\nb", "x" * 241, "界" * 81]
        for path in paths:
            for replacement in bad:
                with self.subTest(path=path, replacement=replacement):
                    self.rejects(changed(record(), path, replacement), "path")
        self.validate(changed(record(), paths[0], "界" * 80))
        self.validate(changed(record(), paths[0], "x" * 240))
        # Literal Unicode is retained, with no NFC normalization or case folding.
        value = record()
        outputs = value["runtimeInputs"][0]["outputs"]
        outputs.extend([{"abi": "arm64-v8a", "path": "data/é", "size": 1, "sha256": "a" * 64},
                        {"abi": "arm64-v8a", "path": "data/e\u0301", "size": 1, "sha256": "b" * 64}])
        outputs.sort(key=lambda row: (row["abi"], row["path"]))
        self.validate(value)

    def test_canonical_wire_rejects_lexical_mutations_and_invalid_unicode(self):
        wire = ci.canonical_json(record())
        invalid = [b"\xef\xbb\xbf" + wire, wire + b"\n", wire + b" ", b" " + wire,
                   wire.replace(b'"schema":1', b'"schema":true'),
                   wire.replace(b'"schema":1', b'"schema":1.0'),
                   wire.replace(b'"schema":1', b'"schema":1e0'),
                   wire.replace(b'"schema":1', b'"schema":01'),
                   wire.replace(b'"schema":1', b'"schema":+1'),
                   wire.replace(b'"schema":1', b'"schema":-0'),
                   wire.replace(b'"schema":1', b'"schema":NaN'),
                   wire.replace(b'"schema":1', b'"schema":Infinity'),
                   wire.replace(b'"schema":1', b'"schema":-Infinity'),
                   wire.replace(b'"schema":1', b'"schema":10000000000000000000'),
                   wire.replace(b'"version":"1.2.3"', b'"version":"\\u0031.2.3"'),
                   wire.replace(b'"lua"', b'"l\\u0075a"', 1),
                   wire.replace(b'"id":"lua"', b'"id":"lua","\\u0069d":"lua"'),
                   wire.replace(b'"schema":1', b'"schema":1,"schema":1'),
                   wire.replace(b'"state":"unsigned"', b'"state":"unsigned","state":"unsigned"'),
                   wire.replace(b'"version":"1.2.3"', b'"version":"\\ud800"'),
                   wire.replace(b'"version":"1.2.3"', b'"version":"\\udc00"'),
                   wire.replace(b'"version":"1.2.3"', b'"version":"\\u0000"'),
                   wire.replace(b'"version":"1.2.3"', b'"version":"\xff"'),
                   wire.replace(b'"version":"1.2.3"', b'"version":"\xed\xa0\x80"'),
                   json.dumps(record(), ensure_ascii=False).encode("utf-8")]
        # Explicit root-key reordering, independent of dict insertion order.
        decoded = json.loads(wire)
        invalid.append(json.dumps(dict(reversed(list(decoded.items()))), ensure_ascii=False,
                                  separators=(",", ":")).encode("utf-8"))
        for bad in invalid:
            with self.subTest(wire=bad[:100]), self.assertRaises(ci.RecordError):
                ci.validate_provenance(bad, expected_producer=producer(), expected_pins=pins())
        for bad in (bytearray(wire), memoryview(wire), wire.decode("utf-8"), record()):
            with self.subTest(type=type(bad)), self.assertRaises(ci.RecordError):
                ci.validate_provenance(bad, expected_producer=producer(), expected_pins=pins())

    def test_scalar_unicode_is_literal_and_not_normalized(self):
        value = record()
        path = "toolchain/é-e\u0301-😀-\u2028-\u2029.json"
        value["runtimeInputs"][0]["buildInputs"]["path"] = path
        wire = ci.canonical_json(value)
        validated = self.validate(value)
        self.assertIn(path.encode("utf-8"), wire)
        self.assertEqual(validated.wire, wire)
        for bad in (wire.replace("é".encode(), b"\\u00e9"),
                    wire.replace("😀".encode(), b"\\ud83d\\ude00"),
                    wire.replace("\u2028".encode(), b"\\u2028"),
                    wire.replace(b"toolchain/", b"toolchain\\/")):
            with self.assertRaisesRegex(ci.RecordError, "canonical JSON"):
                ci.validate_provenance(bad, expected_producer=producer(), expected_pins=pins())

    def test_candidate_closed_fields_missing_unknown_and_wrong_types(self):
        original = candidate_for()
        for path, obj in objects(original):
            for key in obj:
                value = copy.deepcopy(original)
                del at(value, path)[key]
                with self.subTest(path=path, missing=key), self.assertRaisesRegex(ci.RecordError, "missing or unknown"):
                    self.reference(value)
            value = copy.deepcopy(original)
            at(value, path)["unexpected"] = 1
            with self.subTest(path=path, extra=True), self.assertRaisesRegex(ci.RecordError, "missing or unknown"):
                self.reference(value)
            if path:
                for replacement in (None, True, 1, "object", []):
                    with self.subTest(path=path, type=replacement), self.assertRaises(ci.RecordError):
                        self.reference(changed(original, path, replacement))

    def test_candidate_numeric_ids_sizes_expected_job_and_attempt_are_strict(self):
        paths = [("artifact", "id"), ("artifact", "size"), ("buildJob", "jobId"),
                 ("provenance", "size"), ("checksums", "size")]
        for path in paths:
            maximum = ci.MAX_ID if path[-1] in ("id", "jobId") else (
                ci.MAX_ARTIFACT if path == ("artifact", "size") else ci.MAX_FILE)
            for replacement in (True, False, 0, -1, maximum + 1, "1", None, [], {}):
                with self.subTest(path=path, replacement=replacement), self.assertRaises(ci.RecordError):
                    self.reference(changed(candidate_for(), path, replacement))
        for kwargs in ({"expected_job_id": 2}, {"output_run_attempt": 2}):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ci.RecordError, "mismatch"):
                self.reference(**kwargs)

    def test_candidate_exact_role_name_job_and_success(self):
        for path, replacement in [
            (("artifact", "name"), "qfli-toolchain-script-android"),
            (("artifact", "name"), "qfli-toolchain-lua-android-candidate-1-1"),
            (("artifact", "name"), "qfli-toolchain-script-android-candidate-2-1"),
            (("artifact", "name"), "qfli-toolchain-script-android-candidate-1-2"),
            (("buildJob", "jobKey"), "toolchain_promote"),
            (("buildJob", "jobName"), ""), (("buildJob", "jobName"), "x" * 241),
            (("buildJob", "jobName"), "Synthetic\njob"),
            (("buildJob", "conclusion"), "failure"), (("buildJob", "conclusion"), "skipped"),
            (("buildJob", "conclusion"), True), (("uploadStepId",), "upload_final"),
            (("provenance", "path"), "other.json"), (("checksums", "path"), "other.txt")]:
            with self.subTest(path=path, replacement=replacement), self.assertRaises(ci.RecordError):
                self.reference(changed(candidate_for(), path, replacement))
        for path in (("artifact", "sha256"), ("provenance", "sha256"), ("checksums", "sha256")):
            for sha in (True, None, "A" * 64, "a" * 63, "sha256:" + "a" * 64):
                with self.subTest(path=path, sha=sha), self.assertRaises(ci.RecordError):
                    self.reference(changed(candidate_for(), path, sha))

    def test_job_name_bounds_count_unicode_scalars_not_escaped_wire_bytes(self):
        for name in (" ", "😀" * 240):
            with self.subTest(name=name[:12]):
                value = changed(candidate_for(), ("buildJob", "jobName"), name)
                self.reference(value)
        for name in ("😀" * 241, "job\x7f", "job\t", True, None, [], {}):
            with self.subTest(name=repr(name)[:40]), self.assertRaises(ci.RecordError):
                self.reference(changed(candidate_for(), ("buildJob", "jobName"), name))
        for root in (b"[]", b"null", b"true", b"1", b'"candidate"'):
            with self.subTest(root=root), self.assertRaises(ci.RecordError):
                self.reference(root)

    def test_candidate_wire_requires_canonical_bytes(self):
        candidate = candidate_for()
        good = ci.canonical_json(candidate)
        self.assertEqual(self.reference(good).wire, good)
        for raw in (candidate, good.decode("utf-8"), bytearray(good), memoryview(good), None):
            with self.subTest(raw=type(raw)), self.assertRaises(ci.RecordError):
                ci.validate_candidate_reference(raw, provenance=self.validate(),
                                                expected_job_id=1, output_run_attempt=1)
        for wire in (good + b"\n", b"\xef\xbb\xbf" + good,
                     json.dumps(candidate).encode(),
                     good.replace(b'"jobId":1', b'"jobId":true'),
                     good.replace(b'"jobId":1', b'"jobId":1e0'),
                     good.replace(b'"jobId":1', b'"jobId":1,"\\u006aobId":1'),
                     good.replace(b'"size":1', b'"size":01', 1)):
            with self.subTest(wire=wire[:100]), self.assertRaises(ci.RecordError):
                self.reference(wire)

    def test_candidate_descriptors_bind_actual_validated_bytes(self):
        subject = self.validate()
        stale = record()
        stale["runId"] = 2
        wire = ci.canonical_json(stale)
        candidate = candidate_for(stale)
        # Preserve the expected artifact role/name to reach descriptor equality.
        candidate["artifact"]["name"] = candidate_for()["artifact"]["name"]
        self.assertEqual(len(wire), len(subject.wire))
        with self.assertRaisesRegex(ci.RecordError, "provenance descriptor"):
            self.reference(candidate, provenance=subject)
        candidate = candidate_for()
        sums = sums_for(record(), subject.wire)
        bad = sums.replace(b"  ", b" *", 1)
        self.assertEqual(len(bad), len(sums))
        candidate["checksums"] = descriptor("SHA256SUMS", bad)
        with self.assertRaisesRegex(ci.RecordError, "checksums descriptor"):
            self.reference(candidate, provenance=subject)
        for key in ("provenance", "checksums"):
            candidate = candidate_for()
            candidate[key]["size"] += 1
            with self.assertRaisesRegex(ci.RecordError, key + " descriptor"):
                self.reference(candidate)

    def test_wrappers_reject_raw_or_unissued_values_and_snapshot_mutations(self):
        validated = self.validate()
        for cls in (ci.ValidatedProvenance, ci.ValidatedCandidateReference, ci.ValidatedCandidateMembers):
            with self.subTest(cls=cls), self.assertRaises(TypeError):
                cls()
        for raw in (record(), validated.wire, None, True, object.__new__(ci.ValidatedProvenance)):
            with self.subTest(raw=type(raw)), self.assertRaisesRegex(ci.RecordError, "successfully validated"):
                ci.verify_candidate_members(members_for(), provenance=raw)
            with self.assertRaisesRegex(ci.RecordError, "successfully validated"):
                self.reference(provenance=raw)
        expected, expected_pins = producer(), pins()
        validated = ci.validate_provenance(ci.canonical_json(record()), expected_producer=expected,
                                           expected_pins=expected_pins)
        expected["runId"], expected_pins["coreSha"] = 999, "9" * 40
        source = candidate_for()
        reference = self.reference(source, provenance=validated)
        frozen_wire = reference.wire
        source["provenance"]["sha256"] = "0" * 64
        self.assertEqual(reference.wire, frozen_wire)
        self.assertEqual(validated.wire, ci.canonical_json(record()))
        self.assertEqual(validated._expected_producer_wire, ci.canonical_json(producer()))
        self.assertEqual(validated._expected_pins_wire, ci.canonical_json(pins()))
        self.assertIs(reference._provenance, validated)
        self.assertEqual((reference._expected_job_id, reference._output_run_attempt), (1, 1))
        for wrapper, attribute in ((validated, "_wire"), (validated, "_expected_producer_wire"),
                                   (validated, "_expected_pins_wire"), (validated, "_seal"),
                                   (reference, "_wire"), (reference, "_provenance"),
                                   (reference, "_expected_job_id"), (reference, "_output_run_attempt"),
                                   (reference, "_seal")):
            with self.assertRaises(TypeError):
                setattr(wrapper, attribute, b"bad")
            with self.assertRaises(TypeError):
                delattr(wrapper, attribute)

    def test_exact_members_pass_in_any_order_and_are_frozen(self):
        source = members_for()
        checked = ci.verify_candidate_members(source, provenance=self.validate())
        self.assertIs(type(checked), ci.ValidatedCandidateMembers)
        self.assertEqual(checked.members, tuple(sorted(source)))
        self.assertIsNone(ci.require_identical_original_members(checked, list(reversed(source))))
        source[0] = (source[0][0], b"altered later")
        self.assertIsNone(ci.require_identical_original_members(checked, members_for()))
        for attribute in ("_members", "_provenance", "_seal"):
            with self.subTest(attribute=attribute), self.assertRaises(TypeError):
                setattr(checked, attribute, ())
            with self.assertRaises(TypeError):
                delattr(checked, attribute)
        with self.assertRaises(TypeError):
            checked.members[0] = ("changed", b"changed")

    def test_member_count_duplicates_extra_and_missing_rejected_before_dict(self):
        original = members_for()
        cases = [original[:2], original + [("extra", b"x")], [], dict(original),
                 original + [original[0]],
                 [original[0], original[0], original[2]],
                 [original[0], (original[0][0], b"different"), original[2]],
                 [("extra", b"x"), *original[1:]]]
        for members in cases:
            with self.subTest(members=members), self.assertRaises(ci.RecordError):
                ci.verify_candidate_members(members, provenance=self.validate())
        with self.assertRaisesRegex(ci.RecordError, "Duplicate"):
            ci.verify_candidate_members([original[0], original[0], original[2]], provenance=self.validate())

    def test_different_abi_namespaces_preserve_schema_tuple_identity(self):
        value = record()
        for output in value["runtimeInputs"][0]["outputs"]:
            output["path"] = "runtime/liblua.so"
        self.validate(value)

    def test_equal_digests_cannot_replace_final_raw_byte_equality(self):
        """A mocked collision isolates byte equality after final inventory checks."""
        original = members_for()
        validated = self.validate()
        checked = ci.verify_candidate_members(original, provenance=validated)
        final = list(original)
        final[0] = (original[0][0], b"SYNTHETIC APK B")
        self.assertEqual(len(final[0][1]), len(original[0][1]))
        real_descriptor = ci._descriptor

        def colliding_descriptor(path, data):
            if path == original[0][0]:
                return record()["apk"]
            return real_descriptor(path, data)

        with patch.object(ci, "_descriptor", side_effect=colliding_descriptor):
            # Prove the preceding final-inventory/size/hash guards are satisfied.
            ci.verify_candidate_members(final, provenance=validated)
            with self.assertRaisesRegex(ci.RecordError, "Final original member bytes differ"):
                ci.require_identical_original_members(checked, final)

    def test_member_paths_prefixes_utf8_and_regular_bytes_api(self):
        original = members_for()
        for path in ("/a", "C:/a", "a\\b", "a//b", "a/../b", "a/./b", "a/", "a\0b",
                     "a\x7fb", "a\nb", "界" * 81, "x" * 241):
            with self.subTest(path=path), self.assertRaisesRegex(ci.RecordError, "path"):
                ci.verify_candidate_members([(path, b"x"), *original[1:]], provenance=self.validate())
        for members in ([original[0], ("packages", b"x"), original[2]],
                        [("packages", b"x"), original[0], original[2]]):
            with self.assertRaisesRegex(ci.RecordError, "prefix collision"):
                ci.verify_candidate_members(members, provenance=self.validate())
        for content in ("text", bytearray(b"x"), memoryview(b"x"), None, True, b""):
            with self.subTest(content=type(content)), self.assertRaises(ci.RecordError):
                ci.verify_candidate_members([(original[0][0], content), *original[1:]],
                                            provenance=self.validate())
        for member in (None, "pair", ["x"], ["x", b"x", "extra"], {"path": "x", "bytes": b"x"}):
            with self.assertRaises(ci.RecordError):
                ci.verify_candidate_members([member, *original[1:]], provenance=self.validate())

    def test_stale_embedded_wire_rejected_after_surrounding_hashes_are_rebound(self):
        validated = self.validate()
        stale = record()
        stale["runAttempt"] = 2
        wire = ci.canonical_json(stale)
        members = members_for(stale, wire=wire)
        self.assertEqual(len(wire), len(validated.wire))
        self.assertNotEqual(digest(wire), digest(validated.wire))
        # Both the embedded record and its two-line checksums agree internally.
        with self.assertRaisesRegex(ci.RecordError, "Embedded provenance"):
            ci.verify_candidate_members(members, provenance=validated)
        candidate = candidate_for(stale, wire=wire)
        candidate["artifact"]["name"] = candidate_for()["artifact"]["name"]
        with self.assertRaisesRegex(ci.RecordError, "provenance descriptor"):
            self.reference(candidate, provenance=validated)

    def test_equal_size_apk_substitution_hits_hash_even_with_new_checksum(self):
        original = members_for()
        swapped = b"SYNTHETIC APK B"
        self.assertEqual(len(swapped), len(original[0][1]))
        value = record(swapped)
        # Rebind checksum to substituted APK and ORIGINAL embedded provenance.
        sums = sums_for(value, original[1][1])
        with self.assertRaisesRegex(ci.RecordError, "APK actual size/hash"):
            ci.verify_candidate_members([(original[0][0], swapped), original[1], ("SHA256SUMS", sums)],
                                        provenance=self.validate())
        checks = ci.verify_candidate_members(original, provenance=self.validate())
        # Rebind provenance/checksums coherently too: the frozen candidate still wins.
        rewritten = members_for(value, apk=swapped)
        with self.assertRaisesRegex(ci.RecordError, "Embedded provenance"):
            ci.require_identical_original_members(checks, rewritten)

    def test_checksum_inventory_exact_spelling_sort_order_and_members(self):
        original = members_for()
        sums = original[2][1]
        lines = sums.splitlines(keepends=True)
        self.assertEqual(len(lines), 2)
        self.assertTrue(all(line.endswith(b"\n") for line in lines))
        cases = [b"".join(reversed(lines)), lines[0], lines[0] + lines[0],
                 sums + lines[0], sums + b"0" * 64 + b"  extra\n",
                 sums + b"0" * 64 + b"  SHA256SUMS\n", sums.rstrip(b"\n"),
                 sums.replace(b"\n", b"\r\n"), sums.replace(b"  ", b" ", 1),
                 sums.replace(b"  ", b" *", 1), sums.upper(),
                 b"\xef\xbb\xbf" + sums, sums.replace(b"packages/", b"packages//"),
                 sums.replace(b"toolchain-provenance.json", b"toolchain-provenance.jsox"),
                 (b"1" if sums[:1] == b"0" else b"0") + sums[1:]]
        for bad in cases:
            with self.subTest(checksums=bad[:90]), self.assertRaisesRegex(ci.RecordError, "SHA256SUMS"):
                ci.verify_candidate_members([*original[:2], ("SHA256SUMS", bad)], provenance=self.validate())
            # Surrounding descriptor is rebound; failure must remain at byte binding.
            with self.assertRaisesRegex(ci.RecordError, "checksums descriptor|size"):
                self.reference(candidate_for(sums=bad))

    def test_identical_invalid_sets_cannot_create_a_validated_candidate(self):
        invalid_sets = [[], [("bad", b"same")] * 3,
                        [(name, b"same") for name, unused in members_for()],
                        members_for(sums=b"malformed checksum bytes")]
        for members in invalid_sets:
            with self.subTest(members=members), self.assertRaisesRegex(ci.RecordError, "successfully validated"):
                ci.require_identical_original_members(members, copy.deepcopy(members))
            with self.assertRaises(ci.RecordError):
                ci.verify_candidate_members(members, provenance=self.validate())
        raw = object.__new__(ci.ValidatedCandidateMembers)
        with self.assertRaisesRegex(ci.RecordError, "successfully validated"):
            ci.require_identical_original_members(raw, members_for())
        with self.assertRaisesRegex(ci.RecordError, "successfully validated"):
            ci.require_identical_original_members(self.reference(), members_for())

    def test_final_exact_inventory_and_each_original_member_remain_required(self):
        original = members_for()
        checked = ci.verify_candidate_members(original, provenance=self.validate())
        for final in (original[:2], original + [("extra", b"x")], dict(original),
                      [original[0], original[0], original[2]],
                      [original[0], ("packages", b"x"), original[2]]):
            with self.subTest(final=final), self.assertRaises(ci.RecordError):
                ci.require_identical_original_members(checked, final)
        for index in range(3):
            final = list(original)
            name, payload = final[index]
            final[index] = (name, payload[:-1] + bytes([payload[-1] ^ 1]))
            with self.subTest(member=name), self.assertRaises(ci.RecordError):
                ci.require_identical_original_members(checked, final)

    def test_different_zip_containers_preserve_identical_original_members(self):
        """Only synthetic container identity differs; no API digest authentication."""
        members = members_for()
        archives = []
        for compression, ordered in ((zipfile.ZIP_STORED, members),
                                     (zipfile.ZIP_DEFLATED, list(reversed(members)))):
            output = io.BytesIO()
            with zipfile.ZipFile(output, "w", compression=compression) as archive:
                for path, data in ordered:
                    archive.writestr(path, data)
            archives.append(output.getvalue())
        self.assertNotEqual(digest(archives[0]), digest(archives[1]))
        observed = []
        for container in archives:
            with zipfile.ZipFile(io.BytesIO(container)) as archive:
                observed.append([(info.filename, archive.read(info)) for info in archive.infolist()])
        candidate = ci.verify_candidate_members(observed[0], provenance=self.validate())
        self.assertIsNone(ci.require_identical_original_members(candidate, observed[1]))
        first = candidate_for()
        second = copy.deepcopy(first)
        first["artifact"].update(size=len(archives[0]), sha256=digest(archives[0]))
        second["artifact"].update(size=len(archives[1]), sha256=digest(archives[1]))
        self.reference(first)
        self.reference(second)

    def test_coherent_equal_size_rebinding_cannot_establish_external_apk_truth(self):
        """Each coherent set checks independently; trusted context is not an APK oracle."""
        first, second = b"SYNTHETIC APK A", b"SYNTHETIC APK B"
        self.assertEqual(len(first), len(second))
        checked = []
        for apk in (first, second):
            value = record(apk)
            provenance = self.validate(value)
            self.reference(candidate_for(value), provenance=provenance)
            members = members_for(value, apk=apk)
            inventory = ci.verify_candidate_members(members, provenance=provenance)
            self.assertIsNone(ci.require_identical_original_members(inventory, members))
            checked.append(inventory)
        self.assertNotEqual(checked[0].members, checked[1].members)
        with self.assertRaisesRegex(ci.RecordError, "Embedded provenance"):
            ci.require_identical_original_members(checked[0], checked[1].members)

    def test_pure_consistency_explicitly_does_not_inspect_or_authenticate_fake_apk(self):
        """A coherent fake has byte consistency, never a runtime/authenticity pass."""
        fake = b"NOT AN APK; SYNTHETIC PURE-RECORD COVERAGE ONLY"
        value = record(fake)
        validated = self.validate(value)
        self.reference(candidate_for(value), provenance=validated)
        members = members_for(value, apk=fake)
        inventory = ci.verify_candidate_members(members, provenance=validated)
        self.assertIsNone(ci.require_identical_original_members(inventory, members))

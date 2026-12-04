"""Pure Lua same-producer record checks, limited v0 of Next's frozen contract.

Contract: Next amendment 5, 67b384e0be946af43796852ceb920f15ee0b5c42,
design blob 40c81bc0e2da3c9339ecaab8c0069627d92c637a, and the unchanged
release-gate/next-gate-records.schema.json + next-gate-contract-draft.md. Its
predecessor is amendment 4, bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd,
design blob 9ea3fe76c25afe3e007d338c06b15d4dd84892fc. Amendment 4's predecessor
is amendment 3, 2ceb001003b4185b01544242116bb7fb0d07e1e4.
This module has no CLI, network, extraction, record writer or promotion path.
Every non-null runtime producer fails as unsupported. This module checks only
record shape, canonical bytes, declared context and original-member consistency.

Coverage is deliberately limited: no API/job/attempt authentication, no
needs/uploader mapping, no raw runtime/source/recipe closure, no actual
APK/runtime/manifest/payload/signer inspection, and no OIDC. These remain
mandatory external gates, including actual same-run runtime truth. Callers
must supply independently trusted producer and pin expectations. Matching
self-consistent records and bytes cannot establish authenticity or eligibility.

Member inputs are lists/tuples of (canonical path, immutable bytes) pairs,
preserving duplicates from the caller's independently checked regular archive
entries. Never convert untrusted entries to a dict before these checks. ZIP
container identity, entry metadata and safe decompression are external gates.
Validated wrappers retain immutable byte snapshots; they are API state guards,
not a security boundary against Python code modifying module internals.
"""

import hashlib
import re
from urllib.parse import urlsplit

from ci_toolchain_package import (
    ABIS, APPLICATION_ID, PackageError as RecordError, canonical_json,
    exact_keys, integer, relative_path, require, strict_json, text, unique_strings,
)


CONTRACT_SHA = "67b384e0be946af43796852ceb920f15ee0b5c42"
REPOSITORY = "azurekiln2333/qflistudio-lua"
WORKFLOW_PATH = ".github/workflows/apps.yml"
PROVENANCE_MEMBER = "toolchain-provenance.json"
CHECKSUMS_MEMBER = "SHA256SUMS"
MAX_ID = 9007199254740991
MAX_FILE = 2147483648
MAX_ARTIFACT = 4294967296
MAX_VERSION_CODE = "9223372036854775807"
PRODUCER_KEYS = frozenset({
    "repository", "repositoryId", "repositoryOwnerId", "workflowPath", "workflowId",
    "sourceSha", "branch", "event", "runId", "runAttempt",
})
PROVENANCE_KEYS = PRODUCER_KEYS | {
    "schema", "recordType", "toolchainId", "version", "applicationId",
    "longVersionCode", "abis", "apk", "manifestSha256", "capabilitiesSha256",
    "payloadSha256", "runtimeInputs", "signing", "pins",
}
_SEAL = object()


class _Validated:
    __slots__ = ()

    def __new__(cls, *args, **kwargs):
        raise TypeError("Validated objects are returned only by successful validators")

    def __setattr__(self, name, value):
        raise TypeError("Validated snapshots are immutable")

    def __delattr__(self, name):
        raise TypeError("Validated snapshots are immutable")


class ValidatedProvenance(_Validated):
    """Canonical bytes bound to their exact trusted producer and pin snapshots."""

    __slots__ = ("_wire", "_expected_producer_wire", "_expected_pins_wire", "_seal")

    @property
    def wire(self):
        return self._wire


class ValidatedCandidateReference(_Validated):
    """Closed reference bound to provenance, job, attempt and exact wire bytes."""

    __slots__ = ("_wire", "_provenance", "_expected_job_id", "_output_run_attempt", "_seal")

    @property
    def wire(self):
        return self._wire


class ValidatedCandidateMembers(_Validated):
    """Exact, verified three-member inventory; no archive/authentication claim."""

    __slots__ = ("_members", "_provenance", "_seal")

    @property
    def members(self):
        return self._members


def _issued(cls, **fields):
    result = object.__new__(cls)
    for key, value in fields.items():
        object.__setattr__(result, "_" + key, value)
    object.__setattr__(result, "_seal", _SEAL)
    return result


def _checked(value, cls, label):
    require(type(value) is cls and getattr(value, "_seal", None) is _SEAL,
            f"{label} must be a successfully validated {cls.__name__}")
    return value


def _wire(data, label):
    require(type(data) is bytes, f"{label} must be immutable canonical JSON bytes")
    # The closed schema bounds record contents; do not impose a smaller wire cap.
    value = strict_json(data, maximum=len(data), label=label)
    require(canonical_json(value) == data, f"{label} is not canonical JSON bytes")
    return value


def _snapshot(value, label):
    """Detach parsed input from mutable caller objects; bytes retain wire checks."""
    wire = value if type(value) is bytes else canonical_json(value)
    return _wire(wire, label), wire


def _token(value, pattern, label, maximum):
    text(value, label, maximum=4 * maximum)
    require(1 <= len(value) <= maximum and re.fullmatch(pattern, value) is not None,
            f"Invalid {label}")
    return value


def _commit(value, label):
    return _token(value, r"[0-9a-f]{40}", label, 40)


def _digest(value, label):
    return _token(value, r"[0-9a-f]{64}", label, 64)


def _id(value, label):
    return integer(value, 1, MAX_ID, label)


def _producer(value):
    exact_keys(value, PRODUCER_KEYS, label="producer")
    require(value["repository"] == REPOSITORY and value["workflowPath"] == WORKFLOW_PATH,
            "Producer repository/workflow is outside the Lua catalog")
    for key in ("repositoryId", "repositoryOwnerId", "workflowId", "runId", "runAttempt"):
        _id(value[key], "producer " + key)
    _commit(value["sourceSha"], "producer sourceSha")
    require(value["branch"] == "main" and type(value["event"]) is str
            and value["event"] in ("push", "workflow_dispatch"),
            "Producer requires a main push/workflow_dispatch context")


def _pins(value):
    exact_keys(value, {"contractSha", "coreSha", "nextSha"}, label="pins")
    for key in ("contractSha", "coreSha", "nextSha"):
        _commit(value[key], "pins " + key)
    require(value["contractSha"] == CONTRACT_SHA, "Wrong frozen contractSha")


def _file(value, label, *, repository_file=False):
    keys = {"path", "size", "sha256"}
    if repository_file:
        keys |= {"repository", "sourceSha"}
    exact_keys(value, keys, label=label)
    relative_path(value["path"])
    integer(value["size"], 1, MAX_FILE, label + " size")
    _digest(value["sha256"], label + " sha256")
    if repository_file:
        _token(value["repository"], r"[a-z0-9][a-z0-9-]*/[A-Za-z0-9][A-Za-z0-9._-]*",
               label + " repository", 140)
        _commit(value["sourceSha"], label + " sourceSha")


def _add_path(path, files, directories, label):
    """Reject duplicates and prefix conflicts without losing decoded names."""
    relative_path(path)
    require(path not in files, f"Duplicate {label} path")
    require(path not in directories, f"{label} file/directory prefix collision")
    parts = path.split("/")
    parents = ["/".join(parts[:index]) for index in range(1, len(parts))]
    require(not any(parent in files for parent in parents),
            f"{label} file/directory prefix collision")
    files.add(path)
    directories.update(parents)


def _source(value):
    exact_keys(value, {"kind", "uri", "revision", "sha256"}, label="runtime source")
    require(type(value["kind"]) is str and value["kind"] in ("git", "archive"),
            "Invalid runtime source kind")
    uri = _token(value["uri"], r"https://[^@\s\\\x00-\x1f\x7f]+", "runtime source URI", 2048)
    try:
        parsed = urlsplit(uri)
        require(parsed.scheme == "https" and parsed.hostname is not None
                and parsed.username is None and parsed.password is None,
                "Runtime source URI must be credential-free HTTPS")
        # Accessing port also rejects malformed/out-of-range authority ports.
        port = parsed.port
        require(port is None or 1 <= port <= 65535, "Invalid runtime source URI port")
    except ValueError as error:
        raise RecordError("Invalid runtime source URI") from error
    _token(value["revision"], r"[A-Za-z0-9][A-Za-z0-9._+-]*", "runtime source revision", 128)
    if value["kind"] == "git":
        _commit(value["revision"], "runtime git revision")
    _digest(value["sha256"], "runtime source sha256")


def _runtimes(value, producer):
    require(type(value) is list and 1 <= len(value) <= 128, "Invalid runtimeInputs count/type")
    ids, output_keys = [], set()
    output_namespaces = {abi: (set(), set()) for abi in ABIS}
    recipe_files, recipe_directories, recipes = set(), set(), {}
    for runtime in value:
        exact_keys(runtime, {"id", "source", "buildInputs", "producer", "outputs"},
                   label="runtimeInput")
        ids.append(_token(runtime["id"], r"[a-z][a-z0-9._-]{0,63}", "runtimeInput id", 64))
        require(runtime["producer"] is None,
                "Non-null runtime producer is unsupported by limited same-producer v0")
        _source(runtime["source"])
        recipe = runtime["buildInputs"]
        _file(recipe, "runtime buildInputs", repository_file=True)
        require(recipe["repository"] == producer["repository"]
                and recipe["sourceSha"] == producer["sourceSha"],
                "Same-producer buildInputs repository/sourceSha mismatch")
        path = recipe["path"]
        if path in recipes:
            # Several runtime inputs may reference one identical immutable blob.
            require(recipes[path] == recipe, "Conflicting shared buildInputs descriptor")
        else:
            _add_path(path, recipe_files, recipe_directories, "buildInputs")
            recipes[path] = recipe
        outputs = runtime["outputs"]
        require(type(outputs) is list and 2 <= len(outputs) <= 8192,
                "Invalid runtime outputs count/type")
        keys, abis = [], set()
        for output in outputs:
            exact_keys(output, {"abi", "path", "size", "sha256"}, label="runtime output")
            require(type(output["abi"]) is str and output["abi"] in ABIS, "Invalid runtime output ABI")
            _file({key: output[key] for key in ("path", "size", "sha256")}, "runtime output file")
            key = (output["abi"], output["path"])
            require(key not in output_keys, "Duplicate runtime output (abi,path)")
            output_keys.add(key)
            keys.append(key)
            abis.add(output["abi"])
            # Each ABI has an independent package-member namespace.
            files, directories = output_namespaces[output["abi"]]
            _add_path(output["path"], files, directories, "runtime output")
        require(keys == sorted(set(keys)), "Runtime outputs must be sorted unique (abi,path)")
        require(abis == set(ABIS), "Runtime outputs must cover both ABIs")
    require(ids == sorted(set(ids)), "runtimeInputs must be sorted unique by id")


def _signing(value):
    exact_keys(value, {"state", "currentSignerSha256"}, label="signing")
    require(type(value["state"]) is str and value["state"] in ("unsigned", "debug"),
            "Invalid signing state")
    unique_strings(value["currentSignerSha256"], "current signers", maximum=16,
                   minimum=0 if value["state"] == "unsigned" else 1,
                   pattern=re.compile(r"[0-9a-f]{64}\Z"), sorted_set=True)
    require(value["state"] != "unsigned" or value["currentSignerSha256"] == [],
            "Unsigned APK must have an empty current signer set")


def _validate_provenance_value(value, expected_producer, expected_pins):
    exact_keys(value, PROVENANCE_KEYS, label="provenance")
    integer(value["schema"], 1, 1, "provenance schema")
    require(value["recordType"] == "qfli-toolchain-provenance" and value["toolchainId"] == "lua",
            "Wrong Lua provenance record identity")
    producer = {key: value[key] for key in PRODUCER_KEYS}
    _producer(producer)
    _pins(value["pins"])
    require(producer == expected_producer, "Provenance producer does not match trusted expectations")
    require(value["pins"] == expected_pins, "Provenance pins do not match trusted expectations")
    _token(value["version"], r"[0-9][A-Za-z0-9._-]{0,63}", "version", 64)
    require(value["applicationId"] == APPLICATION_ID, "Wrong Lua applicationId")
    code = _token(value["longVersionCode"], r"[1-9][0-9]{0,18}", "longVersionCode", 19)
    require(len(code) < 19 or code <= MAX_VERSION_CODE, "longVersionCode exceeds INT64")
    require(type(value["abis"]) is list and value["abis"] == list(ABIS), "Wrong exact ABI array")
    _file(value["apk"], "APK")
    require(value["apk"]["path"] ==
            f"packages/qfli-toolchain-script-{value['version']}-android-arm64-x64.apk",
            "APK filename does not match the exact Lua version")
    for key in ("manifestSha256", "capabilitiesSha256", "payloadSha256"):
        _digest(value[key], key)
    _signing(value["signing"])
    _runtimes(value["runtimeInputs"], producer)


def validate_provenance(wire, *, expected_producer, expected_pins):
    """Validate canonical record bytes against required declared context.

    The expected producer and pins are closed, independently validated snapshots.
    This checks record/canonical/declared-context consistency only. It does not
    authenticate API jobs, uploaders, runtime sources, APK contents or OIDC.
    """
    expected_producer, expected_producer_wire = _snapshot(expected_producer, "expected producer")
    expected_pins, expected_pins_wire = _snapshot(expected_pins, "expected pins")
    _producer(expected_producer)
    _pins(expected_pins)
    value = _wire(wire, "provenance")
    _validate_provenance_value(value, expected_producer, expected_pins)
    return _issued(ValidatedProvenance, wire=wire,
                   expected_producer_wire=expected_producer_wire,
                   expected_pins_wire=expected_pins_wire)


def _provenance_value(provenance):
    _checked(provenance, ValidatedProvenance, "provenance")
    value = _wire(provenance.wire, "validated provenance")
    exact_keys(value, PROVENANCE_KEYS, label="validated provenance")
    expected_producer = _wire(provenance._expected_producer_wire, "validated expected producer")
    expected_pins = _wire(provenance._expected_pins_wire, "validated expected pins")
    _producer(expected_producer)
    _pins(expected_pins)
    _validate_provenance_value(value, expected_producer, expected_pins)
    return value


def _descriptor(path, data):
    return {"path": path, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _checksums(provenance, value):
    # Expected bytes only: no record/file emission. No self-checksum or cycle.
    hashes = {value["apk"]["path"]: value["apk"]["sha256"],
              PROVENANCE_MEMBER: hashlib.sha256(provenance.wire).hexdigest()}
    return "".join(f"{hashes[path]}  {path}\n" for path in sorted(hashes)).encode("utf-8")


def validate_candidate_reference(value, *, provenance, expected_job_id, output_run_attempt):
    """Validate canonical candidate-reference bytes and their member bindings.

    The two file descriptors bind actual validated canonical provenance bytes
    and the uniquely determined SHA256SUMS bytes. verify_candidate_members must
    separately compare the observed members. Archive metadata remains asserted
    data until external API/archive checks. Job/attempt parameters are required
    trusted integers, not transport strings. Returns ValidatedCandidateReference.
    """
    subject = _provenance_value(provenance)
    _id(expected_job_id, "expected job ID")
    _id(output_run_attempt, "output run attempt")
    require(output_run_attempt == subject["runAttempt"], "Candidate output run attempt mismatch")
    wire = value
    value = _wire(wire, "candidate reference")
    exact_keys(value, {"artifact", "provenance", "checksums", "buildJob", "uploadStepId"},
               label="candidate")
    artifact = value["artifact"]
    exact_keys(artifact, {"id", "name", "size", "sha256"}, label="candidate artifact")
    _id(artifact["id"], "artifact ID")
    _token(artifact["name"], r"[A-Za-z0-9][A-Za-z0-9._-]*", "artifact name", 200)
    integer(artifact["size"], 1, MAX_ARTIFACT, "artifact size")
    _digest(artifact["sha256"], "artifact sha256")
    require(artifact["name"] ==
            f"qfli-toolchain-script-android-candidate-{subject['runId']}-{subject['runAttempt']}",
            "Candidate artifact name/run/attempt mismatch")
    job = value["buildJob"]
    exact_keys(job, {"jobKey", "jobId", "jobName", "conclusion"}, label="completed buildJob")
    _token(job["jobKey"], r"[a-z][a-z0-9_]{0,63}", "buildJob key", 64)
    _id(job["jobId"], "buildJob ID")
    _token(job["jobName"], r"[^\x00-\x1f\x7f]+", "buildJob name", 240)
    require(job["jobKey"] == "toolchain_candidate" and job["jobId"] == expected_job_id
            and job["conclusion"] == "success", "Candidate completed buildJob mismatch")
    require(value["uploadStepId"] == "upload_candidate", "Wrong candidate uploadStepId")
    for key in ("provenance", "checksums"):
        _file(value[key], "candidate " + key)
    require(value["provenance"] == _descriptor(PROVENANCE_MEMBER, provenance.wire),
            "Candidate provenance descriptor differs from validated bytes")
    require(value["checksums"] == _descriptor(CHECKSUMS_MEMBER, _checksums(provenance, subject)),
            "Candidate checksums descriptor differs from expected bytes")
    return _issued(ValidatedCandidateReference, wire=wire, provenance=provenance,
                   expected_job_id=expected_job_id, output_run_attempt=output_run_attempt)


def _inventory(members):
    require(type(members) in (list, tuple), "Members must preserve duplicate names in a list/tuple")
    require(len(members) == 3, "Expected exactly three original regular members")
    files, directories, rows = set(), set(), []
    for member in members:
        require(type(member) in (list, tuple) and len(member) == 2, "Invalid member pair")
        path, data = member
        _add_path(path, files, directories, "member")
        require(type(data) is bytes, "Member contents must be immutable bytes")
        integer(len(data), 1, MAX_FILE, "member size")
        rows.append((path, data))
    return tuple(sorted(rows, key=lambda row: row[0]))


def verify_candidate_members(members, *, provenance):
    """Check duplicate-safe exact inventory, embedded wire, APK hash and checksums.

    Returns ValidatedCandidateMembers retaining the exact three immutable
    original members. It establishes byte consistency only, not an actual APK,
    signer, runtime, producer job or authenticated upload.
    """
    value = _provenance_value(provenance)
    rows = _inventory(members)
    observed = dict(rows)  # Only after duplicate/prefix validation above.
    require(set(observed) == {value["apk"]["path"], PROVENANCE_MEMBER, CHECKSUMS_MEMBER},
            "Candidate member inventory differs from exact original names")
    require(observed[PROVENANCE_MEMBER] == provenance.wire,
            "Embedded provenance differs from exact validated canonical bytes")
    require(_descriptor(value["apk"]["path"], observed[value["apk"]["path"]]) == value["apk"],
            "Candidate APK actual size/hash mismatch")
    require(observed[CHECKSUMS_MEMBER] == _checksums(provenance, value),
            "SHA256SUMS must match the exact sorted two-line original inventory")
    return _issued(ValidatedCandidateMembers, members=rows, provenance=provenance)


def require_identical_original_members(candidate, final):
    """Require a validated candidate and revalidate final before byte comparison.

    final is an uncollapsed list/tuple of member pairs. All three original bytes
    must match. Container ZIP hashes are deliberately outside this interface.
    Success returns None, never a pass receipt or promotion authorization.
    """
    _checked(candidate, ValidatedCandidateMembers, "candidate")
    checked_candidate = verify_candidate_members(candidate.members, provenance=candidate._provenance)
    checked_final = verify_candidate_members(final, provenance=candidate._provenance)
    require(checked_candidate.members == checked_final.members, "Final original member bytes differ")

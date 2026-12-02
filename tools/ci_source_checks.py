"""Run source-quality gates on Actions, never in a developer checkout.

The workflow owns SDK/compiler provisioning. Existing application/native helpers
own those toolchains; this helper only maps source checks and records their
fail-closed results. No application package is built here.
"""

import argparse
import ast
import difflib
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import traceback


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "build/quality/reports"
BASELINE = "2edc9b0417775374af2b60d3f22bc34c08bc5c47"
CORE_COMMIT = "8e031313ffc8d531c5a6b4d131f721f35da04c86"
MIGRATION = ".trellis/tasks/11-26-github-cloud-migration/"
GROUPS = {"baselineTasks", "bootstrapTasks", "installerTasks", "migrationTasks",
          "runtime", "specs", "skills", "platform"}
TRELLIS_METADATA = {".trellis/.version", ".trellis/.template-hashes.json"}
CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
BROWSER_ANNOTATION = re.compile(r"@TestOn\(\s*['\"]browser['\"]\s*\)")
MANDATORY_VM = (
    "reports the bridge version",
    "every lesson prints its authored output",
    "every example runs and matches its expected output",
    "full packaged1282 host runtime acceptance",
)
POSIX_REQUIRED = (
    "Android platform attempts the discovered POSIX shell",
    "refuses a symlink followed by .. that physically re-enters the run dir",
)
WINDOWS_REQUIRED = ("a locked registry preserves previous projects and permits retry",)
REQUIRED_RUNTIME = {
    ".trellis/workflow.md", ".trellis/config.yaml", ".trellis/.gitignore",
    *TRELLIS_METADATA,
    *[f".trellis/scripts/{name}.py" for name in (
        "__init__", "task", "get_context", "get_developer", "init_developer", "add_session")],
    ".trellis/scripts/common/__init__.py",
    ".trellis/agents/check.md", ".trellis/agents/implement.md",
}
REQUIRED_SKILLS = {
    f".agents/skills/trellis-{name}/SKILL.md" for name in (
        "start", "before-dev", "check", "continue", "finish-work", "brainstorm", "channel", "update-spec", "break-loop")
} | {f".agents/skills/trellis-channel/references/{name}.md" for name in (
    "workflows", "forum", "workers", "progress-debugging", "command-reference")}
REQUIRED_PLATFORM = {"AGENTS.md", ".codex/hooks.json", ".codex/config.toml", *[
    f".codex/hooks/{name}.py" for name in (
        "inject-workflow-state", "inject-subagent-context", "session-start")]}
PRIVATE_IGNORE_PROBES = (
    ".trellis/.developer", ".trellis/.current-task", ".trellis/.runtime/quality-probe.json",
    ".trellis/workspace/quality-probe/journal-1.md", ".trellis/.ralph-state.json",
    ".trellis/.agents/quality-probe", ".trellis/.agent-log", ".trellis/.session-id",
    ".trellis/.plan-log", ".trellis/quality-probe.tmp", ".trellis/.backup-quality/file",
    ".trellis/quality-probe.new", ".trellis/scripts/common/__pycache__/quality.pyc",
    "android/local.properties", "android/key.properties", "ohos/local.properties",
)
WINDOWS_ALLOWED_SKIPS = {
    "Android platform attempts the discovered POSIX shell",
    "refuses a path with a dangling symlink that cannot be resolved",
    "refuses a symlink followed by .. that physically re-enters the run dir",
    "refuses a symlinked parent that resolves inside the run directory",
}


def require_actions(environ=None):
    env = os.environ if environ is None else environ
    if env.get("GITHUB_ACTIONS") != "true" or not env.get("GITHUB_RUN_ID"):
        raise RuntimeError("Source-quality execution is permitted only in GitHub Actions")


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def git(*args, cwd=ROOT):
    return subprocess.check_output(
        ["git", "--no-optional-locks", *args], cwd=cwd, text=True,
        encoding="utf-8", errors="strict",
    ).strip()


def tracked_paths(prefix=None):
    command = ["git", "--no-optional-locks", "ls-files", "-z"]
    if prefix:
        command += ["--", prefix]
    output = subprocess.check_output(command, cwd=ROOT).decode("utf-8")
    return set(filter(None, output.split("\0")))


def run(command, log_name, *, env=None, timeout=1800):
    """Retain complete evidence and propagate the actual command exit code."""
    REPORTS.mkdir(parents=True, exist_ok=True)
    command = list(map(str, command))
    log = REPORTS / log_name
    print("+ " + repr(command), flush=True)
    with log.open("w", encoding="utf-8") as stream:
        with subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                              errors="replace") as process:
            # communicate enforces a wall-clock timeout even if a child stops
            # producing lines. Its full output is retained, not a success tail.
            try:
                output, _ = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                process.kill()
                output, _ = process.communicate()
                stream.write(output)
                print(output, end="", flush=True)
                raise RuntimeError(f"Timed out after {timeout}s; see {log.name}")
            stream.write(output)
            print(output, end="", flush=True)
            if process.returncode:
                raise RuntimeError(f"Command failed ({process.returncode}); see {log.name}")
    return output


def host_platform():
    name = os.environ.get("QFLI_PLATFORM")
    if name not in ("linux", "windows"):
        raise RuntimeError("QFLI_PLATFORM must be linux or windows for a host gate")
    if (name == "windows") != (os.name == "nt"):
        raise RuntimeError("Requested platform differs from this host")
    return name


def sdk_binary(name):
    sdk = Path(os.environ["QFLI_FLUTTER_ROOT"])
    binary = sdk / "bin" / (name + (".bat" if os.name == "nt" else ""))
    if not binary.is_file():
        raise FileNotFoundError(binary)
    return binary


def native_paths(platform, root=ROOT):
    extension = "dll" if platform == "windows" else "so"
    directory = root / "native/build" / platform
    return (directory / f"libqfli_lua.{extension}",
            directory / f"libqfli_script.{extension}",
            directory / "script" / f"libqfli_script.{extension}")


def runtime_environment():
    platform = host_platform()
    lua, script, _ = native_paths(platform)
    for path in (lua, script):
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f"Missing real native runtime: {path}")
    env = os.environ.copy()
    env.update({"QFLI_LUA_LIBRARY": str(lua.resolve()),
                "QFLI_SCRIPT_LIBRARY": str(script.resolve()),
                "LUA_CONTENT_FULL": "1", "CI": "true"})
    # Default constructors use repository paths first. Loader paths also cover
    # subprocesses and the runtime's explicit fallback on each platform.
    loader = "PATH" if platform == "windows" else "LD_LIBRARY_PATH"
    env[loader] = str(lua.parent.resolve()) + os.pathsep + env.get(loader, "")
    return env


def portable_manifest_errors(document, tracked, baseline_tasks):
    errors = []
    if document.get("schemaVersion") != 1 or not isinstance(document.get("groups"), dict):
        return ["portable-files.json requires schemaVersion 1 and a groups object"]
    groups = document["groups"]
    if set(groups) != GROUPS:
        errors.append(f"Portable group names differ: {sorted(set(groups) ^ GROUPS)}")
    runtime = groups.get("runtime")
    if isinstance(runtime, list):
        missing_metadata = TRELLIS_METADATA - {path for path in runtime if isinstance(path, str)}
        if missing_metadata:
            errors.append(f"runtime omits public Trellis metadata: {sorted(missing_metadata)}")
    for name in GROUPS:
        paths = groups.get(name)
        if not isinstance(paths, list) or not paths:
            errors.append(f"Empty or invalid portable group: {name}")
            continue
        if not all(isinstance(path, str) for path in paths):
            errors.append(f"Non-string portable path in {name}")
            continue
        if len(set(paths)) != len(paths):
            errors.append(f"Duplicate paths in {name}")
        for path in paths:
            pure = PurePosixPath(path)
            if pure.is_absolute() or ".." in pure.parts or "\\" in path or str(pure) != path:
                errors.append(f"Noncanonical repository-relative path: {path}")
            if path not in tracked:
                errors.append(f"Portable input is not tracked: {path}")
    if set(groups.get("baselineTasks", [])) != set(baseline_tasks) or len(baseline_tasks) != 185:
        errors.append("baselineTasks must exactly preserve the 185 baseline task files")
    for name, prefix in (("bootstrapTasks", ".trellis/tasks/00-bootstrap-guidelines/"),
                         ("installerTasks", ".trellis/tasks/11-17-app-installer-packages/"),
                         ("migrationTasks", MIGRATION)):
        actual = {path for path in tracked if path.startswith(prefix)}
        if actual != set(groups.get(name, [])):
            errors.append(f"{name} omits or invents tracked task records: "
                          f"{sorted(actual ^ set(groups.get(name, [])))}")
    actual_specs = {path for path in tracked
                    if path.startswith(".trellis/spec/") and path.endswith(".md")}
    if len(actual_specs) < 23 or actual_specs != set(groups.get("specs", [])):
        errors.append("specs must inventory every tracked project spec (at least the existing 23)")
    return errors


def progress_errors(document):
    if document.get("schemaVersion") != 1 or not isinstance(document.get("sessions"), list):
        return ["project-progress.json requires schemaVersion 1 and sessions"]
    sessions = document["sessions"]
    errors = []
    if len(sessions) != 7 or {row.get("id") for row in sessions if isinstance(row, dict)} != set(range(1, 8)):
        errors.append("The historical progress record must cover each session 1..7 exactly once")
    required = {"id", "date", "title", "sourceCommits", "evidence", "limits", "outstanding"}
    for row in sessions:
        if not isinstance(row, dict) or not required.issubset(row):
            errors.append("Historical session is missing required fields")
            continue
        if not re.fullmatch(r"2026-\d{2}-\d{2}", str(row["date"])) or not row["title"]:
            errors.append(f"Invalid session date/title: {row['id']}")
        for field in ("sourceCommits", "evidence", "limits", "outstanding"):
            if not isinstance(row[field], list):
                errors.append(f"Session {row['id']} {field} must be a list")
        if not row["evidence"] or not row["limits"]:
            errors.append(f"Session {row['id']} requires evidence and explicit verification limits")
    if not document.get("activeTasks") or not document.get("preservation"):
        errors.append("Progress must record activeTasks and preservation boundaries")
    return errors


def private_source_path(path):
    parts = PurePosixPath(path).parts
    return (path == ".tmp_bytecode_block.txt"
            or path.startswith((".trellis/workspace/", ".trellis/.runtime/", ".trellis/.agents/"))
            or path in (".trellis/.developer", ".trellis/.current-task", ".trellis/.ralph-state.json",
                        ".trellis/.agent-log", ".trellis/.session-id", ".trellis/.plan-log")
            or any(part in {"build", ".dart_tool", "__pycache__", "node_modules", "oh_modules", ".hvigor"}
                   for part in parts)
            or path.endswith((".pyc", ".p12", ".pfx", ".jks", ".keystore", ".pem", ".key"))
            or PurePosixPath(path).name in {"local.properties", "key.properties"})


def public_closure_errors(tracked, root=ROOT):
    errors = []
    required = REQUIRED_RUNTIME | REQUIRED_SKILLS | REQUIRED_PLATFORM
    missing = required - tracked
    if missing:
        errors.append(f"Missing minimum public runtime/skill/platform closure: {sorted(missing)}")
    for name in sorted(tracked):
        if not name.endswith(".py") or not name.startswith((".trellis/scripts/", ".codex/hooks/")):
            continue
        tree = ast.parse((root / name).read_text(encoding="utf-8-sig"), filename=name)
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            module = node.module or ""
            if node.level and name.startswith(".trellis/scripts/common/"):
                dependency = ".trellis/scripts/common/" + module.replace(".", "/") + ".py"
            elif module == "common" or module.startswith("common."):
                dependency = ".trellis/scripts/" + module.replace(".", "/") + ".py"
                if module == "common":
                    dependency = ".trellis/scripts/common/__init__.py"
            else:
                continue
            if dependency not in tracked:
                errors.append(f"Untracked runtime dependency: {name} imports {dependency}")
    return errors


def unsigned_ohos_profile_errors(text):
    """Check the public JSON subset of JSON5 without exposing profile values."""
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate public profile key")
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError("Non-JSON public profile constant")

    try:
        document = json.loads(text, object_pairs_hook=unique_object,
                              parse_constant=reject_constant)
    except (TypeError, ValueError):
        return ["Public OHOS profile must be strict JSON with unique keys and standard constants"]
    if not isinstance(document, dict) or not isinstance(document.get("app"), dict):
        return ["Public OHOS profile requires an app object"]
    errors = []
    if document["app"].get("signingConfigs") != []:
        errors.append("Public OHOS app.signingConfigs must be an empty list")
    sensitive_fields = {
        "auth", "authentication", "authorization", "apikey", "accesskey", "accesskeyid",
        "cert", "certificate", "certpath", "certfile", "certificatepath", "certificatefile",
        "key", "keyalias", "keypath", "keyfile", "keydata", "storefile", "storepath",
        "keystore", "keystorepath", "keystorefile", "profile", "profilepath", "profilefile",
        "provisioningprofile", "provisioningprofilepath", "material", "signalg",
        "signing", "signingalgorithm", "signaturealgorithm", "token", "accesstoken",
        "refreshtoken", "idtoken",
    }
    material = re.compile(
        r"-----BEGIN [A-Z0-9 ]*(?:PRIVATE KEY|CERTIFICATE)-----|"
        r"\.(?:p12|pfx|jks|keystore|pem|key|cer|crt|p7b|p7c|mobileprovision|provision)(?:$|[\s?#])",
        re.IGNORECASE,
    )

    def visit(value, location=()):
        if isinstance(value, dict):
            for key, child in value.items():
                normalized = re.sub(r"[^a-z0-9]", "", key.casefold())
                if normalized == "signingconfig":
                    errors.append("Public OHOS profile must not contain signingConfig bindings")
                elif normalized == "signingconfigs":
                    if location != ("app",) or key != "signingConfigs" or child != []:
                        errors.append("Public OHOS signingConfigs is allowed only as empty app.signingConfigs")
                elif (normalized in sensitive_fields
                      or any(part in normalized for part in
                             ("password", "passwd", "passphrase", "credential", "secret", "privatekey",
                              "certificate", "keystore", "signing"))):
                    errors.append("Public OHOS profile must not contain credential or signing-material fields")
                if material.search(key):
                    errors.append("Public OHOS profile must not contain signing-material references or PEM data")
                visit(child, (*location, key))
        elif isinstance(value, list):
            for child in value:
                visit(child, location)
        elif isinstance(value, str) and material.search(value):
            errors.append("Public OHOS profile must not contain signing-material references or PEM data")

    visit(document)
    return list(dict.fromkeys(errors))


def committed_ohos_profile_errors():
    # Inspect the published candidate, never a developer's private working copy.
    return unsigned_ohos_profile_errors(git("show", "HEAD:ohos/build-profile.json5"))


def source_checks():
    tracked = tracked_paths()
    baseline_tasks = set(git("ls-tree", "-r", "--name-only", BASELINE,
                             "--", ".trellis/tasks").splitlines())
    manifest = json.loads((ROOT / ".trellis/portable-files.json").read_text(encoding="utf-8"))
    progress = json.loads((ROOT / ".trellis/project-progress.json").read_text(encoding="utf-8"))
    errors = portable_manifest_errors(manifest, tracked, baseline_tasks) + progress_errors(progress)
    if not baseline_tasks.issubset(tracked):
        errors.append("A baseline task file was removed")
    errors.extend(committed_ohos_profile_errors())
    forbidden = sorted(path for path in tracked if private_source_path(path))
    if forbidden:
        errors.append(f"Private/runtime/generated output entered the Git tree: {forbidden}")
    errors.extend(public_closure_errors(tracked))
    for name in PRIVATE_IGNORE_PROBES:
        result = subprocess.run(["git", "--no-optional-locks", "check-ignore", "--no-index", "-q", "--", name],
                                cwd=ROOT, check=False)
        if result.returncode != 0:
            errors.append(f"Private runtime path lost its ignore protection: {name}")
    if git("rev-parse", "HEAD", cwd=ROOT.parent / "qflistudio-core") != CORE_COMMIT:
        errors.append("Shared sibling differs from the pinned core revision")
    compiled = []
    for name in sorted(tracked):
        if name.endswith(".py") and (name.startswith(("tools/", "scripts/", ".trellis/scripts/",
                                                      ".codex/hooks/"))
                                    or name == "native/script/test_native.py"):
            compile((ROOT / name).read_text(encoding="utf-8-sig"), name, "exec")
            compiled.append(name)
    task_records = [name for name in tracked if name.startswith(".trellis/tasks/")
                    and name.endswith("/task.json")]
    for name in task_records:
        row = json.loads((ROOT / name).read_text(encoding="utf-8"))
        if not isinstance(row, dict) or not row.get("status"):
            errors.append(f"Invalid task metadata: {name}")
    write_json(REPORTS / "source-inventory.json", {
        "source_commit": git("rev-parse", "HEAD"), "baseline": BASELINE,
        "baseline_task_count": len(baseline_tasks), "task_records": task_records,
        "python_sources_compiled_without_bytecode": compiled,
        "portable_manifest": manifest, "progress_session_ids": [row.get("id") for row in progress["sessions"]],
        "errors": errors,
    })
    if errors:
        raise RuntimeError("Fresh-clone source gate failed:\n" + "\n".join(errors))


def helper_tests():
    tests = sorted(tracked_paths("tools"))
    tests = [name for name in tests if re.fullmatch(r"tools/test_ci_.*\.py", name)]
    required = {"tools/test_ci_app_build.py", "tools/test_ci_app_installers.py",
                "tools/test_ci_payloads.py", "tools/test_ci_source_checks.py",
                "tools/test_ci_portability.py"}
    if not required.issubset(tests):
        raise RuntimeError(f"Required CI regression modules missing: {sorted(required - set(tests))}")
    results = []
    for site in (True, False):
        mode = "normal" if site else "no-site"
        command = [sys.executable, "-B", *([] if site else ["-S"]), "-m", "unittest",
                   "discover", "-s", "tools", "-p", "test_ci_*.py", "-v"]
        output = run(command, f"python-helpers-{mode}.log")
        match = re.search(r"Ran (\d+) tests? in", output)
        if not match or int(match.group(1)) == 0:
            raise RuntimeError("Unittest discovery did not execute any CI helper tests")
        results.append({"mode": mode, "count": int(match.group(1)), "modules": tests})
    write_json(REPORTS / "python-helpers.json", results)


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def added_line_numbers(before, after):
    added = set()
    for operation, _, _, start, end in difflib.SequenceMatcher(
            a=before.splitlines(), b=after.splitlines(), autojunk=False).get_opcodes():
        if operation in ("replace", "insert"):
            added.update(range(start + 1, end + 1))
    return added


def chinese_failure_diagnostics(failures):
    """Render hard findings for the runner log: path, position, rule, message.

    Source text and the matched excerpt stay in the artifact so a public log
    line never republishes code. The lint rules themselves are untouched.
    """
    return [f"Chinese hard violation: {finding['path']}:{finding['line']}"
            f":{finding['col']} rule={finding['rule']} {finding['message']}"
            for finding in failures]


def chinese_checks():
    run([sys.executable, "-B", "scripts/ste-lint-zh.py", "--selftest"], "chinese-selftest.log")
    linter = load_module(ROOT / "scripts/ste-lint-zh.py", "quality_chinese_linter")
    baseline_names = set(git("ls-tree", "-r", "--name-only", BASELINE).splitlines())
    changed = set(git("diff", "--name-only", BASELINE, "HEAD", "--", "*.md").splitlines())
    changed.update(("docs/README.zh-CN.md", "docs/README.zh-TW.md"))
    changed.discard("README.md")
    records, failures = [], []
    for name in sorted(changed):
        path = ROOT / name
        if not path.is_file():
            continue
        after = path.read_text(encoding="utf-8-sig")
        if not CJK.search(after):
            continue
        before = (subprocess.check_output(
            ["git", "--no-optional-locks", "show", f"{BASELINE}:{name}"], cwd=ROOT,
        ).decode("utf-8-sig") if name in baseline_names else "")
        added = added_line_numbers(before, after)
        lines = after.splitlines()
        findings = linter.analyze(after, name, linter.Options())
        # The repository already contains historical Chinese prose and English
        # technical examples. Gate every added/changed Chinese line, retaining
        # the full findings and unchanged historical debt separately.
        fresh = [finding for finding in findings if finding.line in added
                 and CJK.search(lines[finding.line - 1])]
        hard = [finding for finding in fresh if finding.severity == linter.HARD]
        failures.extend(finding.as_dict() for finding in hard)
        records.append({"path": name, "changed_lines": sorted(added),
                        "findings": [finding.as_dict() for finding in findings],
                        "new_hard_violations": [finding.as_dict() for finding in hard]})
    write_json(REPORTS / "chinese-lint.json", {
        "scope": "all Chinese lines added/changed since the migration baseline; no rule disabled",
        "baseline_commit": BASELINE, "files": records, "failures": failures,
    })
    if failures:
        # The artifact is not downloadable on a developer machine, so the runner
        # log itself must name every hard violation. The lint policy is unchanged.
        lines = chinese_failure_diagnostics(failures)
        for line in lines:
            print(line, flush=True)
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as stream:
                stream.write("### New hard Chinese violations\n\n"
                             + "".join(f"- `{line}`\n" for line in lines))
        raise RuntimeError("Chinese lint found "
                           f"{len(failures)} new hard violations; see chinese-lint.json"
                           + "\n" + "\n".join(lines))


def prepare():
    platform = host_platform()
    lua, script, built_script = native_paths(platform)
    if not lua.is_file() or not built_script.is_file():
        raise RuntimeError("Native helper must build both real host runtimes before dependency resolution")
    shutil.copy2(built_script, script)
    if script.read_bytes() != built_script.read_bytes():
        raise RuntimeError("Default-loader Script copy differs from the actual compiled library")
    env = runtime_environment()
    if "GITHUB_ENV" in os.environ:
        with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as stream:
            for key in ("QFLI_LUA_LIBRARY", "QFLI_SCRIPT_LIBRARY", "LUA_CONTENT_FULL"):
                stream.write(f"{key}={env[key]}\n")
    run([sdk_binary("flutter"), "pub", "get"], "pub-get.log", env=env)
    write_json(REPORTS / "runtime-bindings.json", {
        "platform": platform,
        "libraries": [{"path": path.relative_to(ROOT).as_posix(), "bytes": path.stat().st_size,
                       "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                      for path in (lua, script)],
        "default_loader_paths_installed": True, "source_commit": git("rev-parse", "HEAD"),
    })


def analyze():
    run([sdk_binary("flutter"), "analyze", "--no-pub", "--fatal-infos", "--fatal-warnings"],
        "flutter-analyze.log", env=runtime_environment())


DEFAULT_SMOKE = """import 'dart:io';
import 'package:flutter_test/flutter_test.dart';
import 'package:path/path.dart' as p;
import 'package:qfli_lua/lua_toolchain.dart';
import 'package:qfli_lua/script_toolchain.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  test('default native constructors execute both real runtimes', () async {
    const lua = LuaToolchain();
    const script = ScriptToolchain();
    expect(lua.version(), 'Lua 5.4.8');
    expect(script.version(), 'QuickJS2026-06-04 / TypeScript5.9.3 transpileModule');
    final root = await Directory.systemTemp.createTemp('quality_default_runtime_');
    addTearDown(() => root.delete(recursive: true));
    final luaFile = File(p.join(root.path, 'main.lua'));
    await luaFile.writeAsString('print(6 * 7)');
    final luaResult = await lua.run(file: luaFile.path, projectDirectory: root.path);
    expect(luaResult.status, 0, reason: luaResult.error);
    expect(luaResult.output, '42\\n');
    expect(luaResult.error, isEmpty);
    final scriptFile = File(p.join(root.path, 'main.js'));
    await scriptFile.writeAsString('console.log(6 * 7)');
    final scriptResult = await script.run(file: scriptFile.path, projectDirectory: root.path);
    expect(scriptResult.status, 0, reason: scriptResult.error);
    expect(scriptResult.output, '42\\n');
    expect(scriptResult.error, isEmpty);
    expect(scriptResult.diagnostics, isEmpty);
  });
}
"""


def smoke():
    env = runtime_environment()
    run([sys.executable, "-B", "native/script/test_native.py", env["QFLI_SCRIPT_LIBRARY"]],
        "explicit-script-native-smoke.log", env=env)
    run([sdk_binary("dart"), "run", "tools/lua_stdin_smoke.dart", env["QFLI_LUA_LIBRARY"]],
        "explicit-lua-stdin-smoke.log", env=env)
    path = ROOT / "build/quality/default_runtime_smoke_test.dart"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(DEFAULT_SMOKE, encoding="utf-8")
    output = run([sdk_binary("flutter"), "test", "--no-pub", "--reporter=json", path],
                 "default-runtime-smoke.jsonl", env=env)
    summary = validate_dart_events(output, host_platform(),
                                   ("default native constructors execute both real runtimes",))
    write_json(REPORTS / "default-runtime-smoke.json", summary)


def discover_dart_tests():
    tests = sorted(name for name in tracked_paths("test") if name.endswith("_test.dart"))
    if len(tests) < 31:
        raise RuntimeError("Project test inventory lost one of the existing 31 Dart test files")
    browser = [name for name in tests if BROWSER_ANNOTATION.search(
        (ROOT / name).read_text(encoding="utf-8"))]
    vm = [name for name in tests if name not in browser]
    if "test/web_browser_test.dart" not in browser or len(vm) < 30:
        raise RuntimeError("Browser/VM mapping does not preserve the complete existing suite")
    return vm, browser


def validate_dart_events(output, platform, required, expected_files=()):
    tests, suites, completed = {}, {}, {}
    finished = False
    for line in output.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        kind = event.get("type")
        if kind == "suite":
            row = event["suite"]
            suites[row["id"]] = str(row.get("path", "")).replace("\\", "/")
        elif kind == "testStart":
            row = event["test"]
            tests[row["id"]] = row
        elif kind == "testDone":
            completed[event["testID"]] = event
        elif kind == "done":
            finished = event.get("success") is True
    if not finished or not tests or not completed:
        raise RuntimeError("Dart machine report has no successful complete test run")
    unfinished = sorted(identity for identity, row in tests.items()
                        if not row.get("hidden") and identity not in completed)
    if unfinished:
        raise RuntimeError(f"Dart visible tests started but did not complete: {unfinished}")
    skipped, passed = [], []
    for identity, result in completed.items():
        test = tests.get(identity, {})
        name = test.get("name", "")
        if test.get("hidden") or result.get("hidden"):
            continue
        if result.get("skipped"):
            skipped.append(name)
        elif result.get("result") == "success":
            passed.append(name)
        else:
            raise RuntimeError(f"Dart test did not pass: {name}")
    if not passed:
        raise RuntimeError("Dart machine report contains no visible passing tests")
    for name in required:
        if not any(item == name or item.endswith(" " + name) for item in passed):
            raise RuntimeError(f"Required test was skipped, unregistered or missing: {name}")
    allowed = {WINDOWS_REQUIRED[0]} if platform == "linux" else WINDOWS_ALLOWED_SKIPS
    unexpected = [name for name in skipped
                  if not any(name == item or name.endswith(" " + item) for item in allowed)]
    if unexpected:
        raise RuntimeError(f"Unexpected skipped tests: {unexpected}")
    for path in expected_files:
        normalized = path.replace("\\", "/").lower()
        if not any(value.lower().endswith("/" + normalized) or value.lower() == normalized
                   for value in suites.values()):
            raise RuntimeError(f"Test file did not register a suite: {path}")
    return {"passed_count": len(passed), "skipped_count": len(skipped),
            "skipped": skipped, "required_passed": list(required),
            "suites": sorted(suites.values()), "complete": True}


def vm_tests():
    env = runtime_environment()
    vm, browser = discover_dart_tests()
    platform = host_platform()
    required = MANDATORY_VM + (POSIX_REQUIRED if platform == "linux" else WINDOWS_REQUIRED)
    output = run([sdk_binary("flutter"), "test", "--no-pub", "--concurrency=1",
                  "--reporter=json", "--timeout=20m",
                  "--dart-define=SCRIPT_FULL_ACCEPTANCE=true",
                  "--dart-define=QFLI_LUA_TEST_LIBRARY=" + env["QFLI_LUA_LIBRARY"], *vm],
                 "dart-vm-tests.jsonl", env=env, timeout=3000)
    summary = validate_dart_events(output, platform, required, vm)
    summary.update({"vm_files": vm, "browser_files_run_separately": browser,
                    "LUA_CONTENT_FULL": env["LUA_CONTENT_FULL"],
                    "SCRIPT_FULL_ACCEPTANCE": True,
                    "native_backed_non_web_files": len([name for name in vm
                                                          if not name.startswith("test/web_")])})
    write_json(REPORTS / "dart-vm-summary.json", summary)


def browser_tests():
    if host_platform() != "linux":
        raise RuntimeError("Chrome tests use the Linux runner, not the fork's Windows test server")
    _, browser = discover_dart_tests()
    env = runtime_environment()
    run([sdk_binary("flutter"), "config", "--enable-web"], "flutter-web-config.log", env=env)
    run([sdk_binary("flutter"), "precache", "--web"], "flutter-web-precache.log", env=env)
    output = run([sdk_binary("flutter"), "test", "--no-pub", "--platform=chrome",
                  "--reporter=json", *browser], "dart-chrome-tests.jsonl", env=env)
    summary = validate_dart_events(output, "linux",
                                   ("real browser storage restores a newly mounted editor",), browser)
    summary["release_bundle_browser_acceptance"] = "not_run_source_tests_only"
    write_json(REPORTS / "dart-chrome-summary.json", summary)


def content_checks():
    env = runtime_environment()
    run([sdk_binary("dart"), "run", "tool/verify_lua_content.dart", "--quiet",
         "--json", REPORTS / "authored-lua-content.json",
         "--markdown", REPORTS / "authored-lua-content.md"],
        "authored-lua-content.log", env=env, timeout=1800)
    result = json.loads((REPORTS / "authored-lua-content.json").read_text(encoding="utf-8"))
    if result.get("failed") != 0 or result.get("pairFailures") or not result.get("executed"):
        raise RuntimeError("Authored Lua content verification was empty or did not pass")
    # This historical diagnostic deliberately records upstream authored-output
    # mismatches. It has no acceptance exit code; preserve its report as such.
    run([sdk_binary("dart"), "run", "tool/lua_content/audit_original_lua_content.dart",
         ROOT.parent / "qflistudio-core/assets/content", REPORTS / "historical-original-lua.md"],
        "historical-original-lua.log", env=env, timeout=1800)
    write_json(REPORTS / "content-scope.json", {
        "authored_lua": "full_exact_output_passed",
        "historical_original_core": "diagnostic_only_expected_differences_retained",
        "device_execution": "not_run", "expected_outputs_rewritten": False,
    })


def finish(status):
    REPORTS.mkdir(parents=True, exist_ok=True)
    evidence = []
    for path in sorted(REPORTS.rglob("*")):
        if path.is_file() and path.name != "quality-manifest.json":
            evidence.append({"path": path.relative_to(REPORTS).as_posix(),
                             "bytes": path.stat().st_size,
                             "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    write_json(REPORTS / "quality-manifest.json", {
        "source_commit": git("rev-parse", "HEAD"), "github_sha": os.environ.get("GITHUB_SHA"),
        "github_run_id": os.environ["GITHUB_RUN_ID"],
        "github_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "platform": os.environ.get("QFLI_PLATFORM", "source"), "job_status": status,
        "application_package": False, "device_tests": "not_run", "evidence": evidence,
    })
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as stream:
            stream.write(f"## Source quality: {os.environ.get('QFLI_PLATFORM', 'source')}\n\n"
                         f"Commit: `{git('rev-parse', 'HEAD')}`. Job: **{status}**. "
                         "Full logs and counts are in the quality artifact. "
                         "No store/device or release-bundle browser claim.\n")


def main():
    require_actions()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("source", "helpers", "chinese", "prepare", "analyze",
                                            "smoke", "vm", "browser", "content", "finish"))
    parser.add_argument("--job-status", choices=("success", "failure", "cancelled"), default="failure")
    args = parser.parse_args()
    actions = {"source": source_checks, "helpers": helper_tests, "chinese": chinese_checks,
               "prepare": prepare, "analyze": analyze, "smoke": smoke, "vm": vm_tests,
               "browser": browser_tests, "content": content_checks}
    try:
        if args.command == "finish":
            finish(args.job_status)
        else:
            actions[args.command]()
    except Exception:
        REPORTS.mkdir(parents=True, exist_ok=True)
        (REPORTS / f"{args.command}-failure.txt").write_text(traceback.format_exc(), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()

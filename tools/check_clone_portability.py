"""Check the named clean-clone contract on GitHub Actions, never a local checkout.

Runner entry points (Python 3.11+, standard library only):
    python -B tools/check_clone_portability.py
    python -B -S tools/check_clone_portability.py
The Actions checkout must place the pinned shared core at ../qflistudio-core.
This checker does not install dependencies, invoke builds or mutate task state.
"""
from __future__ import annotations

import ast
import importlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "2edc9b0417775374af2b60d3f22bc34c08bc5c47"
CORE_COMMIT = "8e031313ffc8d531c5a6b4d131f721f35da04c86"
EXTERNAL_CONTEXT = {
    "../qflistudio-core/lib/editor/terminal_pane.dart",
    "../qflistudio-core/lib/services/studio_profile.dart",
}
HOOKS = (
    ".codex/hooks/session-start.py",
    ".codex/hooks/inject-workflow-state.py",
    ".codex/hooks/inject-subagent-context.py",
)
TRELLIS_VERSION = "0.6.17"
USER_READMES = (
    "README.md",
    "docs/README.zh-CN.md",
    "docs/README.zh-TW.md",
)
DEVELOPMENT_DOC = "docs/development.md"
LEGACY_ROOT_READMES = ("README.zh-CN.md", "README.zh-TW.md")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def text(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def git(*args: str, cwd: Path = ROOT) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], check=True, capture_output=True,
        text=True, encoding="utf-8", env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
    ).stdout


def tracked_paths() -> set[str]:
    return set(filter(None, git("ls-files", "-z").split("\0")))


def check_named_inputs(manifest: dict, tracked: set[str]) -> dict[str, list[str]]:
    require(manifest.get("schemaVersion") == 1, "portable manifest schema must be 1")
    groups = manifest.get("groups")
    require(isinstance(groups, dict), "portable groups must be an object")
    for name in ("baselineTasks", "bootstrapTasks", "installerTasks", "migrationTasks",
                 "runtime", "specs", "skills", "platform"):
        paths = groups.get(name)
        require(isinstance(paths, list) and bool(paths), f"missing group: {name}")
        require(all(isinstance(p, str) and p for p in paths), f"bad paths: {name}")
        require(len(paths) == len(set(paths)), f"duplicate named path: {name}")
        for path in paths:
            parts = PurePosixPath(path).parts
            require(not PurePosixPath(path).is_absolute() and ".." not in parts,
                    f"nonportable named path: {path}")
            require(path in tracked and (ROOT / path).is_file(), f"unpublished input: {path}")
    require({".trellis/.version", ".trellis/.template-hashes.json"} <= set(groups["runtime"]),
            "portable runtime must name the approved Trellis version and template ledger")
    baseline = set(git("ls-tree", "-r", "--name-only", BASELINE, "--", ".trellis/tasks").splitlines())
    require(len(baseline) == 185 and set(groups["baselineTasks"]) == baseline,
            "baseline task inventory must match all 185 original paths")
    specs = {p for p in tracked if p.startswith(".trellis/spec/") and p.endswith(".md")}
    require(len(specs) >= 23 and set(groups["specs"]) == specs, "spec inventory drift")
    for group, prefix in (
        ("bootstrapTasks", ".trellis/tasks/00-bootstrap-guidelines/"),
        ("installerTasks", ".trellis/tasks/11-17-app-installer-packages/"),
        ("migrationTasks", ".trellis/tasks/11-26-github-cloud-migration/"),
    ):
        require(set(groups[group]) == {p for p in tracked if p.startswith(prefix)},
                f"refresh named {group} before publication")
    for path in tracked:
        require(not path.startswith((".trellis/workspace/", ".trellis/.runtime/")),
                f"private journal/runtime published: {path}")
        require(path not in (".trellis/.developer", ".trellis/.current-task",
                             ".tmp_bytecode_block.txt"), f"private state published: {path}")
    return groups


def trellis_metadata_errors(version_text: str, ledger: object) -> list[str]:
    """Validate the public version stamp and schema-2 hash ledger shape.

    Ledger hashes describe template files but do not prove those files belong
    to the portable clone. Some recorded templates remain intentionally local.
    """
    errors = []
    if version_text.strip() != TRELLIS_VERSION:
        errors.append("Trellis version stamp must match the approved release")
    if not isinstance(ledger, dict) or set(ledger) != {"__version", "hashes"}:
        return errors + ["Trellis template ledger must use schema 2"]
    if ledger.get("__version") != 2 or not isinstance(ledger.get("hashes"), dict):
        return errors + ["Trellis template ledger must use schema 2"]
    hashes = ledger["hashes"]
    if not hashes:
        errors.append("Trellis template ledger must contain entries")
    for path, digest in hashes.items():
        if not isinstance(path, str) or not path or "\\" in path:
            errors.append("Trellis template ledger contains a nonportable path")
            continue
        pure = PurePosixPath(path)
        if (not pure.parts or pure.is_absolute() or re.match(r"^[A-Za-z]:", path)
                or ".." in pure.parts or str(pure) != path):
            errors.append("Trellis template ledger contains a nonportable path")
        if (not isinstance(digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", digest) is None):
            errors.append("Trellis template ledger contains an invalid SHA-256 value")
    return errors


def check_trellis_metadata() -> None:
    version = text(".trellis/.version")
    ledger = json.loads(text(".trellis/.template-hashes.json"))
    errors = trellis_metadata_errors(version, ledger)
    require(not errors, "; ".join(errors))


def readme_layout_errors(tracked: set[str], documents: dict[str, str]) -> list[str]:
    errors = []
    required = {*USER_READMES, DEVELOPMENT_DOC}
    missing = required - tracked
    if missing:
        errors.append(f"User README/developer-document inventory is incomplete: {sorted(missing)}")
    if any(path in tracked for path in LEGACY_ROOT_READMES):
        errors.append("Chinese user READMEs must live under docs/")
    for path in USER_READMES:
        content = documents.get(path)
        if content is None:
            errors.append(f"User README content is missing: {path}")
            continue
        if "../qflistudio-core" in content or "../qfli_studio_core" in content:
            errors.append("User README must not require a developer sibling checkout")
        lines = content.splitlines()
        if not 40 <= len(lines) <= 100:
            errors.append("User README must contain 40 to 100 lines")
        if not lines:
            errors.append("User README is empty")
            continue
        match = re.search(r"\[[^]]+\]\(([^)]+)\)\s*$", lines[-1])
        if match is None:
            errors.append("User README must end with its developer documentation link")
            continue
        target = match.group(1)
        resolved = (PurePosixPath(path).parent / target)
        if (PurePosixPath(target).is_absolute() or ".." in resolved.parts
                or resolved.as_posix() != DEVELOPMENT_DOC):
            errors.append("User README developer link must resolve to docs/development.md")
    return errors


def check_readme_layout(tracked: set[str]) -> None:
    documents = {path: text(path) for path in USER_READMES if path in tracked}
    errors = readme_layout_errors(tracked, documents)
    require(not errors, "; ".join(errors))


def check_runtime(groups: dict[str, list[str]], tracked: set[str]) -> None:
    scripts = ROOT / ".trellis/scripts"
    runtime = set(groups["runtime"])
    # Follow every static common import, including lazy imports inside functions.
    sources = [p for p in runtime if p.endswith(".py")] + list(HOOKS)
    modules: set[str] = set()
    for path in sources:
        tree = ast.parse(text(path), filename=path)
        for node in ast.walk(tree):
            module = None
            if isinstance(node, ast.ImportFrom):
                if node.level and path.startswith(".trellis/scripts/common/"):
                    module = "common" + ("." + node.module if node.module else "")
                elif not node.level:
                    module = node.module
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "common" or alias.name.startswith("common."):
                        modules.add(alias.name)
            if module == "common" or (module and module.startswith("common.")):
                modules.add(module)
        if path.startswith(".trellis/scripts/common/"):
            modules.add("common" if path.endswith("/__init__.py") else "common." + Path(path).stem)
    for module in modules:
        relative = ".trellis/scripts/" + module.replace(".", "/")
        relative += "/__init__.py" if module == "common" else ".py"
        require(relative in runtime and relative in tracked, f"missing import dependency: {relative}")
    # Import definitions on the runner; no task command/main or lifecycle hook is called.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(scripts))
    for module in sorted(modules):
        importlib.import_module(module)
    loaded_hooks = {p: runpy.run_path(str(ROOT / p), run_name="portable_source_review") for p in HOOKS}
    require(loaded_hooks[HOOKS[2]]["PINNED_CORE_COMMIT"] == CORE_COMMIT,
            "subagent hook core pin drift")
    legacy = ROOT / ".trellis/tasks/10-09-terminal-polish/implement.jsonl"
    require(loaded_hooks[HOOKS[0]]["_has_curated_jsonl_entry"](legacy),
            "SessionStart must recognize legacy path entries")
    entries = loaded_hooks[HOOKS[2]]["read_jsonl_entries"](str(ROOT), str(legacy))
    require(len(entries) == 6 and EXTERNAL_CONTEXT <= {e["file"] for e in entries},
            "subagent materialization lost legacy path/core context")
    from common.task_context import curated_entry_count
    require(curated_entry_count(legacy) == 6, "runtime lost legacy curated entries")
    for hook_path in HOOKS:
        require(hook_path in tracked, f"unpublished hook: {hook_path}")
    context_tree = ast.parse(text(".trellis/scripts/common/task_context.py"))
    for name in ("_validate_jsonl", "cmd_list_context"):
        function = next(n for n in context_tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
        body = ast.get_source_segment(text(".trellis/scripts/common/task_context.py"), function) or ""
        require('data.get("file") or data.get("path")' in body,
                f"{name} must retain legacy path compatibility")
    for path in groups["skills"]:
        require(path in tracked, f"missing skill input: {path}")
    workflow = importlib.import_module("common.workflow_phase")
    require("Phase 1" in workflow.get_phase_index(), "workflow phase index unavailable")
    require(bool(workflow.get_step("2.1").strip()), "workflow execution step unavailable")


def check_context(tracked: set[str]) -> tuple[int, list[str]]:
    from common.task_context import _resolve_context_entry_path
    seen_external: set[str] = set()
    empty: list[str] = []
    count = 0
    for path in sorted(p for p in tracked if p.startswith(".trellis/tasks/") and p.endswith(".jsonl")):
        records = 0
        for number, line in enumerate(text(path).splitlines(), 1):
            if not line.strip():
                continue
            row = json.loads(line)
            require(isinstance(row, dict), f"{path}:{number}: expected object")
            require("_example" not in row, f"{path}:{number}: unresolved placeholder")
            value = row.get("file") or row.get("path")
            if not value:
                continue
            require(isinstance(value, str), f"{path}:{number}: path must be text")
            if row.get("file") and row.get("path"):
                require(row["file"] == row["path"], f"{path}:{number}: conflicting keys")
            records += 1
            require(not re.match(r"^(?:[A-Za-z]:|/|\\\\)", value), f"absolute context: {value}")
            if value in EXTERNAL_CONTEXT:
                require(path == ".trellis/tasks/10-09-terminal-polish/implement.jsonl",
                        f"unexpected external-context owner: {path}")
                target = (ROOT / value).resolve(strict=True)
                target.relative_to((ROOT.parent / "qflistudio-core").resolve(strict=True))
                require(target.is_file(), f"external core file missing: {value}")
                seen_external.add(value)
                continue
            require(".." not in PurePosixPath(value.replace("\\", "/")).parts,
                    f"unapproved external context: {value}")
            target = _resolve_context_entry_path(value, ROOT, (ROOT / path).parent)
            require(target is not None, f"invalid archived context: {value}")
            relative = target.resolve().relative_to(ROOT).as_posix()
            if row.get("type") == "directory":
                require(target.is_dir() and any(p.startswith(relative.rstrip("/") + "/") for p in tracked),
                        f"unpublished context directory: {value}")
            else:
                require(target.is_file() and relative in tracked, f"unpublished context: {value}")
        count += records
        if not records:
            empty.append(path)
    expected_empty = {
        ".trellis/tasks/10-08-ohpm-lock-repair/check.jsonl",
        ".trellis/tasks/10-08-ohpm-lock-repair/implement.jsonl",
    }
    require(set(empty) == expected_empty, "unexpected empty manifests; preserve/document legacy exceptions")
    require(seen_external == EXTERNAL_CONTEXT, "two pinned core context entries must remain explicit")
    return count, empty


def check_core_layout() -> None:
    core = ROOT.parent / "qflistudio-core"
    require(core.is_dir(), "Actions must checkout ../qflistudio-core")
    require(git("rev-parse", "HEAD", cwd=core).strip() == CORE_COMMIT, "core checkout pin drift")
    require((core / "vendor/re_editor/pubspec.yaml").is_file(), "pinned editor vendor input missing")
    for path in ("pubspec.yaml", "pubspec.lock"):
        data = text(path)
        require("../qflistudio-core" in data and "../qfli_studio_core" not in data,
                f"core declaration path drift: {path}")
        require("qfli_studio_core:" in data, f"Dart package identity changed: {path}")
    require("../qflistudio-core/vendor/re_editor" in text(DEVELOPMENT_DOC),
            "developer documentation must identify the pinned sibling editor")
    for path in ("tool/lua_content/audit_original_lua_content.dart", "tools/inspect_lua_hap.py",
                 "test/content_import_workflow_test.dart", "test/lua_catalog_audit_test.dart",
                 "test/script_acceptance_test.dart"):
        require("../qfli_studio_core" not in text(path), f"stale executable path: {path}")
    require(f'CORE_COMMIT = "{CORE_COMMIT}"' in text("tools/ci_app_build.py"),
            "application helper core pin drift")
    require(f'CORE_COMMIT = "{CORE_COMMIT}"' in text("tools/ci_source_checks.py"),
            "quality helper core pin drift")
    for workflow, expected_count in ((".github/workflows/apps.yml", 1),
                                     (".github/workflows/quality.yml", 2)):
        refs = re.findall(
            r"repository:\s*azurekiln2333/qflistudio-core\s+ref:\s*([^\s#]+)",
            text(workflow),
        )
        require(refs == [CORE_COMMIT] * expected_count,
                f"workflow core checkout pin drift: {workflow}")


def check_progress() -> None:
    progress = json.loads(text(".trellis/project-progress.json"))
    require(progress.get("schemaVersion") == 1, "project progress schema must be 1")
    sessions = progress.get("sessions", [])
    require([s.get("id") for s in sessions] == list(range(1, 8)), "all seven sessions required")
    for session in sessions:
        for key in ("date", "title", "sourceCommits", "evidence", "limits", "outstanding"):
            require(key in session, f"session {session.get('id')} missing {key}")
        for key in ("sourceCommits", "evidence", "limits", "outstanding"):
            require(isinstance(session[key], list), f"session {session['id']} {key} must be array")
        require(bool(session["evidence"]) and bool(session["limits"]), "evidence/limits cannot be empty")
    require(bool(progress.get("activeTasks")) and bool(progress.get("preservation")), "progress limitations missing")
    agents = text("AGENTS.md").split("<!-- TRELLIS:END -->", 1)[1]
    require("## Cloud-only execution policy" in agents, "cloud-only rule must be outside managed block")
    for word in ("builds", "tests", "lint", "dependency", "generation", "packaging", "artifact"):
        require(word in agents, f"cloud-only policy missing {word}")
    require("session_auto_commit: false" in text(".trellis/config.yaml"), "lifecycle auto-commit must stay off")


def main() -> int:
    require(os.environ.get("GITHUB_ACTIONS") == "true" and bool(os.environ.get("GITHUB_RUN_ID")),
            "Run this checker only in GitHub Actions")
    manifest = json.loads(text(".trellis/portable-files.json"))
    tracked = tracked_paths()
    groups = check_named_inputs(manifest, tracked)
    check_runtime(groups, tracked)
    count, empty = check_context(tracked)
    check_core_layout()
    check_trellis_metadata()
    check_readme_layout(tracked)
    check_progress()
    print(json.dumps({"schemaVersion": 1, "status": "passed", "coreCommit": CORE_COMMIT,
                      "baselineTaskFiles": 185, "contextEntries": count,
                      "preservedEmptyHistoricalManifests": empty,
                      "groups": {name: len(paths) for name, paths in groups.items()}}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError, SyntaxError, ImportError, subprocess.CalledProcessError) as error:
        print(f"clone portability failed: {error}", file=sys.stderr)
        raise SystemExit(1)

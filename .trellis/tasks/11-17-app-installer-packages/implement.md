# Implementation plan

> Superseded by `.trellis/tasks/11-26-github-cloud-migration/implement.md` for
> branch, workflow and validation execution. Keep these steps as historical
> installer intent. All checks run in GitHub Actions under the cloud-only rule.

## Order

1. Helper module and tests: `tools/ci_app_installers.py`, `tools/test_ci_app_installers.py`.
2. Integration: `tools/ci_app_build.py` and `tools/test_ci_app_build.py`.
3. Workflow: `.github/workflows/apps.yml`.
4. Documentation: `docs/APP_CI.zh-CN.md`.
5. Independent check of the whole change.
6. Commit on branch `ci/apps-installers`, verify the messages, push to `github`.
7. Observe the Actions run. Fix real failures and push again.
8. Record the run in the documentation and in `cloud-runs.md`.
9. Update `.trellis/spec/backend/application-ci.md`.

## Validation

```bash
python -m py_compile tools/ci_app_build.py tools/ci_app_installers.py \
  tools/test_ci_app_build.py tools/test_ci_app_installers.py
python -m unittest discover -s tools -p "test_ci_app_*.py" -v
python -S -m unittest discover -s tools -p "test_ci_app_*.py"
python scripts/ste-lint-zh.py docs/APP_CI.zh-CN.md
git diff --check
actionlint .github/workflows/apps.yml
```

Static checks do not establish a pass. Only the actual Actions run does.

## Review gates

- Before the commit: `git status --short` shows only the planned files.
  `ohos/build-profile.json5` and `.tmp_bytecode_block.txt` stay unstaged.
- Before the push: `git log --format=%B github/main..HEAD` contains no
  `Co-Authored-By`, `Claude`, `Anthropic` or `Generated with`.
- After the push: all eight jobs pass and the artifacts list the installers.

## Rollback points

- After step 4: revert the working tree files.
- After step 6: revert the commits on the branch. `main` is unchanged until the run passes.

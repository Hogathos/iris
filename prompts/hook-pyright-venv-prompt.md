# Hook fix prompt: pyright must use the repo venv

Model: Muse Spark 1.3. Effort: Medium.

## The defect

Commit `3b05438df` (bounded refactor) was blocked by `iris-check-lint`
(pyright failed) with 14 `reportMissingImports` errors, all of the form
`Import "PySide6.QtCore" could not be resolved` and `Import "shiboken6"
could not be resolved`, in `appmode/shell.py`. That is not a code error:
`shell.py` always imported PySide6, and characterisation test A11 proves
`import appmode.shell` works. The defect is in `hooks/iris-check-lint.py`.

The hook runs pyright in a temp copy of the index and passes
`--pythonpath sys.executable` (see the comment about VIRTUAL_ENV in the
hook). `sys.executable` is the Python running the hook, which comes from
the pre-commit wrapper's `PYTHON_EXE` — the system Python, not the repo
venv. PySide6 lives in the repo venv (`.venv314` on this machine), so
pyright cannot resolve it. The fix is to point pyright at the venv's
Python for `--pythonpath`, not at the hook's own Python.

## Task

1. **Test first.** Write a failing regression test in
   `tests/test_hooks.py`, in `TestLintHook`, proving the hook's pyright
   `--pythonpath` is the repo venv's Python when one exists under the
   repo root, not `sys.executable`. Suggested shape: a unit test for a
   new `_resolve_venv_python(repo_root)` helper — a fake venv dir in a
   temp dir returns that venv's Python; no venv dir returns
   `sys.executable`. Run the new test and watch it fail before any fix.
   Do not change any existing test method; add only the new test.
2. **Implement the fix in `hooks/iris-check-lint.py` only.**
   Add `_resolve_venv_python(repo_root)`: check the `VIRTUAL_ENV`
   environment variable first, then candidate venv dirs under the repo
   root in order (`.venv314`, `.venv`, `venv`), using the
   platform-appropriate Python path (`Scripts/python.exe` on Windows,
   `bin/python` on POSIX). Return the first candidate that exists and
   is a file; fall back to `sys.executable` when none exists. Use the
   resolved Python for pyright's `--pythonpath`. Keep the ruff
   invocations unchanged. Update the stale `--pythonpath` comment to
   say what the resolution does now.
3. **Verify.** Run `tests/test_hooks.py` — the new test and the whole
   file must pass. Run `ruff format` on created/changed files, then
   `ruff format --check` on them.
4. **Live check (the falsifying check).** In the real repo, stage a
   file that imports PySide6 (or use the already-committed
   `appmode/shell.py`) and run the hook script against it; confirm
   pyright resolves PySide6 with no `reportMissingImports` for it.
   If the check fails, the fix is wrong — do not report it done.
5. **Make the fix live.** Re-run `hooks/install.py` so the installed
   `.git/hooks` copy picks up the fixed script (install.py copies the
   scripts; the fix is not live until install is re-run). Verify the
   installed copy matches the repo copy.
6. **Report.** Write `prompts/hook-pyright-venv-report.md`: the test
   result, the fix, the live-check result, and anything left open.
   Record the model and effort actually run.

## Scope

Touch only `hooks/iris-check-lint.py`, `tests/test_hooks.py`, and the
report. No other files. Do not touch `hooks/install.py`, the pre-commit
wrapper, `pyrightconfig.json`, or any other hook.

## Stop

Write the report, then stop. Do not commit. Do not push. Charles
reviews first.

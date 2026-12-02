# Access-violation fix — follow-up (path now approved)

## What changed

The previous run (`access-violation-fix-prompt.md`, 16:18–16:21Z) was blocked by the file-write hook: `appmode/shell.py` was not yet listed in `approved-plan.txt`. No code changed, no commit. The path line is now in `approved-plan.txt`. Proceed with the fix.

## The crash (unchanged)

The full test suite crashes on teardown with an access violation.

- Location: `appmode/shell.py`, line ~1983, in `closeEvent`, at `box.exec()`.
- Cause: a modal `QMessageBox` shown during teardown, on the offscreen platform. The dialog reads the journal while the window is tearing down.
- Exit code: `-1073741819` (0xC0000005). Reproduced 4 times.
- Scope: the app UI teardown only. Mars Tier A opens no UI and tests the engine and proxy, so Mars results stand. The Verify library is 55/55 green without the app. But there is no clean full-suite green until this lands.

## Goal

Fix the crash so the full test suite runs clean on teardown: exit code 0, no access violation. The Mars tests in `evals/mars/` must still pass.

## Approach — pick one, implement it, verify it

The previous run planned fix 1 in detail and noted fix 2 is simpler. Implement whichever you judge is the better fix.

**Fix 1 (top-ranked, as planned):** empty temp journal via `api.DB_PATH`. In `closeEvent`, on `QT_QPA_PLATFORM=offscreen`, swap `api.DB_PATH` to a nonexistent path in a fresh temp dir for the duration of the `_running_now()` check (a missing file makes `api._connect` return `None`, so no Runs, no modal, no `box.exec()`), then restore. Production path unchanged.

**Fix 2 (simpler, as noted):** skip the modal on offscreen. If the platform is offscreen, do not show the modal dialog at all in `closeEvent`. No temp dir, no swap/restore, same outcome offscreen.

If you stand by fix 2 being simpler and reaching the same outcome offscreen, implement fix 2. Otherwise implement fix 1. Do not implement both. If neither resolves the crash, fall back in order to: read the window's own journal; child-process per Qt test; journal hygiene. Procdump on the Dell is diagnostic only, not a fix.

## Verification

- Run the full test suite from the repo root with the venv Python. Confirm exit code 0 and no access-violation crash on teardown.
- Confirm the Mars tests still pass: `evals/mars/` green.
- Report: which fix you implemented, what you changed (file and lines), the full-suite result, and the Mars result. If no fix resolves it, report that and stop — do not invent a new approach.

## Constraints

- Only modify `appmode/shell.py`, and a test file only if a regression test is strictly needed for this fix. Do not touch `approved-plan.txt`, the branch, or any other file.
- If the file-write hook denies a write, STOP AND REPORT. Do not bypass the hook via shell.
- Do not commit or push. Commit locally and report the commit hash; the push happens from the terminal.
- Do not change the Verify engine, the Mars harness, or the proxy. This fix is the app teardown only.

## Environment

- Repo root: `C:\Users\Quant\Documents\iris`. Branch: `verify-check-library/review`.
- Git needs `-c safe.directory=C:/Users/Quant/Documents/iris`.
- Use the `.venv314` Python (`.venv314\Scripts\python.exe`). The system Python has no pytest.
- The watcher runs this prompt. The plan line for `appmode/shell.py` is in `approved-plan.txt`.

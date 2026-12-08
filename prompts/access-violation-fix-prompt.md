# Access-violation fix — app teardown crash

## The crash

The full test suite crashes on teardown with an access violation.

- Location: `appmode/shell.py`, line 1998, in `closeEvent`, at `box.exec()`.
- Cause: a modal `QMessageBox` shown during teardown, on the offscreen platform. The dialog reads the journal while the window is tearing down.
- Exit code: `-1073741819` (0xC0000005). Reproduced 4 times.
- Scope: the app UI teardown only. Mars Tier A opens no UI and tests the engine and proxy, so Mars results stand. The Verify library is 55/55 green without the app. But there is no clean full-suite green until this lands.

## Goal

Fix the crash so the full test suite runs clean on teardown: exit code 0, no access violation. The Mars tests in `evals/mars/` must still pass.

## Approach — ranked fixes, in order

Before you start: if a simpler or sturdier fix exists than the ranked list below, name it once in your report, then implement the top-ranked fix unless the simpler fix is clearly strictly better and lower risk.

1. **Empty temp journal via `api.DB_PATH`.** The closeEvent dialog reads the journal. Give it an empty temp journal (via `api.DB_PATH`) so the modal has nothing to read and does not crash on offscreen teardown. This is the top fix. Try it first.
2. **Skip the modal on offscreen.** If the platform is offscreen, do not show the modal dialog at all in `closeEvent`.
3. **Read the window's own journal.** Have the dialog read the window's own journal instead of the shared one.
4. **Child-process per Qt test.** Run each Qt test in its own child process so a teardown crash in one does not take down the suite.
5. **Journal hygiene.** Clean up the journal state that the dialog trips over.
6. **Procdump on the Dell.** Diagnostic only, not a fix. Only if the above do not resolve it and you need a crash dump to diagnose further.

Implement fix 1 first. Verify it. Only move to the next ranked fix if the previous one does not resolve the crash. Do not implement several at once.

## Verification

- Run the full test suite from the repo root with the venv Python. Confirm exit code 0 and no access-violation crash on teardown.
- Confirm the Mars tests still pass: `evals/mars/` green.
- Report: which ranked fix you implemented, what you changed (file and lines), the full-suite result, and the Mars result. If no fix in the list resolves it, report that and stop — do not invent a new approach.

## Constraints

- Only modify `appmode/shell.py`, and a test file only if a regression test is strictly needed for this fix. Do not touch `approved-plan.txt`, the branch, or any other file.
- If the file-write hook denies a write, STOP AND REPORT. Do not bypass the hook via shell.
- Do not commit or push. Commit locally and report the commit hash; the push happens from the terminal.
- Do not change the Verify engine, the Mars harness, or the proxy. This fix is the app teardown only.

## Environment

- Repo root: `C:\Users\Quant\Documents\iris`. Branch: `verify-check-library/review`.
- Git needs `-c safe.directory=C:/Users/Quant/Documents/iris`.
- Use the `.venv314` Python (`.venv314\Scripts\python.exe`). The system Python has no pytest.
- The watcher runs this prompt. The plan lines for `appmode/shell.py` are in `approved-plan.txt`.

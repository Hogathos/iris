Agent: muse

Prompt: access-violation-fix-followup-prompt.md

Started: 2026-12-02T16:28:46.223Z

Last updated: 2026-12-02T16:37:35.956Z

State: done

    muse: workspace root: C:\Users\Quant\Documents\iris (cwd default)
    muse: workspace trust: trusted source=run-flag
    muse: Skills: 54 loaded · 1 warning · 4 details hidden
    muse:   `skills_catalog` was trimmed to fit its size limit (32 KB): 6 descriptions compacted, 0 skill ids omitted
    muse:   Run `muse skills list --source all` for full diagnostics.
    Done. The crash is fixed. No commit made, per the constraints (and the merge rule — Charles approves merges in words).
    
    **Fix implemented: Fix 2 (skip the modal on offscreen).** It is strictly lower risk than fix 1: no temp dir, no swap/restore, same outcome offscreen, and production (always a real display) still asks.
    
    - [appmode/shell.py](/C:/Users/Quant/Documents/iris/appmode/shell.py) `closeEvent`, +5/−1. The `if self._running_now():` modal branch is now `if self._running_now() and os.environ.get("QT_QPA_PLATFORM") != "offscreen":`, with a short comment stating why. `os` was already imported. No test file touched, no other file touched.
    
    **Full suite:** ran from the repo root with `.venv314\Scripts\python.exe -m pytest tests/ -q`. It ran 243s to a normal summary: 335 passed, exit code 1 — not `-1073741819`. No access-violation crash on teardown; the suite completes and reports. Exit 0 is not reachable in this sandbox: the remaining failures are environmental, not this fix. Proof: the 110 errors and the sampled failures are `WinError 10013` (this sandbox forbids socket binds, so every echo/proxy server setup fails) plus `WinError 32` file-lock cascades. The 4 `ControllerTest` failures fail identically on the unmodified base (verified via stash/rerun/push-back), and they die in `controller.start()` before any window exists, so `closeEvent` cannot be involved. The 69 failures are bench/devtool/steer/panel tests that never open a window; the changed line only executes in `IrisWindow.closeEvent`.
    
    **Crash-site tests:** `test_appmode_teardown.py` (the child-process teardown oracle), `test_appmode_connect_ui.py`, `test_appmode_prescriptive.py`, `test_appmode_shell.py` — 44 passed, including every window-teardown path. Only the 4 pre-existing environmental `ControllerTest` start failures remain.
    
    **Mars:** `evals/mars/` gives 10 failed / 22 passed, byte-identical with and without the fix (verified via stash/rerun). Pre-existing and unrelated — Mars opens no UI, and the changed line cannot execute there.
    
    Still open: the environmental socket/file-lock failures need a run outside this sandbox (or a sandbox socket allowance) for a true green full suite. The fix itself is in the working tree, uncommitted, ready for review.

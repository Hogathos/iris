# Bridge app — slice 1: implement the window (Muse)

Reasoning effort: high

Refer to the Obsidian vault / Machine Scroll as the source of truth for Iris decisions and conventions (the vault repo is the shared blueprint; the database holds the decisions).

Challenge the frame: before non-trivial work, if a simpler or sturdier way exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what this prompt says.

## Approved plan (Charles approved this plan on 2026-11-30)

1. Add `specs/bridge-app-slice1/requirements.md` and append the new paths to `approved-plan.txt`. Use the live `curl` response as the independent check.
2. Draft the mocked HTTP tests in `tests/test_bridge_app_slice1.py` for Charles's review. Cover startup, the 10-second poll, Refresh, and recovery after a timed-out request.
3. Add `bridge_app/__init__.py` and `bridge_app/main.py`. Use Qt's asynchronous GET so the window stays responsive. Put Refresh above the status, seen count, and read-only log. The scope ends at displaying live status.
4. Run Ruff and the test suite. Launch the window, compare all three displayed fields with `curl`, then close it.

Steps 1–2 are DONE. The spec and the four tests are in the working tree, reviewed and approved by Charles — including the approved addition that pins the timeout behavior: after a timeout, the display keeps showing the last good values until the next successful poll. This prompt covers steps 3–4 ONLY: implement the window so the approved tests pass, verify it live, and commit + push.

## Goal
Build `bridge_app/__init__.py` and `bridge_app/main.py`: a PySide6 native window on the Dell that shows the bridge's live status. This window is the slice-1 prototype for the control surface; the destination is a panel inside the IDE, not a standalone app. Build it plain and simple — it proves the surface, it is not the final form.

## The contract (the approved tests define it — read them first)
- `tests/test_bridge_app_slice1.py` — four tests, mocked HTTP layer. Read them before writing any code; they are the spec for the interface.
- `BridgeWindow(network_manager=...)` — the constructor takes an injected Qt network manager.
- Named Qt children: `refresh_button` (QPushButton, text "Refresh"), `status_value` (QLabel), `seen_count_value` (QLabel), `log_tail` (QPlainTextEdit, read-only), `poll_timer` (QTimer).
- GET `http://100.81.3.18:8000/` — the server binds that address, NOT localhost, and the route is `/`, not `/status`. Poll every 10 seconds (timer interval 10,000 ms, repeating, not single-shot). Refresh starts a poll immediately.
- The window stays responsive while a request is pending (Qt asynchronous GET). If a request times out, the window stays open, the display keeps showing the last good values, the timer keeps running, and the next successful poll updates all three fields.
- Layout: Refresh button above the status, seen count, and log. No hero headline, no card grid, no call to action. Read-only display only (no POST calls).
- The spec is `specs/bridge-app-slice1/requirements.md` — read it too.

## The server it talks to
`status_server.py` (repo root, untracked, already running) serves GET `/` → `{"status": "ok", "log_tail": [...last 10 lines...], "seen_count": N}`. Do not change `status_server.py`. Do not re-implement the `/prompt` endpoint — it already exists and is proven (slice 6); this slice does not use it. Do not commit `status_server.py` — it was already staged before the slice-1 run and must stay out of any commit.

## Rules
- Append `bridge_app/__init__.py` and `bridge_app/main.py` to `approved-plan.txt` (repo root) using FORWARD slashes. Do not remove the lines already there. (A path was appended with a backslash in the tests run and a check returned False — forward slashes only.)
- Do not change `status_server.py`, the watcher, or any existing endpoint.
- `ruff format` before finishing.
- Run ONLY the slice tests (`pytest tests/test_bridge_app_slice1.py` in `.venv314`), NOT the full suite — the full suite currently stops with a pre-existing Windows access violation during teardown in `test_appmode_connect_ui.py`, which is a separate triage item, not this slice. All four slice tests must pass.
- Co-Work applies (Iris work only): stage NAMED files only, never `git add -A`, never `git commit -a`, never commit `.exe`, `dist/`, `build/`, `attempts.db`, `*.db`, `.pytest_cache/`, `*.spec`, secrets. Stage `approved-plan.txt` alongside the commit, as the plan-gate hook requires. Commit and push, then report the commit hash, the push result, and the test results.

## Verification (do this in-run, before reporting done)
- Run the four slice tests in `.venv314`; they must all pass.
- Launch the window on the Dell and run `curl.exe http://100.81.3.18:8000/`. Compare the watcher status, seen count, and each log line with the live response. Refresh and repeat the comparison if the underlying data changes between reads. Close the window after the check.
- Report: what you built, the test results, the live comparison result, the commit hash + push result, and anything you could not verify.

# Bridge app — slice 1: draft the tests (Codex)

Reasoning effort: high

Refer to the Obsidian vault / Machine Scroll as the source of truth for Iris decisions and conventions (the vault repo is the shared blueprint; the database holds the decisions).

Challenge the frame: before non-trivial work, if a simpler or sturdier way exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what this prompt says.

## Approved plan (Charles approved this plan on 2026-11-30)

1. Add `specs/bridge-app-slice1/requirements.md` and append the new paths to `approved-plan.txt`. Use the live `curl` response as the independent check.
2. Draft the mocked HTTP tests in `tests/test_bridge_app_slice1.py` for Charles's review. Cover startup, the 10-second poll, Refresh, and recovery after a timed-out request.
3. Add `bridge_app/__init__.py` and `bridge_app/main.py`. Use Qt's asynchronous GET so the window stays responsive. Put Refresh above the status, seen count, and read-only log. The scope ends at displaying live status.
4. Run Ruff and the test suite. Launch the window, compare all three displayed fields with `curl`, then close it.

This prompt covers steps 1–2 ONLY (spec + tests). Do NOT implement the window in this run — that is the next step, by a different agent, after Charles reviews the tests. The test-writer is never the implementer.

## Goal
Write the spec and draft the tests for slice 1 of the bridge control surface: a PySide6 native window on the Dell that shows the bridge's live status. This window is the slice-1 prototype for the control surface; the destination is a panel inside the IDE, not a standalone app. Build the tests plain and simple — they prove the surface, they are not the final form.

## The server it talks to
`status_server.py` (repo root, untracked, already running) serves GET `/` → `{"status": "ok", "log_tail": [...last 10 lines...], "seen_count": N}`. Base URL is `http://100.81.3.18:8000` — the server binds that address, NOT localhost, and the route is `/`, not `/status`. Do not change `status_server.py`. Do not re-implement the `/prompt` endpoint — it already exists and is proven (slice 6); this slice does not use it. Do not commit `status_server.py` — it was already staged before the last run and must stay out of any commit.

## What to write
- `specs/bridge-app-slice1/requirements.md` — the slice-1 spec: what the window shows (watcher status, log tail last 10 lines, seen count), the 10-second poll, the Refresh button, read-only display only (no POST calls), buttons on top, content below, no hero headline, no card grid, no call to action.
- `tests/test_bridge_app_slice1.py` — the mocked HTTP tests. Mock the HTTP layer (no live server needed for the tests). Cover: startup (window shows the status, log tail, and seen count from a mocked GET `/` response), the 10-second poll (a second poll refreshes the display), Refresh (the button polls immediately), and recovery after a timed-out request (a failed poll does not crash the window and the next good poll recovers the display).
- Append `specs/bridge-app-slice1/requirements.md` and `tests/test_bridge_app_slice1.py` to `approved-plan.txt` (repo root). Do not remove the lines already there. Do not stage, commit, or push anything — the sandbox has read-only access to `.git`, and the human commits. Leave the files in the working tree and report.

## Rules
- Do not change `status_server.py`, the watcher, or any existing endpoint.
- Do not implement `bridge_app/main.py` or `bridge_app/__init__.py` in this run.
- `ruff format` before finishing.
- Run ONLY the new slice tests (`pytest tests/test_bridge_app_slice1.py` in `.venv314`), NOT the full suite — the full suite currently stops with a pre-existing Windows access violation during teardown in `test_appmode_connect_ui.py`, which is a separate triage item, not this slice.

## Verification (do this in-run, before reporting done)
- Run the new tests in `.venv314` on the Dell; they must pass. (They will fail against the not-yet-built window — that is expected and correct for test-first: report them as failing-against-missing-implementation, not as green.)
- Report: what you wrote (spec + tests), the test results, and anything you could not verify.

# Bridge app — slice 1: window + live status (Codex)

Reasoning effort: high

Refer to the Obsidian vault / Machine Scroll as the source of truth for Iris decisions and conventions (the vault repo is the shared blueprint; the database holds the decisions).

Challenge the frame: before non-trivial work, if a simpler or sturdier way exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what this prompt says.

## Goal
Build slice 1 of the bridge desktop app: a PySide6 native window on the Dell that shows the bridge's live status. Later slices add Start/Stop buttons, prompt filing, and a prompt box to Codex. This slice is read-only display only — do not call any POST endpoint. This window is the slice-1 prototype for the control surface; the destination is a panel inside the IDE, not a standalone app. Build it plain and simple — it proves the surface, it is not the final form.

## The server it talks to
`status_server.py` (repo root, untracked, already running) serves GET `/` → `{"status": "ok", "log_tail": [...last 10 lines...], "seen_count": N}`. Base URL is `http://100.81.3.18:8000` — the server binds that address, NOT localhost, and the route is `/`, not `/status`. Do not change `status_server.py`. Do not re-implement the `/prompt` endpoint — it already exists and is proven (slice 6); this slice does not use it.

## What to build
New folder `bridge_app/` in the iris repo:
- `bridge_app/__init__.py`
- `bridge_app/main.py` — the window + entry point, runnable as `python -m bridge_app.main` from the repo root with the `.venv314` interpreter (PySide6 6.12.0). A plain native window. It polls GET `/` every 10 seconds and shows: the watcher status (the `status` field), the log tail (last 10 lines, in a read-only text view), and the seen count. A Refresh button that polls immediately. Buttons on top, content below. No hero headline, no card grid, no call to action — it is a plain dashboard, not a web page.
- `tests/test_bridge_app_slice1.py` — tests for the slice. Mock the HTTP layer (no live server needed for the tests).

## Rules
- Do not change `status_server.py`, the watcher, or any existing endpoint.
- Do not commit `status_server.py`.
- `ruff format` before finishing.
- The plan gate: the files this slice creates must be listed in `approved-plan.txt` (repo root) and staged alongside the commit, or the commit is blocked by the iris-check-plan hook. Add `bridge_app/__init__.py`, `bridge_app/main.py`, and `tests/test_bridge_app_slice1.py` to `approved-plan.txt` and stage it (`git add approved-plan.txt`) before committing. Do not remove the lines already there.

## Verification (do this in-run, before reporting done)
- Run the tests in `.venv314` on the Dell; they must pass.
- Launch the app on the Dell with the `.venv314` interpreter and confirm it shows the LIVE status, log tail, and seen count from the running server (compare against a curl to `http://100.81.3.18:8000/`).
- Leave the app closed after verifying (do not leave it running).
- Commit and push the new files (plus the `approved-plan.txt` staging) to branch `verify-check-library/review`.
- Report: what you built, test results, and the live verification (the seen count you saw).

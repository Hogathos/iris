# Bridge app — slice 1: one-line test addition (Codex)

Reasoning effort: high

Refer to the Obsidian vault / Machine Scroll as the source of truth for Iris decisions and conventions (the vault repo is the shared blueprint; the database holds the decisions).

Challenge the frame: before non-trivial work, if a simpler or sturdier way exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what this prompt says.

## Approved change (Charles approved this on 2026-11-30)

The slice-1 tests are approved with one addition. In `tests/test_bridge_app_slice1.py`, in `test_next_poll_recovers_after_a_timeout`, immediately after `network.replies[1].time_out()`, add:

```python
assert_display(widget, FIRST_STATUS)
```

This pins the behavior the spec implies but the test did not assert: after a timeout, the display keeps showing the last good values until the next successful poll. Nothing else in the test file changes.

Also update the timeout criterion in `specs/bridge-app-slice1/requirements.md` to state it explicitly: after a request times out, the display keeps showing the last good values, and the next successful poll updates all three fields.

## Scope
- This prompt covers the one-line test addition and the one-sentence spec clarification ONLY. Do NOT implement the window (`bridge_app/main.py`, `bridge_app/__init__.py`) in this run — that is the next step, by a different agent.
- Do not change `status_server.py`, the watcher, or any existing endpoint. Do not commit `status_server.py`.
- Do not stage, commit, or push anything — the sandbox has read-only access to `.git`, and the human commits. Leave the files in the working tree and report.

## Rules
- `ruff format` before finishing.
- Run ONLY the slice tests (`pytest tests/test_bridge_app_slice1.py` in `.venv314`), NOT the full suite — the full suite currently stops with a pre-existing Windows access violation during teardown in `test_appmode_connect_ui.py`, which is a separate triage item, not this slice. Expect the four tests to error with `ModuleNotFoundError: No module named 'bridge_app'` — that is still the correct test-first result, since the window does not exist yet.

## Verification (do this in-run, before reporting done)
- Run the slice tests in `.venv314`; confirm all four collect and error only with `ModuleNotFoundError` (no other failure).
- Report: the exact change made, the test results, and anything you could not verify.

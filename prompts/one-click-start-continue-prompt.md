# One-click start — continue prompt for Muse Code (Dell)

Continue the one-click start script from where the first run stopped. The first run (Dec 3, 2026, status in `prompts/one-click-start-status.md`) drafted `tools/one-click-start.ps1` but was blocked by the repo hook: the files were not listed in `approved-plan.txt`. Do not repeat that. Check the plan first, then write the script.

## Approved-plan lines — check before you start

The two lines below must be in `approved-plan.txt` before you write anything. Read `approved-plan.txt` first. If either line is missing, STOP and report that the plan lines are missing. Do not draft the script and do not work around the hook.

```
tools/one-click-start.ps1
prompts/one-click-start-status.md
```

Charles adds these lines himself. Your job starts after they are in.

## What to build

A PowerShell script, `tools/one-click-start.ps1`, that brings the bridge to a known-good state in one run. Four steps, in order:

1. **Stop the stuck watcher pythonw.** Find the pythonw process running the watcher script (`bridge_watcher.py`) and stop only that process.
2. **Start the IrisBridgeWatcher scheduled task.** `Start-ScheduledTask -TaskName IrisBridgeWatcher`.
3. **Start the status server if it is not running.** Check whether anything is listening on port 8000 first. Start the server only if nothing is listening.
4. **Open the bridge panel.** Launch the PySide6 bridge app (`bridge_app/main.py`, slice 1). If it is already open, do not open a second copy.

## The safety rule — read this first

Step 1 must target the watcher pythonw and nothing else. Identify it by its command line: the pythonw process whose command line contains the watcher script path (`bridge_watcher.py`). Stop only processes that match.

**Never** stop pythonw by name alone (`Stop-Process -Name pythonw` or equivalent). That kills every pythonw on the machine, including processes that are not the watcher. The intent is to clear a wedged watcher so a fresh one can start, not to stop any given pythonw process. If no pythonw is running the watcher script, skip step 1 — there is nothing to stop.

## Current state (from the first run's report)

The watcher looks wedged: its log (`C:\Users\Quant\Desktop\iris-bridge\bridge_watcher.log`) is stale since Dec 2 ~1pm, one pythonw (PID 23296) is running, and nothing is listening on port 8000. The venv (`.venv314`) has PySide6, so the panel step is covered. The script's job is to fix exactly this state.

## Constraints

- PowerShell 5.1 compatible. Charles runs Windows Terminal + PowerShell 5.1. No PowerShell 7-only syntax.
- Idempotent: safe to run twice in a row. A second run must not error, must not kill a healthy watcher, must not start a second server or a second panel.
- The script reports what it did: which steps ran, which were skipped and why.
- Do not hard-code paths that only exist on one machine. Resolve the repo/bridge paths from the script's own location where possible; the live bridge copy is `C:\Users\Quant\Desktop\iris-bridge\` and the repo tree is `C:\Users\Quant\Documents\iris`.
- Co-Work safeguards, always: stage named files only, never `git add -A`, never `git commit -a`, never commit .exe, dist/, build/, *.db, .pytest_cache/, *.spec, secrets.

## Acceptance criteria

After running the script:
- The IrisBridgeWatcher task is running (a fresh watcher pythonw, command line showing `bridge_watcher.py`).
- The status server responds on port 8000.
- The bridge panel is open (one copy).
- A second run immediately after changes nothing and reports the steps as already-done/skipped.

## Verification

Verify by running it live on the Dell: run the script, confirm the three end states above, run it a second time and confirm it is a no-op. Report the verification: what you ran, what each step did, and the end state you confirmed. If any step cannot be verified live, say which one and why — do not claim it.

## Report back

In `prompts/one-click-start-status.md`: files changed, commit hash, push result, the verification you ran and its result, and what is still open. Then stop.

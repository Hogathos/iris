# Watcher: Muse runs use Ember 1.1 while free

Charles, Dec 11, 2026: use Ember because it's free. Muse Ember 1.1 is free
in Muse Code through Dec 15, 2026, 11:59 PM Pacific, model id
`muse-ember-1.1`. The watcher currently passes no model flag for Muse runs,
so Muse Code uses its configured default. Fix that.

## Change

In `tools/bridge_watcher.py`, `run_muse`: add `--model muse-ember-1.1` to
the `muse exec` command. Nothing else changes: routing, seen-list, status
files, approval flags, working directory all stay as they are.

Before editing, probe: `muse exec --help` must list `--model`. If it does
not, stop and report the help output. Do not guess another flag.

Check `approved-plan.txt` first. If `tools/bridge_watcher.py` is not listed,
stop and report that exact fact; Charles adds paths himself, agents never
approve themselves.

## Test

Existing watcher tests must pass. Add or update one test asserting the
run_muse command contains `--model` and `muse-ember-1.1`. Use the Iris venv
interpreter:

    C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest tests/ -k watcher

Report exact output. Do not edit unrelated tests.

## Deploy to the live copy

The running watcher is `C:\Users\Quant\Desktop\iris-bridge\bridge_watcher.py`
via the IrisBridgeWatcher scheduled task. After tests pass and the change is
committed on this branch, copy the updated `tools/bridge_watcher.py` over
the live copy and restart the scheduled task so the next Muse prompt runs
Ember. Report each step's result. If the copy or restart fails, report the
exact error; do not kill processes by hand.

Note for the report: after Dec 15, 2026 this flag points at a paid model
($0.07/$0.35 per million tokens). Flag that in your report so it gets
revisited; do not build date logic into the watcher.

## Commit rules

Stage named files only. Never `git add -A` or `git commit -a`. Never commit
.exe, dist/, build/, *.db, .pytest_cache/, PyInstaller .spec files, or
secrets. Report commit hash and test results.

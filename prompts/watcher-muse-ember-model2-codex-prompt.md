# Watcher Ember model — approved, implement and deploy

Charles approved the regression test edit on Dec 11, 2026. He has also
granted Muse Code and Codex read/write permissions on commits, pushes, and
merges for most things: do the work end to end and report after with
receipts. No further approval stops in this run.

Continue from prompts/watcher-muse-ember-model-status.md:

1. Update the one assertion in tests/test_bridge_watcher.py exactly as
   proposed: run_muse passes original arguments followed by
   `--model muse-ember-1.1`.
2. Add `--model muse-ember-1.1` to the muse exec command in
   tools/bridge_watcher.py run_muse. Nothing else changes.
3. Run watcher tests with the Iris venv interpreter:
   C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest tests/ -k watcher
   The two baseline setup errors (WinError 5 on the pytest temp dir) are
   pre-existing; use a workspace basetemp if needed and say so. Report
   exact output.
4. Commit named files only, push this branch.
5. Copy tools/bridge_watcher.py over the live copy at
   C:\Users\Quant\Desktop\iris-bridge\bridge_watcher.py and restart the
   IrisBridgeWatcher scheduled task. Report each result. If copy or restart
   fails, report the exact error; do not kill processes by hand.

Never git add -A or commit -a. Never commit .exe, dist/, build/, *.db,
.pytest_cache/, PyInstaller .spec files, or secrets.

Report: test output, commit hash, push result, deploy result. Reminder for
the record: revisit the flag before Dec 15, 2026 11:59 PM Pacific, when
Ember stops being free.

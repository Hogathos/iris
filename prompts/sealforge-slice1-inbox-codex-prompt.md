# Sealforge Slice 1 — local inbox + GUI wiring

Charles approved the local inbox route on Dec 11, 2026 ("inbox works").
send_prompt is implemented and committed (bc4c1d3, 7/7 tests). This run
closes the seam Codex correctly flagged: the existing watcher polls GitHub
branches in Iris and has no local inbox.

Design decision, made by SAM, Charles approved the route: Sealforge gets
its own small inbox watcher inside the Sealforge folder. Do not modify the
Iris repo or the existing bridge watcher. Sealforge stands alone.

Work in `C:\Users\Quant\Documents\Sealforge`. Read
`specs/bridge-send-approve-canary/requirements.md` and `plan.md` first.
The spec wins over this prompt if they disagree; report the disagreement.

## Interpreter — read this first

Use this exact interpreter for every Python command in this run:

    C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe

Never bare `python`. This run is unattended; there is no terminal to adjust.

## Step 0 — probe (stop if this fails)

    C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest --version

If pytest is missing or the interpreter does not exist, stop and report the
exact error. Do not install anything. Do not fall back to another interpreter.

## Step 1 — inbox watcher: bridge_app/inbox.py (new file)

Interface comment first, then implementation. Behavior:

- Poll an injected inbox directory for prompt files written by send_prompt.
- The journal (JSON lines: prompt_id, prompt, approved_at, command array)
  is the source of truth for what to run. A prompt file with no journal
  entry is not executed; report it in status as orphaned.
- For each journal entry not yet executed: run its command array as a
  subprocess, no shell, capture exit code and last lines of output.
- Write one status record per prompt_id (JSON lines, append-only):
  prompt_id, started_at, finished_at, exit_code, output tail.
- Seen-list keyed by prompt_id, persisted beside the journal, so a watcher
  restart never re-executes a finished prompt. No auto-retry: a failed
  command stays failed in status until a human sends again.
- One poll pass is a function taking injected directories and a clock, so
  tests run it directly without sleeping. A thin loop wrapper polls on an
  interval for real use.

Write tests/test_bridge_inbox.py first, run them failing, then implement.
Test behaviors, minimum:
1. Empty inbox: poll executes nothing, writes no status.
2. Journal entry with a fake command (the venv python printing a marker):
   poll executes it once, status record shows exit 0 and the marker.
3. Second poll: nothing re-executes, no duplicate status.
4. Orphan prompt file, no journal entry: not executed, status says orphaned.
5. Failing command: status records the nonzero exit, no retry on next poll.

## Step 2 — wire bridge_app/main.py

Per spec and plan: Approve button, Send, run-table row. One Approve (L5),
one Send writing through send_prompt into the inbox directory, gate exactly
what is sent, autonomy level visible, one run-table row and one journal
entry per Send, Refresh reads status records and updates sent time and
status. Watcher down or no status yet: row shows "sent, no report",
nothing auto-retries.

GUI colors (Charles, Dec 11, 2026): purple and dark blue, black. Black
base, dark blue panels, purple accents. Windowed app, no console pop-ups.

Diff cap: total change at or under ~300 lines across inbox.py, main.py,
and the new test. If it pushes past the cap, stop and report instead of
growing the slice.

## Step 3 — verify

    C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest tests/

Full suite green: prototype, send, and inbox tests. Report exact output.
Do not edit existing tests to make them pass. If a test fails for a reason
outside this run's files, stop and report.

## Out of scope

Spec non-goals: Pull, chat panel, editor, gates UI beyond Approve, test
running, Verify surface, shell assembly, model picker, agent switch,
Co-Work, worktables, Monitoring Station, Iris hosting, debugger, indexing,
inline completion, installer. No auto-retry. No ACP spike. No live Muse
Code canary in this run — that waits for the Dec 16, 2026 usage reset.
Do not modify the Iris repo or the existing bridge watcher.

## Commit rules

Stage named files only. Never `git add -A` or `git commit -a`. Never commit
.exe, dist/, build/, *.db, .pytest_cache/, PyInstaller .spec files, or
secrets. Commit in the Sealforge repo. Report commit hash and test results.
No remote exists for Sealforge yet; do not create one.

## Report

Probe result, files changed with line counts, full pytest output, commit
hash, and anything that disagreed with the spec.

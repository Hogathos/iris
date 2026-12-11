# Sealforge Slice 1 — implementation

Charles approved the test on Dec 11, 2026. Implement Slice 1.

Work in `C:\Users\Quant\Documents\Sealforge`. Do not modify or delete
anything in the Iris repo. Read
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

## Step 1 — implement bridge_app/send.py

Implement `send_prompt` to satisfy `tests/test_bridge_send.py` exactly as
written. Do not edit the test. Keep the interface comment at the top of
send.py; update it only if the implementation proves a line wrong, and
report any such change.

Behavior, from the approved test:
- No approval: no prompt file, no journal entry.
- Approval: exactly one prompt file, exact approved text, UTF-8, in the
  injected directory; exactly one journal entry (JSON, one object per line)
  recording prompt_id, prompt, approved_at ISO format, command as array.
- Second approved send: unique prompt_id even at the same approval
  timestamp, appends, never overwrites the first file or entry.
- Return the prompt_id. send.py writes files and journal only; it does not
  execute commands or own run status. The watcher owns execution.

## Step 2 — wire bridge_app/main.py

Per spec and plan: Approve button, Send, run-table row. One Approve (L5),
one Send to the watcher path, gate exactly what is sent, autonomy level
visible, one run-table row and one journal entry per Send, Refresh updates
sent time and status. Watcher down: row shows "sent, no report", nothing
auto-retries.

GUI colors (Charles, Dec 11, 2026): purple and dark blue, black. Black
base, dark blue panels, purple accents. Windowed app, no console pop-ups.

Diff cap: total change at or under ~300 lines. If the run table pushes past
the cap, stop and report instead of growing the slice; the run table splits
into Slice 1b by Charles's earlier rule.

## Step 3 — verify

    C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest tests/

Full suite green: prototype test and send tests. Report exact output.
Do not edit any test to make it pass. If a test fails for a reason outside
send.py/main.py, stop and report.

## Out of scope

Spec non-goals: Pull, chat panel, editor, gates UI beyond Approve, test
running, Verify surface, shell assembly, model picker, agent switch,
Co-Work, worktables, Monitoring Station, Iris hosting, debugger, indexing,
inline completion, installer. No auto-retry. No ACP spike. No live Muse
Code canary in this run — that waits for the Dec 16, 2026 usage reset.

## Commit rules

Stage named files only. Never `git add -A` or `git commit -a`. Never commit
.exe, dist/, build/, *.db, .pytest_cache/, PyInstaller .spec files, or
secrets. Report commit hash and test results. No remote exists for
Sealforge yet; do not create one.

## Report

Probe result, files changed with line counts, full pytest output, commit
hash, and anything that disagreed with the spec.

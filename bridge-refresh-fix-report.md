# Bridge refresh fix report

Branch: `bridge-refresh-fix`
Prompt: `prompts/bridge-refresh-fix-prompt.md`
Model: Muse Spark 1.3, effort Medium (Main implemented directly; the watcher run was blocked by the plan gate, see below)

## What was wrong

The panel looked stale during a run. The watcher wrote nothing to the log file until the run finished, so the panel showed the last old lines while a run was in progress. There was no started line.

## What changed

- `tools/bridge_watcher.py`
  - New helper `_log_started`: writes one started line, `"<now> branch=<branch> file=<name> agent=<agent> started"`. No `exit=` in it.
  - `run_once` calls `_log_started` right after the prompt downloads and before the runner is called. This covers both agents (muse and codex) because the call sits before the agent dispatch.
  - No change to `bridge_app/main.py` or `status_server.py`. No change to the completion-line format. No change to the seen-marking order.

- `tests/test_bridge_watcher.py`
  - New test `test_started_line_is_written_before_the_runner_runs`, next to `test_launch_log_names_each_agent_and_its_result`. A fake runner reads the log file while it runs and saves what it saw. The test asserts the started line for that file is already present. It failed before the fix (the log file did not exist yet when the runner started) and passes after.

## Test results

- New test: fails before the fix, passes after.
- `test_launch_log_names_each_agent_and_its_result`: passes unchanged (the started line has no `exit=`, so the completion-line filter is unaffected).
- Full `tests/test_bridge_watcher.py` in the VM: 95 passed, 1 error. The error is `test_union_keeps_order_without_repeats`, which needs the Hypothesis library — not installed in the VM. Pre-existing environment gap, unrelated to this change. It should pass on the Dell where Hypothesis is installed.

## Watcher run note

The watcher ran this prompt at 2026-12-09T16:40:49Z (exit=0) but Muse was blocked: the plan gate denied every file write because `approved-plan.txt` on this branch listed only `graphify-out/`, `hooks/hooks/`, and `.muse/hooks/`. Muse wrote the blocked status and proposed the plan (the three paths above). The fix was then implemented directly in Main, test-first, with the test reviewed by Charles before implementation. No commit by Muse. Charles reviews first.

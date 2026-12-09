# Bridge watcher run-started log line (refresh fix)

## Model and effort

Model: Muse Spark 1.3. Effort: Medium.

## The bug

The Bridge panel log looks stale while a run is in progress. Refresh does not fix it.

Root cause, verified by reading the code: the watcher writes the launch log
line only AFTER the run finishes. `log_launch` takes the exit code and is
called after the runner returns (tools/bridge_watcher.py, in the poll loop).
During a long run, nothing is written to the log file, so the panel shows the
last pre-run line (usually a skip) and looks frozen.

The panel and the server are not the cause. The server reads the log file
fresh on every GET (status_server.py `do_GET` opens and reads the file each
time). The panel does not cache (no cache is installed on its
QNetworkAccessManager). Refresh fetches fresh data. The file has nothing new
in it. Fix the watcher, not the panel or the server.

## The fix

Write a "started" log line when the watcher launches the agent, before it
blocks waiting for the run to finish. Keep the completion line (`log_launch`
with the exit code) after the run. The started line must be in the log file
before the run completes, so the panel shows the run is in progress.

Format: same plain-words shape as the completion line, but mark it started
instead of giving an exit code. Example:
`<now> branch=<branch> file=<name> agent=<agent> started`
Do not put `exit=` in the started line. The existing test
`test_launch_log_names_each_agent_and_its_result` filters lines on ` exit=`,
and it must keep passing unchanged.

## Test first

Write a failing test first in `tests/test_bridge_watcher.py`, near
`test_launch_log_names_each_agent_and_its_result`. The test must prove the
started line is written at launch, before the run completes. Suggested shape:
use a fake runner that records the log file contents while it is still
running (or that blocks until the test checks the log), and assert the started
line for that file is already present. The test must fail before the fix and
pass after it. Do not change the existing launch-log test. Charles reviews the
test as part of the change.

## Implementation

Only in `tools/bridge_watcher.py`: add the started-line write at launch.
Do not change `bridge_app/main.py` or `status_server.py`. Do not change the
completion log line format. Do not change the seen-marking order (mark seen
before logging still holds: a lost log line is noise, a double run is a broken
promise).

## Checks

Run `tests/test_bridge_watcher.py`. Run `ruff format` on changed files, then
`ruff format --check` on the staged content. The full suite stays green apart
from already-known environmental failures; any new failure is yours to fix or
report as a blocker.

## Report

Write `prompts/bridge-refresh-fix-report.md`. Record the model and effort
actually run, the test that failed before and passed after, the files changed,
and what the panel now shows during a run. Then stop. Do not commit. Do not
push. Charles reviews first.

## Touch only

`tools/bridge_watcher.py`, `tests/test_bridge_watcher.py`, and the report.

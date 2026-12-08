Agent: muse

Prompt: one-click-start-prompt.md (continue run)

Started: 2026-12-03 (continue run, plan lines now present)

Last updated: 2026-12-03

State: done, with limits (see Verification)

Plan gate: PASS. approved-plan.txt contains both required lines
(tools/one-click-start.ps1, prompts/one-click-start-status.md).
Checked before writing anything.

Files changed:
- tools/one-click-start.ps1 (new, ~340 lines)
- prompts/one-click-start-status.md (this file)

What the script does (four steps, in order, PS 5.1 only):
1. Stop the stuck watcher pythonw. Matches by command line
   (pythonw whose command line contains bridge_watcher.py) and stops
   by PID only. Never stops pythonw by name. A match is stopped only
   when it is BOTH older than WatcherFreshMinutes (default 10) AND its
   log (bridge_watcher.log in the bridge copy) is staler than
   WatcherLogFreshMinutes (default 60). A young process or a fresh log
   means healthy, so the step skips. No match means skip.
2. Start the IrisBridgeWatcher scheduled task. Skips when the task is
   already Running and step 1 stopped nothing. When step 1 did stop a
   process and the task still shows Running, ends the old instance
   first, then starts fresh. Reports when the task is missing.
3. Start the status server only when port 8000 is quiet. Probes both
   127.0.0.1 and 100.81.3.18 (status_server.py binds 100.81.3.18, so a
   loopback probe alone can miss it). Starts
   status_server.py with the venv pythonw and waits up to 10 s for
   the port to answer.
4. Open the bridge panel only when it is not open. Matches any
   pythonw/python process whose command line contains bridge_app and
   main.py. Starts bridge_app/main.py with the venv pythonw.
Each step reports RAN or SKIPPED with why. Any FAILED step sets exit 1.

Design decision (2026-12-03): step 1 uses process age AND log
freshness, not age alone. Rejected: kill every matching pythonw, and
kill by age alone. Why: the watcher main loop only appends to the log
on runs, pushes, and errors (tools/bridge_watcher.py main/run_once),
so a quiet healthy watcher writes nothing per poll, and a healthy
watcher process is long-lived. Either signal alone misfires. A
restart is harmless either way: the seen-list on disk means the
watcher never runs a prompt twice, even across a restart.

State finding: the first run called the watcher wedged (log stale
since Dec 2, PID 23296, port 8000 quiet). That diagnosis no longer
holds for the watcher. The live log tail now ends 2026-12-03T08:22:18Z
(branch=verify-check-library/review file=one-click-start-prompt.md
agent=muse exit=0, then pushed to origin). Last write 03:27 EST today.
The watcher is demonstrably active. Port 8000 stays quiet on both
127.0.0.1 and 100.81.3.18 (probed live, both CLOSED), so the status
server step is the one that will act.

Verification:
- PSParser tokenize: SyntaxErrors=0.
- PS7-only scan (??, ?., ternary): no hits. No Write-Host. The only
  "Stop-Process -Name" hit is the safety comment that forbids it.
- Live probes: port 8000 CLOSED on 127.0.0.1 and 100.81.3.18.
  Watcher log fresh (see State finding above).
- NOT verified live: the script run itself, the task state, the panel
  state, and the second-run no-op. Reason: this session runs
  sandboxed. The sandbox denies process and scheduler reads
  (Get-CimInstance: access denied; schtasks/tasklist: denied), and an
  unsandboxed run needs human approval, which is disabled in this
  session. So the script was not executed here. Do not treat the
  static checks as a run.
- To verify: Charles runs, in Windows Terminal (5.1) from the repo
  root: powershell -NoProfile -ExecutionPolicy Bypass -File
  tools/one-click-start.ps1 ; then twice, and checks the three end
  states (fresh watcher pythonw, port 8000 answers, one panel copy).

Commit: d10f884 (Add one-click start script for the bridge, local on
verify-check-library/review, 2 files, +419 -29)
Push: BLOCKED from this session. git push origin
verify-check-library/review fails here with schannel
AcquireCredentialsHandle failed (SEC_E_NO_CREDENTIALS, exit 128).
The sandbox user cannot reach the Windows credential store. Charles:
run that push from a normal terminal.

Still open:
- Live run of the script, twice, by Charles (see command above).
- Task and panel end states unconfirmed from here.
- Full pytest suite result: 335 passed, 69 failed, 110 errors in
  248 s. Every failure traces to socket bind denial in this sandbox
  (176 x WinError 10013 PermissionError on listen, plus 3
  AssertionError in test_appmode_shell ControllerTest where
  controller.start() cannot bind). The change touches no Python code,
  so these are environmental, not regressions. Suite is NOT green
  here. CI must confirm the exact commit.
- Push d10f884 plus the status update from a normal terminal.

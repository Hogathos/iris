# Background watcher setup — Task Scheduler + pythonw (preparation only, no switchover)

## Challenge the frame (once, up front)

I considered having this run stop the foreground watcher and enable the task in
the same run — rejected, because stopping the watcher mid-run means this prompt
is never marked seen, and the new background watcher would re-run this prompt
on its next poll. Preparation and switchover stay separate.

## Approved plan (Charles, Nov 30, 2026)

1. Check the Dell: which `python` runs the watcher today, where `GITHUB_TOKEN`
   comes from (session-only or user/machine-level env), and the sleep/hibernate
   settings.
2. Write the launcher `.bat` in `C:\Users\Quant\Desktop\iris-bridge\` — it cds
   to that folder and runs `pythonw.exe bridge_watcher.py` (no console window).
3. Create the scheduled task `IrisBridgeWatcher`: trigger on logon of user
   Quant, run the `.bat` hidden, single-instance policy (do not start a new
   instance if one is already running), restart on failure. Create it DISABLED.
4. Verify the task and the `.bat` WITHOUT launching a second watcher instance
   (a second live watcher would double-run prompts). Verification is:
   `schtasks /query /tn IrisBridgeWatcher /v`, the `.bat` contents read back,
   and the python path confirmed — no live launch.
5. Report back. Do NOT stop the foreground watcher. Do NOT enable or start
   the task. The switchover is a separate step after this report.

## Context

- The watcher is `tools/bridge_watcher.py`, run from
  `C:\Users\Quant\Desktop\iris-bridge\`. It polls GitHub every 120s and runs
  prompt files from the iris repo. State/log paths are absolute in the live
  config (`bridge_watcher_seen.json`, `bridge_watcher.log`).
- Exactly ONE watcher instance, ever. The log file is the only visibility once
  the terminal is gone.
- The vault / Machine Scroll is the source of truth for Iris decisions.

## Constraints

- Co-Work safeguards: stage named files only, never `git add -A` / `git commit -a`,
  never commit `.exe`, `dist/`, `build/`, `*.db`, `.pytest_cache/`, `*.spec`,
  secrets. Report commit hash + push result + test results.
- The `.bat` lives outside the repo (the iris-bridge folder) — no repo commit
  for it unless the plan says so.
- Do NOT edit `bridge_watcher_seen.json` or `bridge_watcher_config.json`
  while the watcher runs. Do NOT edit `approved-plan.txt` — a human updates
  the plan.
- Do NOT launch a second watcher instance. Do NOT stop the foreground watcher.
- Reasoning effort: high.

## Report format

- What was checked: the python path, the `GITHUB_TOKEN` source, the sleep
  settings.
- What was created: the `.bat` contents, the task definition as shown by
  `schtasks /query`.
- Verification results.
- Anything that needs Charles's decision before the switchover.

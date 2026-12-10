# Watcher Codex sandbox — finish and verify (follow-up)

Model: Muse (the watcher's Muse path). One-shot, finish work that is
already in the tree. Be thorough: read the whole prompt, verify the
change, run the checks, report the results. Own-use tool, not a
product — prefer working code over process. If a simpler or sturdier
way to do something in here exists, say so once in your report, then
do what this prompt says. Do not nag it again.

## Context

A previous Muse run on this branch implemented the sandbox widening
and was interrupted before verification. The change is committed on
this branch — check `git log` and `git status` to confirm what is in
the tree before you touch anything. Do NOT re-implement the mechanism
from scratch; finish and verify what is there.

The mechanism, as implemented: `build_codex_command` in
`tools/bridge_watcher.py` keeps `--sandbox workspace-write` and adds
`--add-dir '<home>'`, where home comes from `_codex_writable_home()`
(`os.path.expanduser("~")`, fallback `C:\Users\Quant`). Tests in
`tests/test_bridge_watcher.py` cover the new command shape and the
quoting of a home path containing an apostrophe, and assert
`danger-full-access` is absent. That matches the user's decision:
implementers may work across the whole laptop except system files
(`C:\Windows`, `C:\Program Files`, `C:\Program Files (x86)` and
anything under them are outside the home tree and stay unwritable).

## Finish it

1. Read the current `build_codex_command`, `_codex_writable_home`,
   `_powershell_literal`, and the Codex-command tests. Confirm the
   mechanism is what is described above. If anything in it is wrong
   (a wrong flag, a quoting hole, a home path that does not resolve),
   fix it — tests first, then the fix.
2. Run the FULL watcher test suite, not just the Codex-command
   tests, and get it green. Report the exact command and the result.
3. Check the real Codex CLI on this Dell first — `codex --help`,
   `codex exec --help`, installed version — rather than assuming
   flag names. Confirm `--add-dir` exists and behaves as assumed
   (an extra writable root under `workspace-write`). Report the
   version and the exact help lines you relied on.
4. Update `specs/bridge-watcher/requirements.md` to match the new
   command. That file was not touched by the first run.
5. If possible, verify with a live scratch-file write outside the
   repo: a Codex run that writes a scratch file under the home tree
   (for example under Documents) and confirms it landed. Delete the
   scratch file afterwards. If the sandbox still confines the run to
   the repo, report that plainly — do not pretend a prompt
   instruction is enforcement.
6. Do NOT change the Muse path. Do NOT restart the watcher mid-run:
   the running watcher uses its loaded copy, so the new sandbox
   takes effect only when the watcher restarts.

## Files

- Change only `tools/bridge_watcher.py`, its tests, and
  `specs/bridge-watcher/requirements.md`.
- Do not commit anything yourself; do not touch git.

## Report

Write the report as `prompts/watcher-codex-sandbox-finish-report.md`
AND print the full report text to stdout at the end, so it is
captured in the run status. The report must contain: the exact new
Codex command, the Codex version and help lines, the full test-suite
result, what the live scratch-write test showed, the spec update,
and the deployment note (watcher restart needed for the new sandbox
to take effect).

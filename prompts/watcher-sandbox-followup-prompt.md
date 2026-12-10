# Watcher sandbox follow-up: finish the verification

Model: Muse. (No effort flag on the Muse path.)

## Context

The Codex sandbox widening is implemented and committed on branch watcher/codex-sandbox-scope (commit 2909414e): tools/bridge_watcher.py build_codex_command now emits --sandbox workspace-write --add-dir '<home>' --ephemeral -m gpt-6.2-sol -, with tests asserting danger-full-access is absent. The Codex-command tests pass (4 passed). The original prompt was re-run after a watcher restart and finished exit 0 (done 2026-12-10T16:24:12Z), but it left four items unfinished. An earlier finish prompt ran and was killed mid-flight by a watcher restart (exit 1); do not confuse that failure with a failure of the change itself.

Do NOT reimplement the mechanism. Confirm the committed state first, then finish the items below.

Challenge the frame once, up front: if a simpler or sturdier way to finish these four items exists than the steps below, say so in one line ("Are you sure you want X? Y is simpler because Z"), then do the steps as written.

## 1. Probe outcome

Read .iris-sandbox-probe-prompt.md in the repo root. It describes the live Codex probe: a scratch write outside the repo, to prove the new --add-dir sandbox lets Codex write outside the repo.

- Check whether the probe finished and what its outcome was: look for the scratch file it was to write, and check whether a codex.exe process is still running.
- If the probe is still running: do NOT kill it, do NOT interfere with it. Report it as still running and leave probe cleanup for a later run.
- If it finished: record the outcome exactly — what was written, where, and whether the write outside the repo succeeded.
- Clean up probe files (including .iris-sandbox-probe-prompt.md) only if the probe is finished.

## 2. Tests

- Review the uncommitted changes in tests/test_bridge_watcher.py with git diff.
- Run the FULL watcher test suite and report the result (passed/failed counts, and any failures verbatim).
- Do NOT commit anything. Report the exact files the human should commit.

## 3. Spec

- Update specs/bridge-watcher/requirements.md with the new sandbox behavior: --sandbox workspace-write plus --add-dir for the user's home folder (whole laptop minus system files), and the tests asserting danger-full-access is absent.
- The previous run reported that a stale plan hook blocked the spec text. Include the exact spec text that was blocked.
- If any hook blocks the spec update again: do NOT silently skip it. Report the exact hook message and the exact spec text that was blocked, so the human can fix the hook.

## 4. Ignore check

- Verify how .claude/, .envrc, .gemini, .mcp.json are currently ignored (git check-ignore -v each). If they are not in the repo's committed .gitignore, add them to it.
- Editing .gitignore during this run does not block this run: the watcher only checks for uncommitted changes when switching branches, and this run is on the already-checked-out branch. Do NOT commit .gitignore — report it for the human to commit.

## 5. Report

Write the report to prompts/watcher-codex-sandbox-report.md and print it to stdout:

- The exact Codex command now emitted by build_codex_command.
- Codex version and the relevant help lines for --sandbox and --add-dir (check the real CLI, do not assume flags).
- Full suite result.
- Probe outcome (or "still running").
- Spec update, or the blocked text plus the exact hook message.
- .gitignore state for the four config files.
- The exact list of files for the human to commit.

## Constraints

- Do not reimplement the mechanism.
- Do not restart the watcher mid-run.
- Do not change the Muse path.
- Do not commit anything. The human commits.
- If anything in this prompt contradicts the committed state, report the contradiction and stop on that item instead of guessing.

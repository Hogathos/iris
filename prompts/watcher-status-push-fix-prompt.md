# Watcher status-push fix — prompt for Muse

Run as Muse (Muse Code). Reasoning effort: high.

Before you start, if a simpler or sturdier way to fix this exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what the plan says.

Refer to the Obsidian vault / Machine Scroll as the source of truth for the bridge/watcher design (local clone `C:\Users\Quant\Documents\obsidian-vault-repo`, `Iris/iris-implementation-database.md`). The watcher code in `tools/bridge_watcher.py` is the authority for this fix.

## The bug (already diagnosed, verify it yourself)

The watcher's `_RunStatus._commit()` in `tools/bridge_watcher.py` runs `git commit --only` with hooks enabled (the code comment says "Leave the hooks enabled"). The `iris-check-plan` pre-commit hook rejects any staged file not listed in `approved-plan.txt`. A run report (`prompts/*-status.md`) is never in the plan, so every status snapshot commit fails with `CalledProcessError` (stderr is swallowed to DEVNULL, so the log never says why). The post-run `git push` then pushes nothing new — an empty push. Evidence: log lines `status snapshot failed (CalledProcessError)` every poll; after the access-violation triage run finished (exit 0, seen 87) the branch head was still the prompt commit and `prompts/access-violation-triage-status.md` was absent from the repo.

## The fix

In `tools/bridge_watcher.py`, `_RunStatus._commit`, add `--no-verify` to the `git commit` invocation — the status commit only. Do not change the hook. Do not add `--no-verify` anywhere else. Do not change how agent runs commit (agents do not commit in this run).

## Plan

1. Read `_RunStatus._commit` in `tools/bridge_watcher.py` and the existing tests in `tests/test_bridge_watcher.py`.
2. Make the one-line fix.
3. Run the watcher tests in `.venv314` (`C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest tests/test_bridge_watcher.py`). If the suite has a natural place for a test that pins the `--no-verify` flag on the status commit, add it; if adding one would balloon the change, record why and skip it.
4. Do not commit anything. Leave the fix in the working tree.
5. Write the plan text into `approved-plan.txt` at repo root, replacing the triage plan exactly. The plan text is: `Watcher status-push fix: in tools/bridge_watcher.py, _RunStatus._commit, add --no-verify to the git commit invocation (status commit only). Run tests/test_bridge_watcher.py in .venv314. Do not commit. Write findings + Dell deployment steps to prompts/watcher-status-push-fix-status.md.`
6. Write findings to `prompts/watcher-status-push-fix-status.md`, including the exact Dell deployment steps: copy the fixed `tools/bridge_watcher.py` to the live watcher copy (verify the live copy's actual path first — expected `C:\Users\Quant\Desktop\iris-bridge\`, confirm the filename before writing the step), then restart the watcher. Do NOT restart the watcher yourself — it is your parent process; the restart is a Charles step, record it as such.
7. Verify the fix by reasoning and by the tests, not by restarting the watcher or by pushing anything.

## Rules

- Fix only. No other Iris source, test, or product-config changes.
- Do not commit anything.
- Do not pin a commit.

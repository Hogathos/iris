# Watcher status-push fix — apply

Agent: muse. Reasoning effort: high.

Challenge the frame, once, up front: if a simpler or sturdier way to fix this exists, say so before doing the work — then do what this prompt asks.

Source of truth: the Obsidian vault / Machine Scroll. Refer to it as the source of truth for Iris design and decisions.

## Context

The previous run of this fix (watcher-status-push-fix-prompt.md, 2026-12-01) was blocked on the plan gate: the edit guard denied the one-line edit to tools/bridge_watcher.py because that file was not listed in approved-plan.txt, and denied the agent writing approved-plan.txt itself ("A human must update the plan"). Nothing was changed. The human (Charles) has now updated approved-plan.txt himself — it holds exactly this plan text:

`Watcher status-push fix: in tools/bridge_watcher.py, _RunStatus._commit, add --no-verify to the git commit invocation (status commit only). Run tests/test_bridge_watcher.py in .venv314. Do not commit. Write findings + Dell deployment steps to prompts/watcher-status-push-fix-status.md.`

The diagnosis was verified in code by the previous run: _RunStatus._commit (tools/bridge_watcher.py:629) runs `git commit --only` with no --no-verify and stderr to DEVNULL; .git/hooks/iris-check-plan.py blocks any staged file missing from approved-plan.txt, so every status commit fails and the post-run push ships nothing new. Baseline on the unmodified tree: pytest tests/test_bridge_watcher.py in .venv314 → 98 passed, 6 subtests passed. Live Dell copy confirmed at C:\Users\Quant\Desktop\iris-bridge\bridge_watcher.py.

## Task

1. In tools/bridge_watcher.py, _RunStatus._commit, add --no-verify to the git commit invocation (status commit only). Do not change the hook. Do not add --no-verify anywhere else.
2. Run tests/test_bridge_watcher.py in .venv314. Add a small pinning test for the flag only if there is a natural place for it.
3. Update prompts/watcher-status-push-fix-status.md with the apply-run findings + exact Dell deployment steps (commit the fix, copy tools/bridge_watcher.py to C:\Users\Quant\Desktop\iris-bridge\, restart the watcher).
4. Do NOT commit. Do NOT push. Do NOT restart the watcher (it is the agent's parent process — restart is a Charles step).

Note: this run's own status snapshot will still fail — the running watcher is the old Desktop copy. That is expected; the fix takes effect only after Charles deploys it and restarts the watcher. Do not treat the snapshot failure as a failure of the fix.

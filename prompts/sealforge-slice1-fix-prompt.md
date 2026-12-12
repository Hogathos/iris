# Sealforge Slice 1 review fixes

Model: Muse Ember 1.1 (muse-ember-1.1), free window through Dec 15, 2026.
Effort: medium. Review report: prompts/sealforge-slice1-review-status.md on sealforge/slice1. Verdict fix-first, five required fixes. Implement all five. No redesign.

Environment: Windows. Iris repo C:\Users\Quant\Documents\iris, branch sealforge/slice1. Sealforge repo C:\Users\Quant\Documents\Sealforge (separate git repo, no remote). Interpreter C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe, pytest 9.2.0. Windows temp may deny access; use --basetemp under Sealforge or a writable temp and -p no:cacheprovider. Permission-denied pytest cache dirs in Iris are known; do not touch them.

Autonomy: report-after. Commit and push named files only. Never git add -A, never git commit -a, never commit .exe, dist/, build/, *.db, .pytest_cache/, *.spec, secrets, __pycache__. Report commit hashes, push results, test results in the status file.

Fixes, in order:

1. Commit the untracked tests in Sealforge: tests/test_bridge_send.py and tests/test_bridge_app_slice1.py. A clean checkout must collect all 11 tests. If either test fails on a clean run, fix the test or the code, whichever is wrong, and say which.
2. Amend specs/bridge-send-approve-canary/requirements.md and plan.md in Sealforge to name the local inbox route and bridge_app/inbox.py. Mark the old watcher-path text superseded with date Dec 11, 2026. Commit the specs. Restate the line cap honestly: whole slice 362 tracked lines; cap is per-run ~300, not whole-slice. Charles approved this restatement Dec 11, 2026 by ordering the fixes.
3. Add Sealforge .gitignore: __pycache__/, .pytest_cache/, .sealforge-test-*/, *.pyc. Decide bridge_app/__init__.py: it imports BridgeWindow and pulls PySide6 into every bridge_app import. Delete it and keep the namespace package unless a test proves it is needed; state the decision in the status file. Commit .gitignore.
4. Assert status strings in tests/test_bridge_inbox.py: "report pulled" for exit 0 case, "failed" for exit 7 case. Keep the shared parametrized test function.
5. Crash-after-claim rule: record a failed status on interrupt. In bridge_app/inbox.py, faults after the claim write and before the status write must produce a failed status row instead of a permanent silent "sent, no report". Keep the permanent claim and no-auto-retry rule. Add a test that proves it: simulate a fault after claim, assert a failed row exists and a second poll does not re-run. Also guard the status append so one failure does not kill watch() or skip later prompts in the same poll; test if practical, else state why not.

Out of scope: live Muse Code canary (separate step), schema-home refactor for suffix/keys (deferred), panel running state, orphan panel rows. Do not touch Iris code outside prompts/ status. Do not touch the existing Bridge watcher.

Checks that can fail:
- Clean-checkout test collection in Sealforge shows 11 tests, all pass. Paste the pytest output.
- Tamper behavior still holds: existing inbox tests pass unchanged in intent.
- New crash-after-claim test fails on the old code and passes on the new code. Show both if practical.
- git status in Sealforge after commits shows no cache dirs as untracked candidates for commit.

Status file: prompts/sealforge-slice1-fix-status.md on sealforge/slice1 in Iris. Write it, commit named file only, push. Include: each fix done or not, Sealforge commit hashes, test output, __init__.py decision, anything that blocked.

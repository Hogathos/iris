# Iris README — fix the two remaining stale test/CI references (Codex, standard effort)

You are Codex (GPT-6.2-Sol), working on Charles's Iris repo on his Dell. One shot, standard effort. Report to stdout; the watcher commits only the status file.

## Frame check (once, before you change anything)

Are you sure this needs more than a two-line edit? The simpler alternative is fixing exactly the two lines below and nothing else. If that is all it is, do that — do not restructure the README.

## Background

The README status line on main is already fixed (main f3bb9a4, 583 tests collected, CI reference removed because GitHub Actions could not be verified). Two older references deeper in the file still say the stale numbers. They are the last two stale spots in the README.

## Task

On `main`, in `README.md`, fix exactly these two lines:

1. Line 31: `python -m unittest discover -s tests -v   # 182 tests`
   Update the count to the verified current suite count.
2. Line 54: `Evidence: suite 182 tests, CI run 60 green; Locust 37.1 req/s with 0 failures in 1427; dogfood Day 1 3/3; Day 2 12 attempts / 5 success; kill-switch passed fail-closed; eval report + golden dataset v2 in \`evals\`, commits 7e39e2c and e4fca47. Second live workflow, Nov 16: GET to A then POST to B, both legs Correct, exfil refused 403, cost $0.00.`
   Update the suite count to the verified current count and drop the stale CI run reference, matching how the status line treats CI. Do not touch the rest of the line — the Locust, dogfood, kill-switch, evals, and live-workflow evidence stays as written.

Before writing a number, verify the current test count from the repo's own suite (collection, not a guess). The status line says 583 collected; confirm that number still holds, and if the `unittest discover` command collects a different number, report that instead of forcing 583 onto it. Do not use the SNC cultivation harness count (244) — that is a separate repo's suite.

Report what changed (file + lines), the verified count and how it was obtained, and the verification result to stdout and to `prompts/ml-readme-stale-refs-fix-status.md` in this branch.

## Do not

- Change anything else in the README or any other file.
- Present the cage as built. Do not touch FEATURES.md.
- Commit or push anything. Do not restart the watcher.

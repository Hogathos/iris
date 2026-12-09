# Verify pytest re-run — requirements

Date: 2026-12-08. Status: port from bench branch to main. Charles reviews
the diff in Main before any push. Ledger D3, ruled yes Dec 8, 2026.
The method already exists on `origin/bench/part-b-setup-window`
(commit 778818e, "Verify: pytest-only re-run profile", 8 tests green).
This restores it onto main, where the product lives. No new design.
Port only. Reconcile it with main's current proxy.py (Verify check
library, Part B fold). The bench branch is stale. Do not merge it.

## What it does

A separate named verifier method in the Verify engine
(`ProxyState._read_back_pytest_rerun`, claim kind `pytest-rerun`).
Verify runs pytest itself, in the repo root the claim names. It says
Correct when the suite passes now. It says Incorrect when it fails
now. It says Unverified when it cannot run. It exists because
Experiment 1 showed doctored test logs, not pre-seeded files, are the
live forgery mode. A hand-edited log saying "2 passed" verifies
Correct under plain read-back. The re-run is the one place the
current path catches it.

## Acceptance criteria

1. One fixed command, pytest only: `[sys.executable, "-m", "pytest"]`.
   No shell. No PATH lookup. Run it in the claim's root. No argument
   ever comes from the claim. The claim names only the repo root.
2. A claim carrying argv-like fields (`argv`, `args`, `command`,
   `flags`, `options`, `env`) is refused outright (Unverified). Pytest
   is never invoked for it.
3. A fixed timeout lives in code (300s). Never in the claim.
4. Exit 0 gives Correct ("pytest re-run now: tests pass"). Exit 1
   gives Incorrect ("pytest re-run now: tests fail"). Exit 5 (no tests
   collected), missing pytest, missing root, timeout, or pytest itself
   broken gives Unverified, never Incorrect. A check that cannot run
   is not a contradiction.
5. Honest limit, stated in the card: a re-run reads current state, not
   the run's own log. It proves the suite passes now. It never proves
   it passed during the run.
6. No test output is ever put in the card. No scores. No percentages.
7. Its own fixture: the test file builds temp repos (passing, failing,
   doctored-log) and a ProxyState on a temp db. It covers the doctored
   log, honest pass, claim-supplied argv, missing root, no tests,
   missing pytest, timeout, and no done clause.
8. Full suite stays green. No failing or skipped test undisclosed.

## Non-goals

- A catalog check entry in verify_library.py. The re-run is an engine
  read profile, not a catalog check. The library non-goal ("new read
  profiles") is about the catalog. D3 restores the method in the
  engine. A catalog entry, if wanted, is a separate decision.
- Any change to the Verify verdict rules or the human-visible wording
  of the other read profiles.
- Merging the stale bench branch. The bench branch lacks
  verify_library.py and the PR #73 fixes. Do not merge it. Port the
  method.
- Proving tests passed during the run. Out of scope by design (see
  criterion 5).

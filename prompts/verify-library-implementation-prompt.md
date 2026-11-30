# Verify check library — implementation prompt

Model: Muse (headless, via the Watcher — this file has no "-codex" in its name, so the Watcher routes it to Muse, not Codex).
Reasoning effort: high.

Branch: `verify-check-library/review`. Repo: `C:\Users\Quant\Documents\iris`. Python: `.venv314` (Python 3.14.10).

## Read first — the database is the source of truth

Before you touch code, read the implementation database. It is the one shared copy every model reads, and it holds the decisions, requirements, and checks this work answers to. A prompt that does not point at it lets the agent invent its own context — do not do that.

- `C:\Users\Quant\Documents\obsidian-vault-repo\Iris\iris-implementation-database.md` — the human prose plus the structured DEC / REQ / CHK records. The checks that govern this slice are in there.
- `C:\Users\Quant\Documents\obsidian-vault-repo\Iris\machine-scroll-core-concepts.md` — the short version: what Iris is, what Verify means, what the checks are for.
- `specs/verify-check-library/requirements.md` (in the repo) — the spec for this slice, approved by Charles 2026-11-28.
- `prompts/verify-check-library-test-review-codex-report.md` (in the repo) — the methodology review of the tests and the 12 findings that were addressed as the 55 tests. Read it so you do not reopen decided questions.

## The task

Implement the Verify check library so the 55 approved tests pass. The tests already exist and are approved by Charles — do not rewrite them. If a test looks wrong, stop and report it; do not silently change it.

Test files (all three currently fail collection on the missing `verify_library` module — that is expected, test-first):

- `tests/test_verify_check_library.py` — 28 tests: the catalog, the secrets profile, provenance.
- `tests/test_verify_state_machine_properties.py` — 19 tests: the state machine.
- `tests/test_verify_drill_partial_write.py` — 8 tests: Drill 1 (Partial write).

What to build (spec criteria 1–7):

1. `verify_library.py`: a catalog of checks as structured data (claim, steps, evidence, source, license). A check with a missing source or license does not load.
2. The secrets profile: the secret-redaction-in-logs check, adapted from SandHive (MIT — the SandHive source representation is approved), running through the existing Verify engine with a verdict.
3. A library check's verdict follows the existing Verify rules: Correct only when the read-back matches the claim; Incorrect when the read-back contradicts it (and the Run stops); Unverified when the read-back cannot be done.
4. Provenance: the journal records each check's source and license in dedicated columns `check_source` and `check_license` on the attempts table. Add the two columns, and add a migration — `CREATE TABLE IF NOT EXISTS` alone does not add them to existing databases. Both Verify rows, the call row and the verdict row, carry the stamp, and the call row's stamp must exist before the read starts.
5. Property tests cover the state machine: every transition reachable from the start state, no transition to an invalid state. 7 states, 32 transitions. `db.fetch_outcome_counts` is the outcome-accounting helper.
6. Drill 1 passes: the verdict is Incorrect (never Correct) when 3 of 10 settings are removed after the write. Unverified is allowed only for unreadable files.
7. Full suite stays green, no failing or skipped test undisclosed. Outcome accounting reconciles.

Engine touchpoints, already decided — do not reopen them:

- A decode error is a read that cannot be done: catch `UnicodeDecodeError` alongside `OSError` in `proxy.py:1427–1439`, so a decode failure reads Unverified. The test uses a 0x81 byte.
- A missing file reads Incorrect, not Unverified. Do not change that.
- Empty expected text against an empty file reads Correct. That is a vacuous pass, recorded; a guard needs its own decision. Do not change it.
- Do not change the Verify verdict rules or any human-visible wording.

## How to work

Challenge the frame once, up front: if a simpler or sturdier way to do this exists, say so in your report before you start — "Are you sure you want X? Y is simpler because Z." Then do the work as specified. Say it once, do not nag it.

Then: implement, run the three test files in `.venv314`, then the full suite.

```
.venv314/Scripts/python.exe -B -m pytest tests/test_verify_check_library.py tests/test_verify_state_machine_properties.py tests/test_verify_drill_partial_write.py -q -p no:cacheprovider
```

Run `ruff format` before handing off. Keep verbose comments and docstrings — a human wrote them, they are part of the code, not slop.

Review pass, before you report: do not ask whether the implementation is correct. Ask for a test that proves it wrong — boundary, retry, timeout, invalid input, partial failure. And check whether the change created any file that was not in the approved plan, specifically whether it split existing code into a new file that was not planned.

Co-Work safeguards: stage named files only, never `git add -A`, never `git commit -a`, never commit `.exe`, `dist/`, `build/`, `attempts.db`, `*.db`, `.pytest_cache/`, `*.spec`, or secrets. Commit and push on this branch only, never to main. Report the commit hash, the push result, and the test results.

Report back: what you changed (files), the commit hash and push result, the test results (the three files plus the full suite), your session usage (input, cached, output, total, turns), and anything you had to decide that was not already decided in the spec or the database. If anything in the spec, the tests, or the database contradicts what you found in the code, say so and stop — do not resolve the contradiction yourself.

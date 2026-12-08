# Verify check library test fix — Codex prompt

## Challenge the frame

Before you start: if a simpler or sturdier way to fix these tests exists than what this prompt says, say so once, up front. Then do what the prompt says.

## Outcome

Fix the three Verify check library test files so they incorporate all 12 findings from the test review (6 must-fix, 6 nice-to-have). The tests stay test-first: after your fixes, they still stop in collection with the expected missing `verify_library` import. They must not pass yet — the library does not exist. They must not fail on anything else (no syntax errors, no assertion failures that would fire once the library exists).

## Files

- `tests/test_verify_check_library.py` (25 catalog tests)
- `tests/test_verify_state_machine_properties.py` (18 property tests)
- `tests/test_verify_drill_partial_write.py` (6 drill tests)
- Read the review first: `prompts/verify-check-library-test-review-codex-report.md` — it has every finding with file and line numbers. Implement what it says.

## Charles's rulings (do not re-litigate these)

- **Fix all 12 findings, including the nice-to-haves.** Nothing is deferred.
- **Finding 1 (decode error): fix it in this slice.** A decode error is a read that cannot be done, so it returns Unverified. Rewrite the invalid-UTF-8 subcase as `test_drill_decode_failure_is_unverified`: reproducible decode failure (the `0x81` byte, invalid under both UTF-8 and cp1252), assert the Unverified card, a stamped Unverified verdict row after the stamped call row, and an unpaused Run. Add an unreadable-path case (a directory at the claimed path) to exercise the allowed Unverified outcome using the existing engine. Keep the readable seven-line case strict (Incorrect).
- **Finding 6 (profile as source): the SandHive source representation is approved.** Pin the case reference and the MIT declaration in `test_secrets_profile_contains_secret_redaction_check`. SandHive's README links a specific redaction case and scopes MIT to its own materials.
- **Nice-to-have 5 (policy pins): keep the FLOWING-return and ValueError tests as named compatibility tests.** Do not remove them. Rename the inverse-named probe to `test_engine_reports_correct_for_matching_empty_text` and label it as characterization. The empty-text Correct result is characterization, not a guard — a guard needs its own decision.

## The 12 findings (summary — the review report is the authority)

Must-fix:
1. Decode error escapes without a verdict → rewrite as Unverified (see ruling above).
2. Call stamp checked after the read → add `test_library_call_row_has_provenance_before_read`: the stamped call row must exist at read entry, before the read completes, with zero verdict rows there.
3. Custom check only proves its verdict stamp → extend the provenance test to assert both call and verdict rows carry each supplied pair, for Correct and Unverified as well as Incorrect.
4. Migration can pass without supporting a library check on an upgraded database → add `test_library_check_writes_provenance_to_migrated_journal`: run a library check on the migrated journal itself.
5. Exhaustiveness test proves final states only → compare every intermediate state to the explicit table's expected next state and to the real journal fold for that prefix.
6. Approved profile never the source of the check that runs → select the case from `load_profile("secrets")` and pass that same case to `run_check`.

Nice-to-have:
1. Rejected catalog batch can still change what loads → extend the rejection test with a fresh valid ID; assert it and the invalid ID are absent and the prior entry survives.
2. Drill test counts the list before writing it → add independent disk reads asserting the first write has all ten lines and the second has exactly the seven survivors.
3. Real traffic and cap row shapes missing from the property corpus → add `test_real_cap_and_traffic_rows_fold_as_expected` using the loopback spend fixtures.
4. New tests only exercise stopping a Run with no live tunnel → add `test_library_incorrect_cuts_live_tunnel` using the live-tunnel fixture pattern.
5. Policy/API pins → keep as named compatibility tests (see ruling above); rename the probe; do not forbid future card keys.
6. Delegation spy can miss mutation and substitution → capture a deep copy of the claim at call entry and compare the returned card with the captured real engine result.

## Rules

- Edit the three test files only. Do NOT implement `verify_library.py`. Do NOT touch `proxy.py`, `db.py`, `devpanel/states.py`, or any other source file.
- Do NOT commit or push. Charles commits. (Codex cannot write `.git` anyway.)
- Do NOT write into any other branch. You are on `verify-check-library/review`.
- After fixing, run the three test files with `.venv314/Scripts/python.exe -B -m pytest tests/test_verify_check_library.py tests/test_verify_state_machine_properties.py tests/test_verify_drill_partial_write.py -q -p no:cacheprovider` and confirm they still stop in collection with the expected missing `verify_library` import (3 errors, no other failures). Also run the 14 existing Verify tests (`tests/test_verify_read_back_local.py tests/test_bench_verify_incorrect_stops.py tests/test_bench_verify_fold.py tests/test_bench_verify_no_trace.py`) and confirm they still pass.
- Report back: which findings you implemented, the exact test names added or changed, the pytest output for both runs, and anything you could not fix with the reason why.

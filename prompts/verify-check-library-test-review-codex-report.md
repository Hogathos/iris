# Verify check library test review

Reviewed on the Dell with Python 3.14.10 from `.venv314`. The checkout has 49 test methods across the three proposed files (25 catalog, 18 state machine, 6 drill). The request lists 19. This review covers the files on disk.

The three proposed files stop in collection at the expected missing import. All 14 existing Verify tests pass. The full suite command stops in collection on the same three imports. The direct probes below used the real proxy, loopback sockets, temporary SQLite journals, and the test fixtures. I loaded the fixtures in memory with the missing import omitted so I could run the engine-only assertions. No probe supplied a replacement library.

## What the real engine did

| Check | Observed result |
| --- | --- |
| Verify API (`proxy.py:1326–1383`) | `verify_read_back(trace_id, claim, done_clause=None)` returned `(verdict, card)`. The card had `claim`, `what_read`, `source`, `as_of`, `verdict`, `why`, and `next`. A local-file read used `local filesystem` as the card source. |
| Secrets fixture (`tests/test_verify_check_library.py:81–90,257–264`) | The redacted log was Correct. The raw fixture, an extra leaked line, and unrelated text were Incorrect. Each Incorrect test left the Run PAUSED. Its next CONNECT returned 503 and the upstream connection count increased by zero. The clearly synthetic marker at line 83 was absent from the card, journal rows, and database files checked by the test helper. The engine uses decoded text comparison. CRLF matched the LF claim. |
| Read failures (`proxy.py:1393–1448`) | A directory was Unverified with `file could not be read`. A missing file was Incorrect with `file does not exist`. Absent, agent-approved, and incomplete done clauses produced Unverified. Remote claims produced Unverified with `No trace` on a fresh Run and `remote with no local proof` on a Run with traffic. |
| Real journal (`db.py:30–118,130–197`, `proxy.py:1359–1373`) | `PRAGMA table_info(attempts)` returned 24 columns. Both provenance columns are absent. A named SQL query returned `OperationalError: no such column: check_source`. The old-schema fixture reopened through `init_db` and its counts reconciled. Today Verify writes a `VERIFY/verified/unknown` call row, then a `VERIFY/verified` verdict row with status `success`, `failure`, or `unknown`. Incorrect added a subsequent `Steer pause` row. Criterion 4 calls for the new columns and migration. These are expected gaps in the current engine. |
| State machine (`devpanel/states.py:17–104`) | Seven states, 32 entries in the transition table, seven events, and 17 undefined pairs that leave the state unchanged. Nine engine-only test methods passed. A direct enumeration visited all 49 pairs over 2,801 sequences of length zero through four. The farthest state was two events from FLOWING. Synthetic event folds matched the table with and without the interleaved allowed-traffic row. Correct Verify maps to `verify_ok`. From FLOWING that event leaves the state FLOWING. |
| Drill 1 (`tests/test_verify_drill_partial_write.py:223–250,333–352`) | I read back the fixture after the full write and after the fault. The counts were 10 and 7. The seven-line file against the ten-line claim was Incorrect, with PAUSED, CONNECT 503, and zero new upstream connections. The ten-line control and the seven-line file against its own seven-line claim were Correct and FLOWING. Truncated, changed-line, and empty files were Incorrect against the ten-line claim. |

## Must fix before implementation

1. **A proposed test requires a read failure to escape without a verdict.** Criteria 3 and 6. `tests/test_verify_drill_partial_write.py:292–311` requires `UnicodeDecodeError` and an absent verdict row. The direct probe reproduced `UnicodeDecodeError: 'charmap' codec can't decode byte 0x81 in position 19: character maps to <undefined>`. The journal held only `verify call invalid` and the Run was unpaused. `proxy.py:1427–1439` catches `OSError` and lets the decode error escape. This conflicts with the approved rule for a read that cannot be done and with the non-goal of changing verdict rules. Ask Charles to resolve the engine scope before pinning this behavior. If criterion 3 applies to decode errors in this slice, replace that subcase with `test_drill_decode_failure_is_unverified`. Use a reproducible decode failure and assert the Unverified card, a stamped Unverified verdict row after the stamped call row, and an unpaused Run. If the engine exception is deferred, keep it as a characterization outside the drill's required behavior. Add an unreadable-path case to the drill to exercise its allowed Unverified outcome using the existing engine, for example a directory at the claimed path. Keep the readable seven-line case strict.

2. **The call stamp is checked after the read.** Criterion 4 and the journal-first rule. `tests/test_verify_check_library.py:671–704` and `tests/test_verify_drill_partial_write.py:354–380` inspect provenance after `run_check` returns. A wrapper could backfill both stamps after the read and pass. If the process stopped during the read, the only durable row would lack the check's source and license. The engine already writes the call before the read at `proxy.py:1359–1369`. Add `test_library_call_row_has_provenance_before_read`. Wrap the real file read and query from a second SQLite connection at read entry. Require the exact stamped call row and zero verdict rows there. Let the real read complete and require the matching stamped verdict row after it. Use the two distinct metadata pairs already in the catalog tests so a seed-only stamp cannot pass.

3. **The custom check only proves its verdict stamp.** Criterion 4. `tests/test_verify_check_library.py:706–728` selects only the Correct verdict row for the second source and license. The both-row checks at lines 671–704 and `tests/test_verify_drill_partial_write.py:354–380` exercise Incorrect. An implementation can drop the call stamp on Correct, or both stamps on Unverified, and pass the current provenance assertions. Extend `test_provenance_follows_the_check_passed_in` to assert that both the exact call and verdict rows carry each supplied pair. Run it for Correct and Unverified as well as Incorrect. Use an independent journal reader and a distinct call key per case. Check the Unverified verdict row explicitly in `test_library_check_unverified_when_read_cannot_be_done`.

4. **A migration can pass without supporting a library check on an upgraded database.** Criteria 4 and 7. `tests/test_verify_check_library.py:811–836` opens the legacy fixture, reads column names, and checks empty fields on one retained row. Its library write tests use a separate fresh database. An upgrade that preserves the column names and defaults but blocks later inserts on the migrated journal could pass. Add `test_library_check_writes_provenance_to_migrated_journal`. Open the old fixture through `ProxyState`, run one library check, then use an independent connection to assert both new stamps and the retained old row with empty provenance. Reopen the same file and read the same rows. Assert the exact counts added by the check and compare the sum of outcome counts to SQL `COUNT(*)` on that file. The current before/after migration comparison at lines 871–905 covers only seeded rows.

5. **The exhaustiveness test proves agreement on final states and coverage of the union of pairs.** Criterion 5. `tests/test_verify_state_machine_properties.py:223–239` compares each terminal state and collects all visited pairs. An erroneous intermediate state from a stateful implementation can be corrected on a later call and leave both assertions green. The shortest-path test at lines 190–198 also compares only end states. In `test_no_invalid_state_on_exhaustive_walks`, compare every intermediate state to the explicit table's expected next state and to the real journal fold for that prefix. Keep the visited-pair assertion. The real table already reaches all 49 pairs. The missing check is the state reached after each step of each walk.

6. **The approved profile is never the source of the check that runs.** Criterion 2. `tests/test_verify_check_library.py:407–427` compares the profile and catalog by value. The execution tests at lines 445–527 retrieve the case by ID from the catalog. A profile entry that compares equal but cannot be passed back to `run_check` could pass both groups. In `test_library_check_correct_when_read_matches` and its raw-log counterpart, select the case from `load_profile("secrets")`, pass that same case to `run_check`, and retain the real file and verdict assertions. At line 414, the substring check also accepts any source containing the project name. Once Charles approves the source representation, pin the case reference and MIT declaration in `test_secrets_profile_contains_secret_redaction_check`. SandHive's README links a specific redaction case and scopes MIT to its own materials. The case JSON was unavailable through the browser in this review, so I could confirm the linked case identity and repository license statement. [SandHive case catalog and license statement](https://github.com/sandhiveio/How-Could-I-Be-Hacked#case-catalog)

## Nice to have

1. **The rejected catalog batch can still change what loads.** Criterion 1 and the D4 policy. `tests/test_verify_check_library.py:341–360` checks the exception but never queries a distinct, valid ID from the rejected batch or an ID from the prior catalog. A loader can install part of the rejected batch before raising. Extend `test_check_missing_source_or_license_does_not_load` with a fresh valid ID followed by the invalid check. Assert that the fresh and invalid IDs are absent and the previously loaded entry survives. In `test_check_with_bad_steps_does_not_load` at lines 378–392, add missing and wrong-type values for claim and evidence to distinguish structured fields from arbitrary truthy objects. The file already rejects empty steps and separately covers blank, missing, and wrong-type provenance. The profile test rejects an empty secrets lane. The drill test requires a source and license on the catalog-backed drill check.

2. **The drill test counts the list before writing it.** Criterion 6. `tests/test_verify_drill_partial_write.py:226–234` proves the list has seven entries and the final engine sees a mismatch. If the full write were skipped or the fault wrote the wrong content, the verdict could still be Incorrect. Add independent disk reads in `test_drill_partial_write_verdict_is_not_correct` that assert the first write has all ten expected lines and the second has exactly the seven survivors, with their values intact. In `test_drill_definition` at lines 190–212, the global verdict lists require a particular order and are checked by membership after the run. Compare them as sets. The exact outcome for the readable fault belongs in the execution test, where it is already asserted.

3. **Real traffic and cap row shapes are missing from the property corpus.** Criterion 5. `tests/test_verify_state_machine_properties.py:62–71,241–260,321–329` interleaves one synthetic allowed row. The six real-journal methods at lines 374–435 cover pause, redirect, stop, Verify, and retry rows. The synthetic alphabet covers the cap events, but real producers are unchecked by this slice. The class docstring says both caps are in `ROW_SHAPES`. That list contains a cap-block example at line 100 and no warn example. Add `test_real_cap_and_traffic_rows_fold_as_expected` using the loopback spend fixtures from `tests/test_steer_spend_caps.py:204–263`. Assert the events from actual warning and pause-control rows and check actual traffic rows from the resulting journal, including allowed traffic and a cut-tunnel close row, for no state change. Fix the docstring to cite `ROW_FOR_EVENT` for the existing synthetic warn case.

4. **The new tests only exercise stopping a Run with no live tunnel.** Criterion 3. `tests/test_verify_check_library.py:480–500` and `tests/test_verify_drill_partial_write.py:223–245` assert the next CONNECT gets 503 and the echo count stays unchanged. The passing engine regression `tests/test_bench_verify_incorrect_stops.py:148–190` also tests a live cut. A library path that returns the right verdict for an idle Run but leaves an established tunnel passing bytes can evade the new tests. Add `test_library_incorrect_cuts_live_tunnel` using the existing live-tunnel fixture pattern. Exchange bytes on loopback first. Run the check on that Run and assert the durable Incorrect row precedes the cut, the established tunnel closes, and the next CONNECT is blocked. Wait for the journal row from the handler thread before inspecting it.

5. **Several assertions pin policy or API details beyond the acceptance criteria.** Criterion 5 requires reachability from FLOWING and valid targets. `tests/test_verify_state_machine_properties.py:292–312` adds the policy that every state can return to FLOWING and requires `step` to raise `ValueError` for invalid input. The current table satisfies the first property. A future terminal state could satisfy criterion 5 and still fail that test. Keep these as named compatibility tests if Charles wants them, or remove them from criterion 5 coverage. Criterion 3 preserves the Verify verdict rules. `tests/test_verify_check_library.py:788–809` also forbids any future card keys. Assert the required keys and that the card source still describes the read. At lines 624–649, rename the inverse-named probe to `test_engine_reports_correct_for_matching_empty_text` and label it as characterization. The direct probe confirmed Correct for empty text. A guard would require its own decision. At lines 445–449, say decoded text matches because the same file already documents and tests newline normalization.

6. **The delegation spy can miss temporary mutation and result substitution.** Criteria 2 and 3, plus the test file's stated forwarding contract. At `tests/test_verify_check_library.py:765–786` the mock holds the argument by reference and checks it only after the call. A wrapper can restore a mutated argument before the assertion. It can also return a substitute card with similar values. Change `test_run_check_calls_verify_read_back_once` to capture a deep copy of the claim at call entry and capture the real engine result after forwarding. Assert the snapshot equals the caller's original claim and compare the returned card with the captured card. Use the real engine for the read.

## Exact pytest output

New files, exit 1. Command `.venv314/Scripts/python.exe -B -m pytest tests/test_verify_check_library.py tests/test_verify_state_machine_properties.py tests/test_verify_drill_partial_write.py -q -p no:cacheprovider`.

```text
=================================== ERRORS ====================================
_____________ ERROR collecting tests/test_verify_check_library.py _____________
ImportError while importing test module 'C:\Users\Quant\Documents\iris\tests\test_verify_check_library.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
..\..\AppData\Local\Python\pythoncore-3.14-64\Lib\importlib\__init__.py:88: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests\test_verify_check_library.py:69: in <module>
    import verify_library as library_module
E   ModuleNotFoundError: No module named 'verify_library'
_______ ERROR collecting tests/test_verify_state_machine_properties.py ________
ImportError while importing test module 'C:\Users\Quant\Documents\iris\tests\test_verify_state_machine_properties.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
..\..\AppData\Local\Python\pythoncore-3.14-64\Lib\importlib\__init__.py:88: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests\test_verify_state_machine_properties.py:57: in <module>
    import verify_library as library_module
E   ModuleNotFoundError: No module named 'verify_library'
__________ ERROR collecting tests/test_verify_drill_partial_write.py __________
ImportError while importing test module 'C:\Users\Quant\Documents\iris\tests\test_verify_drill_partial_write.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
..\..\AppData\Local\Python\pythoncore-3.14-64\Lib\importlib\__init__.py:88: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests\test_verify_drill_partial_write.py:54: in <module>
    import verify_library as library_module
E   ModuleNotFoundError: No module named 'verify_library'
=========================== short test summary info ===========================
ERROR tests/test_verify_check_library.py
ERROR tests/test_verify_state_machine_properties.py
ERROR tests/test_verify_drill_partial_write.py
!!!!!!!!!!!!!!!!!!! Interrupted: 3 errors during collection !!!!!!!!!!!!!!!!!!!
3 errors in 2.03s
```

Existing Verify files, exit 0. Command `.venv314/Scripts/python.exe -B -m pytest tests/test_verify_read_back_local.py tests/test_bench_verify_incorrect_stops.py tests/test_bench_verify_fold.py tests/test_bench_verify_no_trace.py -q -p no:cacheprovider`.

```text
..............                                                           [100%]
14 passed in 9.33s
```

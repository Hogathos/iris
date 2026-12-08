Agent: codex

Prompt: verify-check-library-test-fix-codex-prompt.md

Started: 2026-11-29T07:43:36.916Z

Last updated: 2026-11-29T07:48:52.571Z

State: done

    14 passed in 9.37s
    ```
    
    The full suite stopped on the same three imports. The standalone cap-and-traffic probe passed against the real loopback proxy. `git diff --check` passed, and the diff review found no added secrets.
    
    All requested test edits are complete. Assertions that depend on `verify_library`, including the new decode verdict, remain unverified at runtime until the library exists.
    tokens used
    89,016
    Addressed all 12 review findings across the three test files on `verify-check-library/review`. The files now contain 55 test methods. The changes are local and test-only.
    
    ### Tests added
    
    | Test | What it checks |
    |---|---|
    | `test_library_call_row_has_provenance_before_read` | A separate SQLite connection sees exactly one stamped call row at read entry. The matching verdict row appears after the read. |
    | `test_library_check_writes_provenance_to_migrated_journal` | A library check writes both stamps to an upgraded journal. The old row survives with empty provenance, and counts reconcile after reopen. |
    | `test_library_incorrect_cuts_live_tunnel` | The Incorrect verdict is durable before Pause cuts an active tunnel. The next CONNECT gets 503. |
    | `test_real_cap_and_traffic_rows_fold_as_expected` | Real warning and cap-pause rows move the Run. Allowed traffic and tunnel-close rows leave its state unchanged. |
    | `test_drill_decode_failure_is_unverified` | The `0x81` decode failure produces an Unverified card and stamped verdict after the call row. The Run stays unpaused. |
    | `test_drill_unreadable_path_is_unverified` | A directory at the claimed path produces the same Unverified result. |
    
    ### Tests changed
    
    - **Catalog and profile.** `test_check_missing_source_or_license_does_not_load` checks that a rejected batch leaves the prior catalog intact. `test_check_with_bad_steps_does_not_load` covers missing and wrong-type claims and evidence. `test_secrets_profile_contains_secret_redaction_check` pins the linked case and MIT declaration. `test_library_check_correct_when_read_matches` and `test_library_check_incorrect_when_log_differs_from_expected` pass the selected profile entry directly to `run_check`. [SandHive case catalog and license declaration](https://github.com/sandhiveio/How-Could-I-Be-Hacked#case-catalog)
    - **Provenance and delegation.** `test_provenance_follows_the_check_passed_in` checks both stamps for both metadata pairs across all three verdicts. `test_library_check_unverified_when_read_cannot_be_done` explicitly checks the Unverified journal row. `test_run_check_calls_verify_read_back_once` snapshots the inputs at call entry and compares the returned result with the real engine result. `test_card_keys_are_the_engine_keys` requires the engine fields and allows additional keys.
    - **State machine.** `test_no_invalid_state_on_exhaustive_walks` checks every prefix against the transition table and the real journal fold. `test_every_state_can_return_to_flowing` and `test_step_raises_on_invalid_state` retain their names and are labeled compatibility tests. `test_traffic_rows_interleaved_do_not_move_the_machine` now points to the loopback coverage.
    - **Drill and characterization.** `test_drill_definition` compares verdict sets. `test_drill_partial_write_verdict_is_not_correct` reads both writes from disk, confirms all ten original lines and the seven exact survivors, and requires Incorrect. `test_drill_fault_variants_never_correct` now leaves decode failures to the dedicated test. `test_empty_expected_text_is_not_correct` was renamed to `test_engine_reports_correct_for_matching_empty_text` and labeled characterization.
    
    ### Verification
    
    The three revised files exited with code 1. Each collection error was `ModuleNotFoundError: No module named 'verify_library'`.
    
    ```text
    ERROR tests/test_verify_check_library.py
    ERROR tests/test_verify_state_machine_properties.py
    ERROR tests/test_verify_drill_partial_write.py
    !!!!!!!!!!!!!!!!!!! Interrupted: 3 errors during collection !!!!!!!!!!!!!!!!!!!
    3 errors in 1.00s
    ```
    
    The 14 existing Verify tests exited with code 0.
    
    ```text
    ..............                                                           [100%]
    14 passed in 9.37s
    ```
    
    The full suite stopped on the same three imports. The standalone cap-and-traffic probe passed against the real loopback proxy. `git diff --check` passed, and the diff review found no added secrets.
    
    All requested test edits are complete. Assertions that depend on `verify_library`, including the new decode verdict, remain unverified at runtime until the library exists.

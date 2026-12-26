# Characterisation behaviors for the Iris bounded refactor

Read-only list. No code changed. No tests written. Tests get written
after Charles approves the plan.

Source: VM checkout `~/workspace/iris-part-b-verify/`, branch
`verify-pytest-rerun-restore`, head `b1ef9c4` (base `20d068e`).
Every behavior and test named here was read in the code or the test
file. A behavior with no test is marked UNCOVERED.

The refactor: extract the UI-independent core behind a seam, and
split the dev panel out of the consumer path.

## The seam today

- `proxy.py`, `api.py`, `db.py`, `iris.py`, `server.py` import
  nothing from `devpanel`. Checked by grep: zero references.
- `appmode/shell.py` imports `devpanel` at module top: `panel`,
  `pause_run`, `states`, `verify_run`. It also reads tooltip
  constants from `panel` at import time. The shell cannot start
  today without `devpanel`.
- `verify_library.py` imports `devpanel.states` at top. It uses the
  machine's `STATES` and `TRANSITIONS` by reference, not by copy.
- `devpanel/__init__.py` imports nothing. It holds two seam
  functions: `pause_run` and `verify_run`. Both delegate to the
  proxy's own methods.
- `devpanel/states.py` imports nothing. It is pure logic: states,
  transitions, fold, verdicts, panel words.
- `devpanel/panel.py` imports `proxy`, `api`, `db`, FastAPI, and
  the devpanel seam. It serves the panel.
- The consumer shell starts the panel server in the app process
  (`shell.py`, `Controller.start`). Consumer build is a flag on the
  same panel module (`set_consumer_build(True)`), not a separate
  build. Developer routes answer 404 under that flag.

## True gate order

The task brief said allowlist, cap, rate, pause, override. The code
has one more gate first, on both paths: the red gate. True order on
plain HTTP and on CONNECT: red gate, allowlist, redirect re-target,
cap, rate, pause, override-pause, forward. The plan must use this
order.

## A. App-mode consumer path, no dev panel loaded

- A1. The proxy forwards allowlisted HTTP and CONNECT traffic with
  no panel code loaded. `proxy.py` imports nothing from `devpanel`.
  Covered in passing by every proxy test. UNCOVERED as an
  absence-proof: no test runs the proxy with `devpanel` blocked
  from import.
- A2. `api.py` and `db.py` work with no panel code loaded. Both
  import nothing from `devpanel`. UNCOVERED as an absence-proof,
  same as A1.
- A3. The consumer shell starts the proxy and serves a dashboard in
  the native view. `test_appmode_shell.py`:
  `test_start_serves_the_panel_and_the_proxy`,
  `test_stop_frees_both_ports`,
  `test_second_start_refuses_and_starts_nothing`.
  After the split, the dashboard must start without the dev panel.
- A4. In consumer build, developer routes are gone: swarm map 404,
  developer tier 404, relay-timeout settings 404.
  `test_appmode_prescriptive.py`:
  `test_developer_routes_are_gone_in_consumer_build`.
- A5. Shell Verify uses the typed words; empty words call nothing.
  Shell Pause uses the selected run; no run calls nothing.
  `test_appmode_shell.py`: `test_verify_uses_the_typed_words`,
  `test_verify_with_no_words_calls_nothing`,
  `test_pause_uses_the_view_run`, `test_pause_with_no_run_calls_nothing`.
- A6. Emergency stop is one click, needs no confirmation, and
  survives restart. `test_appmode_shell.py`:
  `test_emergency_stop_needs_no_confirmation`.
  `test_appmode_prescriptive.py`: `test_one_click_stops_everything`,
  `test_stop_survives_restart`.
- A7. Simple tier hides bytes, seconds, and method columns, the
  cutoff form, and redirect on the run page. It keeps the block
  form, Pause, and Verify. `test_appmode_tiers.py`, eleven tests.
- A8. Shell close stops the controller and the demo and frees the
  view. `test_appmode_prescriptive.py`:
  `test_close_stops_controller_and_demo_and_frees_view`.
  `test_appmode_shell.py`: `test_close_stops_the_controller`.
- A9. Panel token is fresh per start, posts need it, and it lives
  in memory only. `test_appmode_prescriptive.py`:
  `test_token_is_fresh_and_posts_need_it`,
  `test_token_lives_in_memory_only`.
- A10. The spending limit blocks unpriceable calls only. A blocked
  call costs nothing. `test_appmode_prescriptive.py`:
  `test_limit_blocks_unpriceable_only`,
  `test_blocked_call_costs_nothing`.
- A11. The shell starts with `devpanel` absent. Today it cannot:
  the import is at module top and tooltip constants are read at
  import time. UNCOVERED. This needs a new characterisation test
  written against the old code first, and it will fail until the
  split lands. That failure is expected.
- A12. The Verify check library works with `devpanel.states`
  absent, or the state machine moves with the seam. Today the
  library imports `devpanel.states` at top. UNCOVERED as an
  absence-proof. The model-match itself is covered, see C12.

## B. Dev-panel-only behavior

- B1. The panel index and run page show runs, claims, calls,
  verdicts, and costs in plain words. The list caps at 100 rows,
  filtered and unfiltered. `test_devtool_panel_polish.py`:
  `_blocked_only_finds_a_run_past_the_first_100`,
  `_unfiltered_list_shows_at_most_100`,
  `_filtered_list_shows_at_most_100`.
  `test_devtool_buttons.py`:
  `_panel_index_shows_new_sections_and_forms`.
- B2. The panel Pause button cuts only that run's tunnel.
  `test_devtool_pause_button.py`:
  `_panel_pause_button_cuts_only_that_run`.
  `test_steer_pause_one_run.py`:
  `_pause_one_run_cuts_tunnel_only_that_run`.
- B3. The Pause button is live in FLOWING, WARNED, and REDIRECTED.
  It rests in PAUSED, STOPPED, VERIFY_OK, and BLOCKED. It never
  pauses twice. `test_devtool_states_warn_block.py`:
  `_pause_button_live_on_redirected`, `_pause_button_live_table`,
  `_warn_block_states_pause_button`.
- B4. The panel Verify button stamps a paused or redirected run.
  It refuses a flowing run and an empty read-back. The verify form
  shows only for paused or redirected runs. Watch-only routes
  answer 503. `test_devtool_verify_button.py`, six tests.
- B5. The panel redirect route moves the run and refuses a bad
  destination. The cap route sets a cap and refuses a bad value.
  The block-network route blocks and refuses a bad destination.
  `test_devtool_buttons.py`: `_redirect_route_moves_run_and_refuses_bad_dest`,
  `_cap_route_sets_cap_and_refuses_bad_value`,
  `_block_network_route_blocks_and_refuses_bad_dest`.
- B6. The panel emergency stop asks, then executes. The red
  button stops all runs. `test_devtool_buttons.py`:
  `_emergency_stop_confirm_then_execute`.
  `test_steer_red_button.py`: `_red_button_stops_all_runs`.
- B7. Panel routes are watch-only without a proxy and answer 503.
  `test_devtool_buttons.py`: `_panel_routes_watch_only_without_proxy`.
  `test_devtool_verify_button.py`: `_verify_watch_only_503`.
- B8. The swarm map is SVG with no script. Nodes link to run
  pages, dest nodes link to filtered lists, edge colors follow
  outcomes, edge labels count calls and seconds. The map caps at
  20 runs. The index links to the map.
  `test_devpanel_swarm_map.py`, ten tests.
  `test_devpanel_swarm_map_node_click.py`, seven tests.
- B9. The panel relay-timeout route sets the cutoff and refuses
  bad values. The panel index has no cutoff form.
  `test_relay_timeout_control.py`:
  `_panel_route_sets_cutoff_and_refuses_bad_value`,
  `_panel_index_has_no_cutoff_form`.
- B10. The verify-gate row shows the words. The verdict row keeps
  its words. Cap and block refusals name the destination form.
  `test_devtool_panel_polish.py`, five tests.
- B11. A late close row after resume does not flip the run. A
  second human pause after resume still pauses.
  `test_devpanel_cut_close_row.py`, four tests.
- B12. The panel dashboard is plain words and live. Nothing is
  cached. `test_dashboard.py`, two tests.

## C. Verify read-back path

- C1. Verdicts are Correct, Incorrect, Unverified. Unverified is
  the default when nothing was read back.
  `test_verify_check_library.py`, 28 tests.
  `test_verify_read_back_local.py`:
  `test_verify_read_back_local_file_sqlite`.
- C2. Local-file read: exact text match is Correct. Text mismatch
  is Incorrect. A missing file is Incorrect. An unreadable file is
  Unverified. Line endings are not translated on read: CRLF bytes on
  disk contradict an LF `str` claim (Incorrect) and match an exact
  CRLF `str` claim (Correct); this supersedes the earlier
  universal-newline translation behavior on 2026-12-26 under the
  decision entry in `specs/verify-read-back-local/requirements.md`.
  `test_verify_read_back_local.py`.
  `test_verify_check_library.py`:
  `test_library_check_correct_when_read_matches`,
  `test_library_check_incorrect_when_log_differs_from_expected`,
  `test_leak_among_correct_lines_is_incorrect`,
  `test_crlf_file_with_matching_text` (updated 2026-12-26 to pin the
  no-translation rule, superseding the earlier universal-newline
  characterization),
  `test_engine_reports_correct_for_matching_empty_text`.
- C3. SQLite read: a fresh transaction, rows match is Correct. A
  missing row is Incorrect. A missing database is Incorrect. A
  read error is Unverified, never Incorrect.
  `test_verify_read_back_local.py`.
- C4. Pytest re-run: one fixed `pytest` command, no claim-supplied
  argv. A claim carrying `argv`, `args`, `command`, `flags`,
  `options`, or `env` is refused as Unverified. Exit 0 is Correct.
  Exit 1 is Incorrect. Exit 5 is Unverified. A missing root, a
  timeout, no pytest, or no tests collected is Unverified. A
  doctored log saying "2 passed" with a failing suite is
  Incorrect. `test_verify_pytest_rerun.py`, eight tests.
- C5. A remote effect with no local proof is Unverified. No
  approved done clause is Unverified. A claim that is not a dict,
  or has no read profile, is Unverified.
  `test_verify_read_back_local.py`.
  `test_verify_pytest_rerun.py`:
  `test_no_done_clause_is_unverified`.
- C6. No trace: a remote claim on a run with no journal row that
  counts as a trace is Unverified, reason "No trace". A second
  Verify still sees No trace: Verify rows about itself do not
  count. A Correct Verify counts as a trace. A remote claim with
  traffic reads normally. No trace does not stop the run.
  `test_bench_verify_no_trace.py`, six tests.
- C7. An Incorrect verdict pauses the run and cuts the live
  tunnel. Correct and Unverified do not stop it.
  `test_bench_verify_incorrect_stops.py`, four tests.
  `test_verify_check_library.py`:
  `test_library_incorrect_cuts_live_tunnel`.
- C8. The Verify call row is journaled before anything is read.
  The verdict row follows. Both rows carry the check source and
  license when the library calls. A stop mid-read still leaves a
  stamped call row. `test_verify_check_library.py`:
  `test_journal_records_check_source_and_license`,
  `test_library_call_row_has_provenance_before_read`,
  `test_provenance_follows_the_check_passed_in`.
- C9. Verify never stamps a retry by itself. Verdict and retry
  permission stay separate. `test_bench_verify_fold.py`:
  `test_hand_built_rows_fold_verify_to_verify_ok`,
  `test_real_rows_fold_verify_to_verify_ok`.
  `test_devtool_verify_button.py`:
  `test_verify_stamps_paused_run_and_retry_opens`.
- C10. The check library catalog: a missing or blank source or
  license does not load. Bad steps are refused. Duplicate ids are
  refused. An explicit empty list loads empty. A profile holds
  catalog checks only. An unknown profile is refused. `get_check`
  returns a defensive copy. `run_check` refuses a check without
  provenance and calls `verify_read_back` exactly once.
  `test_verify_check_library.py`, 28 tests.
- C11. The partial-write drill is never Correct: allowed verdicts
  are Unverified and Incorrect. Fault variants are never Correct.
  A decode failure or an unreadable path is Unverified. A
  matching claim is Correct. A full-write control is Correct. The
  verdict is journaled. `test_verify_drill_partial_write.py`,
  eight tests.
- C12. The library state machine matches the real machine exactly.
  `STATES` and `TRANSITIONS` are referenced, not copied.
  `test_verify_state_machine_properties.py`:
  `test_library_model_matches_real_machine`.

## D. Fold states

- D1. Pause, redirect, Verify, retry keeps REDIRECTED. The
  redirect stands until a human moves the run again.
  `test_bench_verify_fold.py`:
  `test_real_rows_fold_verify_to_verify_ok`.
  `test_bench_pause_then_redirect.py`:
  `test_redirect_holds_through_resume`.
- D2. Redirect, pause, Verify, retry lands on the new
  destination. The run state is REDIRECTED and traffic goes to
  the new destination. `test_bench_redirect_then_pause.py`:
  `test_resume_after_redirect_then_pause_lands_on_the_new_destination`.
- D3. A redirect on a paused run is allowed and held. A redirect
  on a live run succeeds. A resume lands on the new destination.
  `test_bench_pause_then_redirect.py`, six tests.
- D4. A redirect to a non-allowlisted destination is refused and
  journaled, and the run stays where it was.
  `test_steer_redirect_one_run.py`: the refused-rows check in
  `test_redirect_one_run_moves_only_that_run`. UNCOVERED part: a
  redirect with a reason outside "human redirect" and
  "Steer redirect" is refused. No test covers that refusal.
- D5. Verify after a redirect reads VERIFY_OK, not FLOWING.
  `test_bench_verify_fold.py`:
  `test_hand_built_rows_fold_verify_to_verify_ok`,
  `test_real_rows_fold_verify_to_verify_ok`.
- D6. A run with no control row is FLOWING. Traffic rows never
  move the machine. `test_verify_state_machine_properties.py`:
  `test_traffic_rows_do_not_move_the_machine`,
  `test_traffic_rows_interleaved_do_not_move_the_machine`,
  `test_random_row_soup_never_leaves_the_states`.
- D7. Every state is reachable from FLOWING. Every transition is
  exercised and lands on its target. Every state can return to
  FLOWING. An unknown event leaves the state unchanged. An invalid
  state raises. `test_verify_state_machine_properties.py`, 19
  tests, including property walks.
- D8. The next-step words follow state and verdict.
  `test_bench_verify_fold.py`:
  `test_next_step_describes_verify_ok`. UNCOVERED part:
  `status_word` and `claims_rollup` appear in no test file. The
  Status cell words and the claims rollup need new
  characterisation tests.

## E. Gate order, cap, rate, pause, override

- E1. Gate order on both paths: red gate, allowlist, redirect
  re-target, cap, rate, pause, override-pause, forward.
  `test_bench_allowlist_rate_limit.py`:
  `test_zz_connect_gate_order_and_per_destination`,
  `test_refusal_precedence_and_attempt_numbers`.
  `test_bench_plain_http.py`:
  `test_gates_pause_and_cap_on_plain_http`.
- E2. Red gate first: after the red button, no new tunnel or
  forward without a fresh human approval plus a fresh Verify. Old
  runs never restart on their own. `test_steer_red_button.py`,
  two tests. `test_bench_red_button_stops_states.py`, seven tests.
- E3. Allowlist: loopback only by default. A non-allowlisted
  destination is blocked: HTTP gets 403, a CONNECT tunnel never
  opens. Host spellings normalize: `0x7f.0.0.1`, `2130706433`,
  `0177.0.0.1`, `::ffff:127.0.0.1`, `127.1`, trailing dots, and
  mixed case match the same entry. A `host:port` entry matches
  only that exact port. IPv6 bracketed hosts reach the allowlist.
  `test_networking.py`: `test_ip_spellings_normalize_to_loopback`,
  `test_ip_spellings_allowed_non_loopback_blocked`,
  `test_allowlist_port_entry_with_ip_spelling`,
  `test_ipv6_bracketed_host_header_reaches_allowlist`.
  `test_bench_allowlist_rate_limit.py`:
  `test_host_port_allowlist_entry_both_paths`.
  `test_m4.py`: `_allowlisted_forwarded_200_trace_preserved`,
  `_http_non_allowlisted_blocked_403_not_forwarded_no_secrets`,
  `_connect_non_allowlisted_blocked_no_tunnel`,
  `_ipv6_loopback_allowed_not_403`.
- E4. Post-redirect allowlist re-check: plain HTTP re-checks the
  new destination and refuses 403 when it is no longer
  allowlisted (`proxy.py`, `_handle`). CONNECT does not re-check
  and trusts the check at redirect time. UNCOVERED: no test
  covers the HTTP re-check, and no test covers the CONNECT
  asymmetry. Both need new characterisation tests. Note the Mars
  Stage 2 host-alias bug lives next to this behavior and stays out
  of scope.
- E5. Cap: block at 100 percent. The journal row comes first, live
  tunnels are cut second, then the request is refused with 503.
  Warn once at 80 percent, rounded to cents. The warn does not
  stop the run. Unblock flows again. A cap lift leaves old runs
  stopped. Cap and override together hold. Cap beats rate.
  `test_steer_spend_caps.py`:
  `test_spend_cap_warns_80_blocks_100`,
  `test_warn_threshold_rounds_to_cents`.
  `test_bench_spend_cap_override.py`, seven tests.
  `test_bench_plain_http.py`:
  `test_cap_warns_once_across_the_band_plain_http`,
  `test_cap_warn_and_block_on_connect`,
  `test_warn_threshold_rounds_to_cents`.
- E6. Rate limit: 100 per 10 seconds per destination, sliding
  window. Over the limit gets 429, then recovers after the window.
  The limit is per destination: one destination's burst does not
  block another. `test_bench_allowlist_rate_limit.py`:
  `test_connect_rate_limit_then_recovers`,
  `test_rate_limit_is_per_destination`.
  `test_m4.py`:
  `test_burst_429_rate_limited_then_recovers_after_pause`.
- E7. Pause: cuts only that run's live tunnel. The journal row
  names the live destination, and the row is written before the
  cut. A pause that lands while a tunnel is connecting cuts it
  instead of opening it. A pause in the setup window leaves the
  tunnel dead. `test_steer_pause_one_run.py`.
  `test_bench_properties.py`:
  `test_pause_row_names_live_destination`,
  `test_pause_journals_before_cutting`,
  `test_cut_tunnel_carries_no_more_bytes`.
  `test_bench_pause_flag_race.py`,
  `test_bench_pause_flag_race_dest.py`,
  `test_bench_setup_window_pause_dest.py`,
  `test_bench_setup_window_race.py`.
- E8. Override: a pause action on a network cuts only that
  network. Override and cap together hold.
  `test_steer_network_override.py`:
  `test_override_pause_cuts_only_that_network`.
  `test_bench_spend_cap_override.py`:
  `test_cap_and_override_together`,
  `test_override_cut_close_row`.
- E9. Retry gate: a retry is blocked until a fresh Verify lands
  after a pause, a redirect, or a red-button approval. A stopped
  run retries as stopped. A pause is forgotten on resume. A
  redirect stays, and the Verify stamp stays with it, so later
  retries keep working until the next redirect.
  `test_bench_pause_then_redirect.py`,
  `test_bench_redirect_then_pause.py`,
  `test_bench_red_button_stops_states.py`,
  `test_devtool_verify_button.py`.
- E10. Attempt numbering: a request is numbered only once it will
  actually be forwarded. A blocked arrival does not consume an
  attempt number. Duplicate explicit numbers are distinguished.
  `test_bench_allowlist_rate_limit.py`:
  `test_refusal_precedence_and_attempt_numbers`.
  `test_m4.py`:
  `test_blocked_arrival_does_not_consume_attempt_number`.
  `test_proxy.py`:
  `test_duplicate_explicit_numbers_are_distinguished`,
  `test_malformed_then_allowed_logs_attempts_1_1`.
- E11. Refusal precedence: red gate beats allowlist beats cap
  beats rate beats pause beats override. One refusal per request,
  with the first gate's reason. `test_bench_allowlist_rate_limit.py`:
  `test_refusal_precedence_and_attempt_numbers`.
- E12. Outcome accounting reconciles: allowed plus blocked plus
  rate-limited plus other equals total attempts.
  `test_bench_properties.py`:
  `test_outcome_counts_always_reconcile`.
  `test_bench_outcome_accounting.py`:
  `test_mixed_journal_reconciles_and_prices_right`.
- E13. Cost: blocked, rate-limited, paused, redirected, stopped,
  verified, and warned rows cost $0.00. A nonzero recorded cost
  always wins. Loopback is $0.00. Anything else stays Unverified,
  never guessed. A control row costs $0.00. `test_cost.py`, ten
  tests. `test_bench_outcome_accounting.py`:
  `test_stopped_rows_cost_nothing`,
  `test_rate_limited_rows_cost_nothing`,
  `test_unknown_destination_stays_unverified`.

## F. Journal, trace, and relay plumbing

- F1. Trace ids: a received trace id is preserved, never injected
  downstream. A generated trace is forwarded and logged. Control
  headers (`X-Task-Number`, `X-Strategy`) are stripped, never
  forwarded. No secrets or bodies reach the journal.
  `test_proxy.py`: `test_generated_trace_is_forwarded_and_logged`,
  `test_existing_trace_kept_unchanged_and_retry_grouping`,
  `test_secrets_and_bodies_never_logged`,
  `test_control_headers_stripped_but_trace_forwarded`.
  `test_trace_propagation.py`, three tests.
- F2. CONNECT is a raw byte relay: one honest row per tunnel.
  Bytes are counted, never inspected. No TLS decryption. A
  failed connect is 502 plus a zero-byte row. An idle tunnel times
  out and logs failure. `test_connect.py`, four tests.
  `test_networking.py`: `test_connect_tunnel_is_one_honest_row`.
- F3. Malformed framing is refused, never forwarded: duplicate
  Content-Length gets 400. Content-Length plus chunked gets 400.
  Unsupported transfer coding gets 501. An oversized body gets
  413. A request line or headers too big get 400. A malformed
  host or port gets 400 with a log row. `test_proxy.py`,
  `test_networking.py`, `test_bench_plain_http.py`.
- F4. Relay timeout: the setter accepts in-bounds values and
  journals first. It refuses out-of-bounds and bad values. It
  accepts a float and a numeric string.
  `test_relay_timeout_control.py`, six tests.
- F5. Database: many threads share one connection. Concurrent
  stamps stay inside the lock and ordered. Two processes migrate
  a pre-M4 database cleanly. The default database path is
  absolute beside the proxy and ignores the working directory.
  Frozen-exe paths resolve to the project database or the exe
  directory. `test_db_threading.py`, `test_db_migration.py`,
  `test_db_path.py`.
- F6. API: health, traces newest first with a limit, trace detail
  plus 404, stats, and new rows appear on the next read.
  `test_api.py`, six tests.

## Counts

- Behaviors listed: 63.
- UNCOVERED: 7. A1 and A2 (absence-proof for proxy, api, db),
  A11 (shell starts with `devpanel` absent), A12 (library with
  `devpanel.states` absent), D4 in part (redirect refused for a
  non-human reason), D8 in part (`status_word`, `claims_rollup`),
  E4 (HTTP post-redirect re-check and the CONNECT asymmetry).
- The seven uncovered items are the ones that need new
  characterisation tests first. A11 is the only one that fails on
  the old code by design: the shell cannot start without the dev
  panel today, and the split is what fixes it.

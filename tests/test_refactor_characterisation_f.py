"""Characterisation, group F: journal, trace, and relay plumbing.

Group F is fully covered by named tests already, so this file adds
no behavior tests. It pins the coverage map itself: every behavior
F1 to F6 names its test file, and the named test functions exist.
If the refactor orphans a plumbing test, this map test fails first.

No source file changes. No existing test changes. One file per
behavior group A to F.
"""

import ast
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))

# Every group F behavior and the file that proves it.
COVERAGE = {
    "test_proxy.py": [
        "test_generated_trace_is_forwarded_and_logged",
        "test_existing_trace_kept_unchanged_and_retry_grouping",
        "test_secrets_and_bodies_never_logged",
        "test_control_headers_stripped_but_trace_forwarded",
    ],
    "test_trace_propagation.py": [
        "test_explicit_trace_carried_across_both_legs_no_secrets",
        "test_generated_trace_carried_on_second_leg",
        "test_second_task_gets_different_trace",
    ],
    "test_connect.py": [
        "test_tunnel_forwards_bytes_and_logs_metadata_only",
        "test_generated_trace_returned_and_failed_tunnel_logged",
        "test_idle_tunnel_times_out_and_logs_failure",
        "test_tunnel_idle_under_configured_relay_timeout_survives_and_forwards",
    ],
    "test_networking.py": [
        "test_ip_spellings_normalize_to_loopback",
        "test_ip_spellings_allowed_non_loopback_blocked",
        "test_allowlist_port_entry_with_ip_spelling",
        "test_ipv6_bracketed_host_header_reaches_allowlist",
        "test_connect_tunnel_is_one_honest_row",
    ],
    "test_bench_plain_http.py": [],
    "test_relay_timeout_control.py": [
        "test_setter_accepts_value_in_bounds_and_journals_first",
        "test_setter_refuses_out_of_bounds_and_bad_values",
        "test_setter_accepts_float_and_numeric_string",
    ],
    "test_db_threading.py": [
        "test_many_threads_share_one_connection",
        "test_concurrent_stamps_stay_inside_lock_and_ordered_with_id",
    ],
    "test_db_migration.py": [
        "test_two_processes_migrate_pre_m4_db_cleanly",
    ],
    "test_db_path.py": [
        "test_default_db_is_absolute_beside_proxy",
        "test_default_db_ignores_working_directory",
        "test_frozen_exe_in_dist_uses_project_db",
        "test_frozen_exe_elsewhere_uses_exe_dir",
    ],
    "test_api.py": [
        "test_health",
        "test_traces_newest_first",
        "test_traces_limit",
        "test_trace_detail_and_404",
        "test_stats",
        "test_new_rows_appear_on_next_read",
    ],
}


def _defined_tests(path):
    with open(path, encoding="utf-8") as handle:
        tree = ast.parse(handle.read())
    funcs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.add(node.name)
    return funcs


class GroupFCoverageTest(unittest.TestCase):
    """F1 to F6: every named plumbing test still exists."""

    def test_group_f_coverage_map_holds(self):
        for filename, names in COVERAGE.items():
            with self.subTest(filename=filename):
                path = os.path.join(TESTS_DIR, filename)
                self.assertTrue(os.path.isfile(path), f"missing test file: {filename}")
                defined = _defined_tests(path)
                for name in names:
                    self.assertIn(name, defined, f"{filename} lost test {name}")

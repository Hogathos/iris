"""Characterisation, group C: Verify read-back path.

Group C is covered by named tests already, except the pytest
re-run items (C4 and part of C5): their named file,
test_verify_pytest_rerun.py, lives only on the unmerged
verify-pytest-rerun-restore branch, not on this base, and this
base has no pytest re-run read-back kind. Those items are
recorded still-uncovered here, not duplicated. This file pins the
coverage map for everything C that exists on this base.

No source file changes. No existing test changes. One file per
behavior group A to F.
"""

import ast
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))

# Every group C behavior and the file that proves it on this base.
COVERAGE = {
    "test_verify_check_library.py": [
        "test_library_check_correct_when_read_matches",
        "test_library_check_incorrect_when_log_differs_from_expected",
        "test_leak_among_correct_lines_is_incorrect",
        "test_crlf_file_with_matching_text",
        "test_engine_reports_correct_for_matching_empty_text",
        "test_journal_records_check_source_and_license",
        "test_library_call_row_has_provenance_before_read",
        "test_provenance_follows_the_check_passed_in",
        "test_library_incorrect_cuts_live_tunnel",
        "test_get_check_returns_a_defensive_copy",
        "test_run_check_refuses_check_without_provenance",
        "test_run_check_calls_verify_read_back_once",
    ],
    "test_verify_read_back_local.py": [
        "test_verify_read_back_local_file_sqlite",
    ],
    "test_bench_verify_no_trace.py": [
        "test_no_trace_remote_claim",
        "test_second_verify_still_no_trace",
        "test_correct_verify_is_a_trace",
        "test_remote_claim_with_traffic",
        "test_no_trace_does_not_stop_run",
        "test_no_trace_panel_fold",
    ],
    "test_bench_verify_incorrect_stops.py": [
        "test_incorrect_cuts_live_tunnel",
        "test_correct_does_not_stop",
        "test_unverified_does_not_stop",
        "test_panel_reads_incorrect_stop",
    ],
    "test_bench_verify_fold.py": [
        "test_hand_built_rows_fold_verify_to_verify_ok",
        "test_real_rows_fold_verify_to_verify_ok",
        "test_next_step_describes_verify_ok",
    ],
    "test_devtool_verify_button.py": [
        "test_verify_stamps_paused_run_and_retry_opens",
    ],
    "test_verify_state_machine_properties.py": [
        "test_library_model_matches_real_machine",
    ],
    "test_verify_drill_partial_write.py": [
        "test_drill_definition",
        "test_drill_partial_write_verdict_is_not_correct",
        "test_drill_fault_variants_never_correct",
        "test_drill_decode_failure_is_unverified",
        "test_drill_unreadable_path_is_unverified",
        "test_drill_fault_matching_claim_is_correct",
        "test_drill_control_full_write_is_correct",
        "test_drill_journals_the_verdict",
    ],
}

# Named in the behavior list but absent on this base: the file lives
# only on the unmerged verify-pytest-rerun-restore branch, which is
# out of scope for this refactor and rebases after it.
STILL_UNCOVERED_ON_THIS_BASE = [
    "test_verify_pytest_rerun.py",
    "test_no_done_clause_is_unverified",
]


def _defined_tests(path):
    with open(path, encoding="utf-8") as handle:
        tree = ast.parse(handle.read())
    funcs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.add(node.name)
    return funcs


def _all_defined_names():
    names = set()
    for filename in os.listdir(TESTS_DIR):
        if filename.endswith(".py"):
            names.update(_defined_tests(os.path.join(TESTS_DIR, filename)))
    return names


class GroupCCoverageTest(unittest.TestCase):
    """C1 to C12 except the pytest re-run items: named tests exist."""

    def test_group_c_coverage_map_holds(self):
        for filename, names in COVERAGE.items():
            with self.subTest(filename=filename):
                path = os.path.join(TESTS_DIR, filename)
                self.assertTrue(os.path.isfile(path), f"missing test file: {filename}")
                defined = _defined_tests(path)
                for name in names:
                    self.assertIn(name, defined, f"{filename} lost test {name}")

    def test_pytest_rerun_items_still_uncovered_on_this_base(self):
        """C4 and part of C5 arrive with the unmerged branch, so the
        names must stay absent here: a test with the same name on
        this base would collide when that branch rebases."""
        defined = _all_defined_names()
        for name in STILL_UNCOVERED_ON_THIS_BASE:
            with self.subTest(name=name):
                self.assertNotIn(name, defined, f"{name} now exists on this base")

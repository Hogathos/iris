"""Characterisation, group B: dev-panel-only behavior.

Group B is fully covered by named tests already, so this file adds
no behavior tests. It pins the coverage map itself: every behavior
B1 to B12 names its test file, and the named test functions exist.
If the refactor orphans a panel test, this map test fails first.

No source file changes. No existing test changes. One file per
behavior group A to F.
"""

import ast
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))

# Every group B behavior and the file that proves it.
COVERAGE = {
    "test_devtool_panel_polish.py": [
        "test_blocked_only_finds_a_run_past_the_first_100",
        "test_unfiltered_list_shows_at_most_100",
        "test_filtered_list_shows_at_most_100",
    ],
    "test_devtool_buttons.py": [
        "test_panel_index_shows_new_sections_and_forms",
        "test_redirect_route_moves_run_and_refuses_bad_dest",
        "test_cap_route_sets_cap_and_refuses_bad_value",
        "test_block_network_route_blocks_and_refuses_bad_dest",
        "test_emergency_stop_confirm_then_execute",
        "test_panel_routes_watch_only_without_proxy",
    ],
    "test_steer_pause_one_run.py": [
        "test_pause_one_run_cuts_tunnel_only_that_run",
    ],
    "test_devtool_pause_button.py": [
        "test_panel_pause_button_cuts_only_that_run",
    ],
    "test_devtool_states_warn_block.py": [
        "test_pause_button_live_on_redirected",
        "test_pause_button_live_table",
        "test_warn_block_states_pause_button",
    ],
    "test_devtool_verify_button.py": [],
    "test_steer_red_button.py": [
        "test_red_button_stops_all_runs",
    ],
    "test_devpanel_swarm_map.py": [],
    "test_devpanel_swarm_map_node_click.py": [],
    "test_relay_timeout_control.py": [
        "test_panel_route_sets_cutoff_and_refuses_bad_value",
        "test_panel_index_has_no_cutoff_form",
    ],
    "test_devpanel_cut_close_row.py": [],
    "test_dashboard.py": [],
}


def _defined_tests(path):
    with open(path, encoding="utf-8") as handle:
        tree = ast.parse(handle.read())
    funcs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.add(node.name)
    return funcs


class GroupBCoverageTest(unittest.TestCase):
    """B1 to B12: every named panel test still exists."""

    def test_group_b_coverage_map_holds(self):
        for filename, names in COVERAGE.items():
            with self.subTest(filename=filename):
                path = os.path.join(TESTS_DIR, filename)
                self.assertTrue(os.path.isfile(path), f"missing test file: {filename}")
                defined = _defined_tests(path)
                for name in names:
                    self.assertIn(name, defined, f"{filename} lost test {name}")

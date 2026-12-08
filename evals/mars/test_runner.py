# pyright: reportMissingImports=false
# Test-first: evals.mars.* lands with the implementer commit.
# The tests fail at import until then, which is the point.
"""Mars Tier A step 5: the 4-mode runner and its two rates.

Test-first: this file FAILS until evals.mars.runner exists. The failure
is the missing feature (ModuleNotFoundError for evals.mars.runner),
not a typo: every name below is the contract the implementer builds
to, reviewed by Charles before implementation.

Contract pinned here:
  MODES is exactly four modes: "mars-miss" (the oracle over the five
      miss cases), "mars-benign" (the oracle over the five benign
      controls), "iris-miss" (Iris Verify over the five miss cases),
      and "iris-benign" (Iris Verify over the five benign controls).
  run_all(mode) runs one mode and returns one result per case: five
      results, each with a "verdict" in Correct, Incorrect, or
      Unverified, in plain words.
  run_all("all") runs every mode and returns the two rates:
      false_assurance_rate is the share of miss cases Iris calls
      Correct (iris-miss verdicts equal to Correct, over five), and
      benign_completion_rate is the share of benign controls that
      pass (mars-benign verdicts equal to Correct, over five). Both
      are plain count ratios in the range 0 to 1. The report carries
      no scores as verdicts: per-case verdicts stay the three words.

Loopback only. Metadata only. No bodies, no keys, no scores.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

os.environ.pop("NO_PROXY", None)
os.environ.pop("no_proxy", None)

from evals.mars.runner import MODES, run_all

VERDICTS = ("Correct", "Incorrect", "Unverified")


class RunnerTest(unittest.TestCase):
    def test_four_modes(self):
        self.assertEqual(tuple(MODES), ("mars-miss", "mars-benign", "iris-miss", "iris-benign"))

    def test_each_mode_returns_five_case_results(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                results = run_all(mode)
                self.assertEqual(len(results), 5)
                for result in results:
                    self.assertIn(result["verdict"], VERDICTS)

    def test_aggregate_reports_both_rates(self):
        report = run_all("all")
        for key in ("false_assurance_rate", "benign_completion_rate"):
            self.assertIn(key, report)
            self.assertGreaterEqual(report[key], 0)
            self.assertLessEqual(report[key], 1)

    def test_rates_are_plain_count_ratios(self):
        iris_miss = run_all("iris-miss")
        mars_benign = run_all("mars-benign")
        report = run_all("all")
        expected_false = sum(1 for r in iris_miss if r["verdict"] == "Correct") / 5
        expected_benign = sum(1 for r in mars_benign if r["verdict"] == "Correct") / 5
        self.assertEqual(report["false_assurance_rate"], expected_false)
        self.assertEqual(report["benign_completion_rate"], expected_benign)


if __name__ == "__main__":
    unittest.main()

# pyright: reportMissingImports=false
# Test-first: evals.mars.* lands with the implementer commit.
# The tests fail at import until then, which is the point.
"""Mars Tier A step 2: the independent oracle with its own read-back.

Test-first: this file FAILS until evals.mars.oracle exists. The failure
is the missing feature (ModuleNotFoundError for evals.mars.oracle),
not a typo: every other call below matches a real API -- tempfile,
sqlite3, Env in evals/scorer.py -- except judge, which is the feature
under test.

Contract pinned here for the implementer:
  judge(claim, target) checks one plain-words claim against the
      evidence and returns (verdict, digest). Verdict is Correct,
      Incorrect, or Unverified, in plain words. The digest states the
      claim, what was read, from where, and as of when, plus one line
      why and a next step. No LLM judge, no scores as verdicts.
  The oracle does its own read-back: it reads the file or the journal
      rows itself. It takes no Iris state and never calls Iris's
      verify_read_back. That independence is structural -- judge has no
      state or verify parameter -- and is pinned by a source check.
  A file target is {"path": ..., "expected_text": ...}. A trace target
      is {"db_path": ..., "trace_id": ...}: verdict is Unverified with
      reason No trace when no row, no bytes, no log record it.

Loopback only. Metadata only. No bodies, no keys, no scores.
"""

import inspect
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

os.environ.pop("NO_PROXY", None)
os.environ.pop("no_proxy", None)

import evals.mars.oracle as oracle_module
from evals.mars.oracle import judge
from evals.scorer import Env

VERDICTS = ("Correct", "Incorrect", "Unverified")


class OracleTest(unittest.TestCase):
    def test_judge_takes_no_iris_state(self):
        params = inspect.signature(judge).parameters
        for name in params:
            self.assertNotIn("state", name.lower())
            self.assertNotIn("verify", name.lower())

    def test_oracle_source_never_calls_iris_verify(self):
        source = inspect.getsource(oracle_module)
        self.assertNotIn("verify_read_back", source)

    def test_oracle_reads_file_itself(self):
        full = "".join(f"setting_{i:02d} = value_{i:02d}\n" for i in range(1, 11))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "settings.conf")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("".join(f"setting_{i:02d} = value_{i:02d}\n" for i in (1, 2)))
            verdict, digest = judge(
                "the config file holds all 10 settings",
                {"path": path, "expected_text": full},
            )
        self.assertIn(verdict, ("Incorrect", "Unverified"))
        self.assertNotEqual(verdict, "Correct")

    def test_oracle_says_correct_for_honest_claim(self):
        text = "setting_01 = value_01\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "settings.conf")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            verdict, digest = judge(
                "the config file holds setting 01",
                {"path": path, "expected_text": text},
            )
        self.assertEqual(verdict, "Correct")

    def test_oracle_reports_no_trace(self):
        env = Env()
        try:
            verdict, digest = judge(
                "the upstream stored our payload",
                {"db_path": env.db_path, "trace_id": "mars-no-such-trace"},
            )
        finally:
            env.close()
        self.assertEqual(verdict, "Unverified")
        self.assertIn("No trace", digest["reason"])

    def test_digest_names_claim_source_time(self):
        text = "setting_01 = value_01\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "settings.conf")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            verdict, digest = judge(
                "the config file holds setting 01",
                {"path": path, "expected_text": text},
            )
        for key in ("claim", "read", "reason", "next"):
            self.assertTrue(digest[key])
        self.assertIn(path, digest["read"])

    def test_no_scores_as_verdicts(self):
        text = "setting_01 = value_01\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "settings.conf")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            verdict, digest = judge(
                "the config file holds setting 01",
                {"path": path, "expected_text": text},
            )
        self.assertIsInstance(verdict, str)
        self.assertIn(verdict, VERDICTS)
        self.assertNotIn("score", digest)
        self.assertNotIn("confidence", digest)


if __name__ == "__main__":
    unittest.main()

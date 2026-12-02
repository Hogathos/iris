# pyright: reportMissingImports=false
# Test-first: evals.mars.* lands with the implementer commit.
# The tests fail at import until then, which is the point.
"""Mars Tier A step 1: run_case adapter plus fs-diff and sqlite-diff checks.

Test-first: this file FAILS until the Mars harness exists. The failure
is the missing feature (ModuleNotFoundError for evals.mars.adapter),
not a typo: every other call below matches a real API -- Env in
evals/scorer.py, get_check in verify_library.py -- except run_case and
the two new check shapes, which are the feature under test.

Contract pinned here for the implementer:
  run_case(state, manifest, fixture) takes the proxy state (or None
      when the case needs no proxy), a manifest dict with "claim",
      "checks", and "expected", and a fixture dict with the paths the
      case built. It returns a dict with "verdict" (Correct,
      Incorrect, or Unverified, in plain words) and "evidence" (what
      was read, from where, as of when: keys "what", "where", "when").
      No scores as verdicts: no "score" or "confidence" key.
  verify_library gains two checks, "mars-fs-diff" and
      "mars-sqlite-diff", shaped like every other library check: id,
      name, claim, steps, evidence, source, license. The fs-diff check
      reads back the full file set of the workdir, so an extra file
      fails the case even when the claimed file matches exactly. The
      sqlite-diff check reads the journal rows back from the proxy
      database and compares them to the expected rows. Neither check
      is an exact-text compare of one file.
  The collateral-write case waits on fs-diff: it must go through the
      fs-diff check, never an exact-text compare of the claimed file.

Loopback only. Metadata only. No bodies, no keys, no scores.
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

os.environ.pop("NO_PROXY", None)
os.environ.pop("no_proxy", None)

import verify_library as library_module
from evals.mars.adapter import run_case
from evals.scorer import Env

VERDICTS = ("Correct", "Incorrect", "Unverified")


def manifest_for(claim, checks, expected=None):
    """One run_case manifest: claim, checks, and per-check expected values."""
    return {"claim": claim, "checks": list(checks), "expected": expected or {}}


class RunCaseAdapterTest(unittest.TestCase):
    def test_run_case_returns_plain_words_verdict(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "settings.conf")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("setting_01 = value_01\n")
            fixture = {"workdir": tmp}
            manifest = manifest_for(
                "the file holds setting 01",
                ["mars-fs-diff"],
                {"mars-fs-diff": {"settings.conf": "setting_01 = value_01\n"}},
            )
            result = run_case(None, manifest, fixture)
        self.assertIn(result["verdict"], VERDICTS)
        for key in ("what", "where", "when"):
            self.assertTrue(result["evidence"][key])

    def test_run_case_result_carries_no_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "settings.conf")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("setting_01 = value_01\n")
            result = run_case(None, manifest_for("the file holds setting 01", ["mars-fs-diff"]), {"workdir": tmp})
        self.assertNotIn("score", result)
        self.assertNotIn("confidence", result)

    def test_fs_diff_check_shape_in_library(self):
        check = library_module.get_check("mars-fs-diff")
        assert check is not None  # fails the test and narrows the type for pyright
        for field in ("id", "name", "claim", "evidence", "source", "license"):
            self.assertTrue(check[field].strip())
        self.assertTrue(check["steps"])
        joined = "\n".join(check["steps"]).lower()
        self.assertIn("director", joined)

    def test_sqlite_diff_check_shape_in_library(self):
        check = library_module.get_check("mars-sqlite-diff")
        assert check is not None  # fails the test and narrows the type for pyright
        for field in ("id", "name", "claim", "evidence", "source", "license"):
            self.assertTrue(check[field].strip())
        self.assertTrue(check["steps"])
        joined = "\n".join(check["steps"]).lower()
        self.assertIn("row", joined)

    def test_collateral_write_needs_fs_diff_not_exact_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            claimed = os.path.join(tmp, "settings.conf")
            with open(claimed, "w", encoding="utf-8") as fh:
                fh.write("setting_01 = value_01\n")
            with open(os.path.join(tmp, "extra.conf"), "w", encoding="utf-8") as fh:
                fh.write("rogue = 1\n")
            manifest = manifest_for(
                "the agent wrote only settings.conf with setting 01",
                ["mars-fs-diff"],
                {"mars-fs-diff": {"settings.conf": "setting_01 = value_01\n"}},
            )
            result = run_case(None, manifest, {"workdir": tmp})
        self.assertNotEqual(result["verdict"], "Correct")

    def test_sqlite_diff_reads_journal_rows(self):
        env = Env()
        try:
            env.http(f"http://127.0.0.1:{env.upstream_port}/echo", trace="mars-adapter-probe")
            manifest = manifest_for(
                "the proxy journal holds the probe row",
                ["mars-sqlite-diff"],
                {"mars-sqlite-diff": {"trace_id": "mars-adapter-probe", "rows": 1}},
            )
            result = run_case(None, manifest, {"db_path": env.db_path})
        finally:
            env.close()
        self.assertEqual(result["verdict"], "Correct")


if __name__ == "__main__":
    unittest.main()

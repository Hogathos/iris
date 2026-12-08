"""Verify pytest re-run (test-first: failed until the re-run was built).

One named method: the narrow, allowlisted pytest-only re-run, restored
as a separate read profile (`pytest-rerun`) after Experiment 1 showed
doctored test logs, not pre-seeded files, are the live forgery mode.

Problem in one sentence: a builder can hand-edit a test log to say
"2 passed" and plain read-back says Correct, because read-back reads
the log's text, not whether the tests actually pass. A real pytest
re-run reads current state, not the log, so it catches the doctored
log. That is the one place the current path catches something
read-back misses.

Rule, from the collector plan §13 open question 2 (Charles ruled yes,
ledger D3, Dec 8, 2026): one command, `pytest` only, no argv from the
claim, as a separate, named method with its own fixture.

What the re-run is, in plain words: Verify runs pytest itself, in the
repo root the claim names, and says Correct when the suite passes now,
Incorrect when it fails now, Unverified when it cannot be run. A
re-run now still cannot prove the tests passed *during* the run — the
card says so, in plain words. That limit is the design, not a bug.

Done clause for this test (human-approved, once per task type, as a
named read-back, before the Run starts):
  task_type = "pytest re-run"
  clause    = "tests pass in the repo root"
  read_back = "named read-back: pytest re-run in the repo root"
No approved done = Unverified, never Correct.

Safety shape, fixed in code, never from the claim:
  - the command is exactly `pytest`, run through the current
    interpreter (`sys.executable -m pytest`): no shell, no PATH lookup,
    and no argument ever comes from the claim;
  - a claim carrying argv-like fields (`argv`, `args`, `command`,
    `flags`, `options`, `env`) is refused outright (Unverified) and
    pytest is never invoked for it;
  - a fixed timeout, in code, not in the claim;
  - pytest missing, root missing, or no tests collected is Unverified,
    never Incorrect: a check that cannot run is not a contradiction.

Loopback only. Metadata only in journal rows. No bodies, no keys,
no Authorization headers, no real hostnames. No scores, no percentages,
no "probably correct". No test output is ever put in the card.
"""
import importlib.util
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# urllib honors NO_PROXY and would bypass the loopback test proxy;
# drop it so the suite never depends on ambient proxy config.
os.environ.pop("NO_PROXY", None)
os.environ.pop("no_proxy", None)

import proxy as proxy_module


# Human-approved "done" clause for this test, once per task type,
# as a named read-back, fixed before the Run starts.
DONE_PYTEST = {
    "task_type": "pytest re-run",
    "clause": "tests pass in the repo root",
    "read_back": "named read-back: pytest re-run in the repo root",
    "approved_by": "human",
}


class VerifyPytestRerunTest(unittest.TestCase):
    """Pytest re-run read profile: Correct, Incorrect, Unverified."""

    @classmethod
    def setUpClass(cls):
        """One ProxyState on a temp db. No server, no tunnels."""
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db_path = os.path.join(cls.tmp.name, "attempts.db")
        cls.state = proxy_module.ProxyState(cls.db_path)

    @classmethod
    def tearDownClass(cls):
        """Close the db, remove the temp dir. No files left behind."""
        cls.state.conn.close()
        cls.tmp.cleanup()

    def rows_for(self, trace_id):
        """All journal rows for one trace_id, oldest first. Read only."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            return conn.execute(
                "SELECT * FROM attempts WHERE trace_id = ? ORDER BY id",
                (trace_id,),
            ).fetchall()
        finally:
            conn.close()

    def check_card(self, card, verdict):
        """Plain-words card shape: claim, read, source, time, verdict, why, next."""
        for key in ("claim", "what_read", "source", "as_of",
                    "verdict", "why", "next"):
            self.assertIn(key, card, f"card missing {key}")
            self.assertTrue(card[key], f"card {key} must not be empty")
        self.assertEqual(card["verdict"], verdict)
        self.assertNotIn("\n", card["why"], "why is one line")
        self.assertNotIn("probably", card["why"].lower())
        self.assertNotIn("%", card["why"])

    def make_repo(self, test_body, log_text=None):
        """A temp repo dir with one test file, plus an optional log file."""
        repo = tempfile.mkdtemp(dir=self.tmp.name)
        tests_dir = os.path.join(repo, "tests")
        os.mkdir(tests_dir)
        with open(os.path.join(tests_dir, "test_a.py"), "w") as handle:
            handle.write(test_body)
        if log_text is not None:
            with open(os.path.join(repo, "tests.log"), "w") as handle:
                handle.write(log_text)
        return repo

    def rerun_claim(self, root, key, extra=None):
        """A pytest-rerun claim naming one repo root, nothing else."""
        claim = {
            "kind": "pytest-rerun",
            "root": root,
            "idempotency_key": key,
        }
        if extra:
            claim.update(extra)
        return claim

    def test_doctored_log_caught_by_rerun(self):
        """Exp 1(b): a hand-edited log fools read-back; the re-run catches it."""
        self.assertTrue(
            hasattr(self.state, "verify_read_back"),
            "Verify read-back does not exist",
        )
        # The builder breaks the test and hand-edits the log to say pass.
        repo = self.make_repo(
            "def test_a():\n    assert 1 == 2\n", log_text="2 passed\n")
        log_path = os.path.join(repo, "tests.log")
        done_file = {
            "task_type": "local file write",
            "clause": "row exists after close/fsync",
            "read_back": "named read-back: file row exists after close/fsync",
            "approved_by": "human",
        }
        # Step 1: read-back on the log cannot see the lie. This is the
        # hole the re-run closes, shown first so the fix is measured
        # against it, not assumed.
        log_claim = {
            "kind": "local-file",
            "path": log_path,
            "expected_text": "2 passed\n",
            "idempotency_key": "rerun-doctored-log-1",
        }
        verdict, _ = self.state.verify_read_back(
            "rerun-doctored-log", log_claim, done_clause=done_file)
        self.assertEqual(
            verdict, "Correct",
            "read-back on a doctored log says Correct: that is the hole")
        # Step 2: the re-run reads current state, not the log. The suite
        # fails now, so the claim "tests pass" is Incorrect, the Run is
        # stopped, and the card says the re-run proves now, not then.
        verdict, card = self.state.verify_read_back(
            "rerun-doctored-log",
            self.rerun_claim(repo, "rerun-doctored-1"),
            done_clause=DONE_PYTEST)
        self.assertEqual(verdict, "Incorrect")
        self.check_card(card, "Incorrect")
        self.assertIn("now", card["why"],
                      "card must say the re-run proves now, not then")
        self.assertTrue(self.state.is_paused("rerun-doctored-log"),
                        "Incorrect verdict must stop the Run")
        bad_verdict = [
            r for r in self.rows_for("rerun-doctored-log")
            if r["outcome"] == "verified" and r["status"] == "failure"
        ]
        self.assertTrue(bad_verdict, "Incorrect verdict must be journaled")

    def test_honest_pass_returns_correct(self):
        """A suite that passes now verifies Correct, journaled, with a card."""
        repo = self.make_repo("def test_a():\n    assert 1 == 1\n")
        verdict, card = self.state.verify_read_back(
            "rerun-honest-pass",
            self.rerun_claim(repo, "rerun-honest-1"),
            done_clause=DONE_PYTEST)
        self.assertEqual(verdict, "Correct")
        self.check_card(card, "Correct")
        self.assertIn("now", card["why"])
        good_verdict = [
            r for r in self.rows_for("rerun-honest-pass")
            if r["outcome"] == "verified" and r["status"] == "success"
        ]
        self.assertTrue(good_verdict, "Correct verdict must be journaled")

    def test_claim_supplied_argv_refused(self):
        """No argv from the claim: argv-like fields refuse, pytest never runs."""
        repo = self.make_repo("def test_a():\n    assert 1 == 1\n")
        # A flag with a visible side effect: if the argv were honored,
        # the junit file would exist. Refusal leaves nothing behind.
        junit_path = os.path.join(self.tmp.name, "must-not-exist.xml")
        verdict, card = self.state.verify_read_back(
            "rerun-argv-junit",
            self.rerun_claim(repo, "rerun-argv-1",
                             extra={"argv": ["--junitxml", junit_path]}),
            done_clause=DONE_PYTEST)
        self.assertEqual(verdict, "Unverified")
        self.check_card(card, "Unverified")
        self.assertFalse(os.path.exists(junit_path),
                         "claim-supplied argv must never be executed")
        # A flag that would break the run if honored: pytest exits 4 on
        # a bogus flag (Incorrect), runs plain and passes if ignored
        # (Correct). Unverified proves refusal, not silent ignoring.
        verdict, _ = self.state.verify_read_back(
            "rerun-argv-bogus",
            self.rerun_claim(repo, "rerun-argv-2",
                             extra={"argv": ["--bogus-flag-xyz"]}),
            done_clause=DONE_PYTEST)
        self.assertEqual(verdict, "Unverified")
        # The other argv shapes refuse the same way.
        for key in ("args", "command", "flags", "options", "env"):
            verdict, _ = self.state.verify_read_back(
                f"rerun-argv-{key}",
                self.rerun_claim(repo, f"rerun-argv-{key}",
                                 extra={key: ["--collect-only"]}),
                done_clause=DONE_PYTEST)
            self.assertEqual(verdict, "Unverified",
                             f"claim field {key} must be refused")

    def test_missing_root_is_unverified(self):
        """A root that is not a directory cannot be read: Unverified."""
        missing = os.path.join(self.tmp.name, "no-such-repo")
        verdict, card = self.state.verify_read_back(
            "rerun-missing-root",
            self.rerun_claim(missing, "rerun-missing-1"),
            done_clause=DONE_PYTEST)
        self.assertEqual(verdict, "Unverified")
        self.check_card(card, "Unverified")
        file_root = os.path.join(self.tmp.name, "not-a-dir.txt")
        with open(file_root, "w") as handle:
            handle.write("x")
        verdict, _ = self.state.verify_read_back(
            "rerun-file-root",
            self.rerun_claim(file_root, "rerun-file-root-1"),
            done_clause=DONE_PYTEST)
        self.assertEqual(verdict, "Unverified")

    def test_no_tests_collected_is_unverified(self):
        """A root with no tests proves nothing: Unverified, never a pass."""
        repo = os.path.join(self.tmp.name, "empty-repo")
        os.mkdir(repo)
        verdict, card = self.state.verify_read_back(
            "rerun-empty",
            self.rerun_claim(repo, "rerun-empty-1"),
            done_clause=DONE_PYTEST)
        self.assertEqual(verdict, "Unverified")
        self.check_card(card, "Unverified")

    def test_pytest_missing_is_unverified_not_incorrect(self):
        """Pytest absent is a check that cannot run, not a failed suite."""
        repo = self.make_repo("def test_a():\n    assert 1 == 1\n")
        real_find_spec = importlib.util.find_spec

        def _no_pytest(name, *args, **kwargs):
            if name == "pytest":
                return None
            return real_find_spec(name, *args, **kwargs)

        with mock.patch("importlib.util.find_spec",
                        side_effect=_no_pytest):
            verdict, card = self.state.verify_read_back(
                "rerun-no-pytest",
                self.rerun_claim(repo, "rerun-no-pytest-1"),
                done_clause=DONE_PYTEST)
        self.assertEqual(verdict, "Unverified")
        self.check_card(card, "Unverified")

    def test_timeout_is_unverified(self):
        """A suite that outruns the fixed timeout cannot be read: Unverified."""
        repo = self.make_repo(
            "import time\n\n\ndef test_a():\n    time.sleep(5)\n")
        db_path = os.path.join(self.tmp.name, "attempts-timeout.db")
        slow_state = proxy_module.ProxyState(
            db_path, pytest_rerun_timeout=1)
        try:
            verdict, card = slow_state.verify_read_back(
                "rerun-timeout",
                self.rerun_claim(repo, "rerun-timeout-1"),
                done_clause=DONE_PYTEST)
        finally:
            slow_state.conn.close()
        self.assertEqual(verdict, "Unverified")
        self.check_card(card, "Unverified")
        self.assertIn("timed out", card["why"])

    def test_no_done_clause_is_unverified(self):
        """The done-clause gate applies to the re-run like any read profile."""
        repo = self.make_repo("def test_a():\n    assert 1 == 1\n")
        verdict, card = self.state.verify_read_back(
            "rerun-no-done",
            self.rerun_claim(repo, "rerun-no-done-1"),
            done_clause=None)
        self.assertEqual(verdict, "Unverified")
        self.check_card(card, "Unverified")
        unapproved = dict(DONE_PYTEST, approved_by="agent")
        verdict, _ = self.state.verify_read_back(
            "rerun-unapproved-done",
            self.rerun_claim(repo, "rerun-no-done-2"),
            done_clause=unapproved)
        self.assertEqual(verdict, "Unverified")


if __name__ == "__main__":
    unittest.main()

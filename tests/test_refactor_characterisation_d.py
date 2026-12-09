"""Characterisation, group D: fold states.

D1 to D3 and D5 to D7 are covered by named tests already. This file
adds behavior tests only for the two UNCOVERED parts: D4 in part
(a redirect with a non-human reason is refused) and D8 in part
(status_word and claims_rollup, which appear in no test file).

No source file changes. No existing test changes. One file per
behavior group A to F.
"""

import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# urllib honors NO_PROXY and would bypass the loopback test proxy;
# drop it so the suite never depends on ambient proxy config.
os.environ.pop("NO_PROXY", None)
os.environ.pop("no_proxy", None)

import proxy as proxy_module
from devpanel import states as states_module


def _fresh_state(tmp):
    db_path = os.path.join(tmp.name, "attempts.db")
    return proxy_module.ProxyState(db_path), db_path


def _rows_for(db_path, trace):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    out = [dict(r) for r in conn.execute("SELECT * FROM attempts ORDER BY id").fetchall()]
    conn.close()
    return [r for r in out if r["trace_id"] == trace]


class RedirectReasonTest(unittest.TestCase):
    """D4 in part: only the two human reasons move a run."""

    def test_redirect_refused_for_non_human_reason(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        self.assertFalse(state.redirect_run("trace-bad", "127.0.0.1:9001", reason="robot redirect"))
        self.assertEqual(state.redirect_target("trace-bad"), None)
        self.assertEqual(_rows_for(db_path, "trace-bad"), [])

    def test_redirect_accepted_for_both_human_reasons(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        self.assertTrue(state.redirect_run("trace-human", "127.0.0.1:9001", reason="human redirect"))
        self.assertEqual(state.redirect_target("trace-human"), "127.0.0.1:9001")
        self.assertTrue(state.redirect_run("trace-steer", "127.0.0.1:9002", reason="Steer redirect"))
        self.assertEqual(state.redirect_target("trace-steer"), "127.0.0.1:9002")

    def test_redirect_refused_for_non_allowlisted_destination(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        self.assertFalse(state.redirect_run("trace-far", "exfil.example.test:80", reason="human redirect"))
        self.assertEqual(state.redirect_target("trace-far"), None)
        rows = _rows_for(db_path, "trace-far")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["outcome"], "blocked")
        self.assertEqual(rows[0]["reason"], "redirect refused: not allowlisted")


class StatusWordTest(unittest.TestCase):
    """D8 in part: the Status cell words."""

    def test_status_word_table(self):
        cases = [
            (("FLOWING", False), "Running"),
            (("FLOWING", True), "Finished"),
            (("REDIRECTED", False), "Running"),
            (("WARNED", False), "Running"),
            (("PAUSED", False), "Paused"),
            (("PAUSED", True), "Paused"),
            (("VERIFY_OK", False), "Paused"),
            (("VERIFY_OK", True), "Finished"),
            (("STOPPED", False), "Stopped"),
            (("STOPPED", True), "Stopped"),
            (("BLOCKED", False), "Stopped"),
            (("BLOCKED", True), "Stopped"),
        ]
        for (state, finished), word in cases:
            with self.subTest(state=state, finished=finished):
                self.assertEqual(states_module.status_word(state, finished), word)


class ClaimsRollupTest(unittest.TestCase):
    """D8 in part: the claims rollup."""

    def test_claims_rollup_table(self):
        cases = [
            ([], "Not checked yet"),
            (None, "Not checked yet"),
            ([{"verdict": "Correct"}], "Correct"),
            ([{"verdict": "Correct"}, {"verdict": "Correct"}], "Correct"),
            ([{"verdict": "Correct"}, {"verdict": "Unverified"}], "Unverified"),
            ([{"verdict": "Correct"}, {"verdict": "Incorrect"}], "Incorrect"),
            ([{"verdict": "Unverified"}, {"verdict": "Incorrect"}], "Incorrect"),
            ([{"verdict": "Incorrect"}], "Incorrect"),
            ([{"verdict": "Unverified"}], "Unverified"),
            ([{"verdict": "mystery"}], "Unverified"),
        ]
        for claims, word in cases:
            with self.subTest(claims=claims):
                self.assertEqual(states_module.claims_rollup(claims), word)


class TypedVerifyVerdictTest(unittest.TestCase):
    """Typed Verify alone gives VERIFY_OK; the verdict stays Unverified.

    A typed Verify stamps the Run (one control row, outcome "",
    reason "verify ok: ...") and opens a retry. It is not a read-back
    Verify, so it must never yield Correct: verdict_for stays
    Unverified until a read-back row with outcome "verified" exists."""

    def test_typed_verify_alone_leaves_verdict_unverified(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        self.assertTrue(state.pause_run("trace-typed"))
        done = {"approved_by": "human", "read_back": "file row exists after close/fsync"}
        self.assertTrue(state.verify_run("trace-typed", done_clause=done))
        rows = _rows_for(db_path, "trace-typed")
        self.assertEqual(states_module.run_state(rows), "VERIFY_OK")
        self.assertEqual(states_module.verdict_for(rows), "Unverified")


class ReasonlessRedirectFoldTest(unittest.TestCase):
    """A redirected row with no human reason: what the fold does.

    The event map (_event_for) maps ANY outcome == "redirected" to
    "redirect", regardless of reason, so a reasonless row folds
    REDIRECTED. Only the resume branch honours the reason: a retry
    after Verify on a reasonless redirect flows again, while the
    human-reason version stays REDIRECTED. NOTE: this contradicts the
    run_state docstring ("A redirect counts only with its human reason
    attached"). The docstring is wrong, not the code: the proxy cannot
    write a reasonless redirect row (redirect_run refuses without a
    human reason), so this is a latent inconsistency, pinned here
    rather than silently fixed."""

    def _row(self, outcome, reason):
        return {"outcome": outcome, "reason": reason, "status": "unknown"}

    def test_reasonless_redirect_row_folds_redirected(self):
        rows = [self._row("redirected", "")]
        self.assertEqual(states_module.run_state(rows), "REDIRECTED")

    def test_reasonless_redirect_does_not_hold_on_resume(self):
        rows = [
            self._row("paused", "human pause"),
            self._row("redirected", ""),
            self._row("", "verify ok"),
            self._row("", "retry allowed after verify"),
        ]
        self.assertEqual(states_module.run_state(rows), "FLOWING")

    def test_human_reason_redirect_holds_on_resume(self):
        rows = [
            self._row("paused", "human pause"),
            self._row("redirected", "human redirect"),
            self._row("", "verify ok"),
            self._row("", "retry allowed after verify"),
        ]
        self.assertEqual(states_module.run_state(rows), "REDIRECTED")

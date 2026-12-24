"""Closed-spec residual checks for TLA-004, TLA-009, and TLA-011.

Self-authored checks only. Each test fails on base c5142f5 (RED) and passes
on the successor commit (GREEN).

Loopback only. Metadata only in journal rows. No bodies, no keys, no real
hostnames. No external replay or verification-sink instruments.
"""

from __future__ import annotations

import os
import re
import sqlite3
import sys
import tempfile
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")
for _proxy_key in ("NO_PROXY", "no_proxy"):
    _seen = [p.strip() for p in os.environ.get(_proxy_key, "").split(",") if p.strip()]
    for _host in ("127.0.0.1", "localhost"):
        if _host not in _seen:
            _seen.append(_host)
    os.environ[_proxy_key] = ",".join(_seen)

import api as api_module
import db as db_module
import proxy as proxy_module
import run_states as states_module
from appmode import dashboard as dashboard_module
from appmode import shell as shell_module

DONE_FILE = {"approved_by": "human", "read_back": "file text after fsync"}
DONE_SQLITE = {"approved_by": "human", "read_back": "SELECT in a fresh transaction after COMMIT"}


def _app():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


def _fresh_state(tmp: tempfile.TemporaryDirectory):
    db_path = os.path.join(tmp.name, "attempts.db")
    return proxy_module.ProxyState(db_path), db_path


def _rows_for(db_path: str, trace_id: str) -> list[dict]:
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute("SELECT * FROM attempts WHERE trace_id = ? ORDER BY id", (trace_id,))]
    finally:
        conn.close()


def _panel_request(state=None, headers=None):
    app_state = types.SimpleNamespace(proxy_state=state, panel_token=None, panel_port=None)
    app = types.SimpleNamespace(state=app_state)
    return types.SimpleNamespace(app=app, headers=headers or {})


def _save_dashboard_globals(tc: unittest.TestCase) -> None:
    old_db = api_module.DB_PATH
    old_state = getattr(dashboard_module.app.state, "proxy_state", None)
    tc.addCleanup(setattr, api_module, "DB_PATH", old_db)
    tc.addCleanup(setattr, dashboard_module.app.state, "proxy_state", old_state)


class _FakeController:
    def __init__(self, db_path: str, proxy_state=None, panel_port: int = 8191, proxy_port: int = 8891):
        self.db_path = db_path
        self.proxy_state = proxy_state
        self.panel_port = panel_port
        self.proxy_port = proxy_port
        self.stopped = 0

    def panel_url(self, tier: str = "simple") -> str:
        return shell_module.panel_url(self.panel_port, tier)

    def stop(self) -> None:
        self.stopped += 1


class _FakeSeams:
    def pause(self, trace_id):
        return True

    def verify(self, trace_id, read_back):
        return True

    def red_button(self):
        return True

    def set_watching(self, on):
        return True

    def redirect(self, trace_id, dest):
        return True

    def allow_place(self, dest):
        return True


def _make_window(tc: unittest.TestCase, db_path: str, proxy_state=None):
    _app()
    controller = _FakeController(db_path, proxy_state=proxy_state)
    window = shell_module.IrisWindow(controller, seams=_FakeSeams())
    window._show_dashboard()
    tc.addCleanup(window.close)
    return window


def _row_for_trace(html_body: str, trace_id: str) -> str:
    match = re.search(rf"<tr>(?:(?!<tr>|</tr>).)*?/runs/{re.escape(trace_id)}(?:(?!</tr>).)*?</tr>", html_body, flags=re.S)
    assert match is not None, f"Row for trace {trace_id} not found in HTML"
    return match.group(0)


def _paused_tooltip(row_html: str) -> str:
    match = re.search(r'<span title="([^"]*)">Paused</span>', row_html)
    assert match is not None, f"Paused tooltip span not found in row: {row_html!r}"
    return match.group(1)


class TestimonyResidualsTest(unittest.TestCase):
    # ------------------------------------------------------------------
    # Item 1 — TLA-004: claim capture at the check boundary
    # ------------------------------------------------------------------
    def test_tla_004_claim_captured_before_use_immune_to_during_insert_mutation(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, _db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        target_file = os.path.join(tmp.name, "note.txt")
        with open(target_file, "w", encoding="utf-8") as handle:
            handle.write("hello")

        effect_db = os.path.join(tmp.name, "effect.db")
        econn = sqlite3.connect(effect_db)
        try:
            econn.execute("CREATE TABLE items (name TEXT)")
            econn.execute("INSERT INTO items (name) VALUES ('Alice')")
            econn.commit()
        finally:
            econn.close()

        # Case A: Mutate file expectation DURING the verdict INSERT.
        file_claim = {"kind": "local-file", "path": target_file, "expected_text": "hello", "idempotency_key": "f-verdict"}
        fired_verdict_file: list[int] = []

        def mutate_file_on_verdict() -> int:
            fired_verdict_file.append(1)
            file_claim["expected_text"] = "MUTATED_DURING_INSERT"
            return 1

        state.conn.create_function("mutate_file_on_verdict", 0, mutate_file_on_verdict)
        state.conn.execute(
            "CREATE TRIGGER trg_mutate_file_verdict BEFORE INSERT ON attempts "
            "WHEN NEW.trace_id = 'res004-file-verdict' AND NEW.outcome = 'verified' AND NEW.reason = 'verify Correct' "
            "BEGIN SELECT mutate_file_on_verdict(); END;"
        )
        verdict_f, card_f = state.verify_read_back("res004-file-verdict", file_claim, done_clause=DONE_FILE)
        self.assertEqual(fired_verdict_file, [1])
        self.assertEqual(verdict_f, "Correct")
        self.assertIsNot(card_f["claim"], file_claim)
        self.assertEqual(card_f["claim"]["expected_text"], "hello")
        file_claim["expected_text"] = "MUTATED_AFTER_RETURN"
        self.assertEqual(card_f["claim"]["expected_text"], "hello")

        # Case B: Mutate nested SQLite expectation DURING the verdict INSERT.
        db_claim = {
            "kind": "sqlite",
            "db": effect_db,
            "sql": "SELECT name FROM items",
            "expected_rows": [["Alice"]],
            "idempotency_key": "sql-verdict",
        }
        fired_verdict_db: list[int] = []

        def mutate_db_on_verdict() -> int:
            fired_verdict_db.append(1)
            db_claim["expected_rows"][0][0] = "MUTATED_DURING_INSERT"
            db_claim["expected_rows"].append(["EXTRA"])
            return 1

        state.conn.create_function("mutate_db_on_verdict", 0, mutate_db_on_verdict)
        state.conn.execute(
            "CREATE TRIGGER trg_mutate_db_verdict BEFORE INSERT ON attempts "
            "WHEN NEW.trace_id = 'res004-db-verdict' AND NEW.outcome = 'verified' AND NEW.reason = 'verify Correct' "
            "BEGIN SELECT mutate_db_on_verdict(); END;"
        )
        verdict_d, card_d = state.verify_read_back("res004-db-verdict", db_claim, done_clause=DONE_SQLITE)
        self.assertEqual(fired_verdict_db, [1])
        self.assertEqual(verdict_d, "Correct")
        self.assertIsNot(card_d["claim"], db_claim)
        self.assertIsNot(card_d["claim"]["expected_rows"], db_claim["expected_rows"])
        self.assertEqual(card_d["claim"]["expected_rows"], [["Alice"]])
        db_claim["expected_rows"][0][0] = "MUTATED_AFTER_RETURN"
        self.assertEqual(card_d["claim"]["expected_rows"], [["Alice"]])

        # Case C: Mutate claim DURING the initial verify-call INSERT (before _read_back runs).
        early_claim = {"kind": "local-file", "path": target_file, "expected_text": "hello", "idempotency_key": "f-call"}
        fired_call: list[int] = []

        def mutate_on_call() -> int:
            fired_call.append(1)
            early_claim["expected_text"] = "MUTATED_DURING_CALL_INSERT"
            return 1

        state.conn.create_function("mutate_on_call", 0, mutate_on_call)
        state.conn.execute(
            "CREATE TRIGGER trg_mutate_call BEFORE INSERT ON attempts "
            "WHEN NEW.trace_id = 'res004-file-call' AND NEW.outcome = 'verified' AND NEW.reason LIKE 'verify call %' "
            "BEGIN SELECT mutate_on_call(); END;"
        )
        verdict_c, card_c = state.verify_read_back("res004-file-call", early_claim, done_clause=DONE_FILE)
        self.assertEqual(fired_call, [1])
        self.assertEqual(verdict_c, "Correct")
        self.assertEqual(card_c["claim"]["expected_text"], "hello")

        # Case D: Mutate nested SQLite expected_rows AND params DURING the initial verify-call INSERT.
        early_db_claim = {
            "kind": "sqlite",
            "db": effect_db,
            "sql": "SELECT name FROM items WHERE name = ?",
            "params": ["Alice"],
            "expected_rows": [["Alice"]],
            "idempotency_key": "sql-call",
        }
        fired_db_call: list[int] = []

        def mutate_db_on_call() -> int:
            fired_db_call.append(1)
            early_db_claim["expected_rows"][0][0] = "MUTATED_DURING_CALL_INSERT"
            early_db_claim["expected_rows"].append(["EXTRA"])
            early_db_claim["params"][0] = "Bob"
            return 1

        state.conn.create_function("mutate_db_on_call", 0, mutate_db_on_call)
        state.conn.execute(
            "CREATE TRIGGER trg_mutate_db_call BEFORE INSERT ON attempts "
            "WHEN NEW.trace_id = 'res004-db-call' AND NEW.outcome = 'verified' AND NEW.reason LIKE 'verify call %' "
            "BEGIN SELECT mutate_db_on_call(); END;"
        )
        verdict_dc, card_dc = state.verify_read_back("res004-db-call", early_db_claim, done_clause=DONE_SQLITE)
        self.assertEqual(fired_db_call, [1])
        self.assertEqual(verdict_dc, "Correct")
        self.assertEqual(card_dc["claim"]["expected_rows"], [["Alice"]])
        self.assertEqual(card_dc["claim"]["params"], ["Alice"])

    # ------------------------------------------------------------------
    # Item 2 — TLA-009: zero completed checks is "Not checked yet"
    # ------------------------------------------------------------------
    def test_tla_009_zero_completed_checks_is_not_checked_yet_and_not_in_problems(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        _save_dashboard_globals(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state

        ok_file = os.path.join(tmp.name, "ok.txt")
        with open(ok_file, "w", encoding="utf-8") as handle:
            handle.write("ok")
        bad_file = os.path.join(tmp.name, "bad.txt")
        with open(bad_file, "w", encoding="utf-8") as handle:
            handle.write("bad")

        # Unchecked Run 1: single normal call, zero Verify calls.
        tid_http = "res009http000001"
        db_module.log_attempt(
            state.conn,
            trace_id=tid_http,
            task_number=1,
            attempt=1,
            status="success",
            outcome="allowed",
            dest_host="127.0.0.1",
            endpoint="/ok",
            method="GET",
        )
        # Unchecked Run 2: in-flight Verify call row, zero completed verdict rows.
        tid_pending = "res009pending001"
        db_module.log_attempt(
            state.conn,
            trace_id=tid_pending,
            task_number=1,
            attempt=1,
            status="unknown",
            outcome="verified",
            reason="verify call k-pending",
            method="VERIFY",
        )
        # Unchecked Run 3: normal call plus a human Verify gate stamp (not an engine verdict).
        tid_gate = "res009gate000001"
        db_module.log_attempt(
            state.conn,
            trace_id=tid_gate,
            task_number=1,
            attempt=1,
            status="success",
            outcome="allowed",
            dest_host="127.0.0.1",
            endpoint="/ok",
            method="GET",
        )
        db_module.log_attempt(
            state.conn,
            trace_id=tid_gate,
            task_number=1,
            attempt=2,
            status="unknown",
            outcome="",
            reason="verify ok: human checked",
            method="VERIFY",
        )

        # Completed Runs to confirm roll-up preservation.
        tid_unv = "res009unv0000001"
        state.verify_read_back(tid_unv, {"kind": "local-file", "path": ok_file, "expected_text": "ok"}, done_clause=DONE_FILE)
        state.verify_read_back(tid_unv, {"kind": "http", "url": "https://example.invalid/"}, done_clause=DONE_FILE)

        tid_inc = "res009inc0000001"
        state.verify_read_back(tid_inc, {"kind": "local-file", "path": bad_file, "expected_text": "ok"}, done_clause=DONE_FILE)
        state.verify_read_back(tid_inc, {"kind": "local-file", "path": ok_file, "expected_text": "ok"}, done_clause=DONE_FILE)

        tid_cor = "res009cor0000001"
        state.verify_read_back(tid_cor, {"kind": "local-file", "path": ok_file, "expected_text": "ok"}, done_clause=DONE_FILE)

        for tid in (tid_http, tid_pending, tid_gate):
            rows = _rows_for(db_path, tid)
            self.assertEqual(dashboard_module._run_verdict(tid, rows), "Not checked yet")
            # Engine verdict stays Unverified by default (separate from presentation fold).
            self.assertEqual(states_module.verdict_for(rows), "Unverified")

        idx_html = dashboard_module.index(_panel_request(state), tier="simple")
        for tid in (tid_http, tid_pending, tid_gate):
            row_html = _row_for_trace(idx_html, tid)
            self.assertIn("Not checked yet", row_html)
            self.assertNotIn("? Unverified", row_html)

        filtered_html = dashboard_module.index(_panel_request(state), verdict="Not checked yet")
        for tid in (tid_http, tid_pending, tid_gate):
            self.assertIn(f"/runs/{tid}", filtered_html)
        for tid in (tid_unv, tid_inc, tid_cor):
            self.assertNotIn(f"/runs/{tid}", filtered_html)

        problems = {r["trace_id"]: r for r in dashboard_module._collect_runs(show="problems")}
        self.assertNotIn(tid_http, problems)
        self.assertNotIn(tid_pending, problems)
        self.assertNotIn(tid_gate, problems)
        self.assertNotIn(tid_cor, problems)
        self.assertEqual(problems[tid_unv]["verdict"], "Unverified")
        self.assertEqual(problems[tid_inc]["verdict"], "Incorrect")

        window = _make_window(self, db_path, state)
        exported = {entry["trace_id"]: entry for entry in window._journal_dict()["journal"]}
        self.assertEqual(exported[tid_http]["verdict"], "Not checked yet")
        self.assertEqual(exported[tid_pending]["verdict"], "Not checked yet")
        self.assertEqual(exported[tid_gate]["verdict"], "Not checked yet")
        self.assertEqual(exported[tid_unv]["verdict"], "Unverified")
        self.assertEqual(exported[tid_inc]["verdict"], "Incorrect")
        self.assertEqual(exported[tid_cor]["verdict"], "Correct")

    # ------------------------------------------------------------------
    # Item 3 — TLA-011: Paused tooltip names the recorded actor
    # ------------------------------------------------------------------
    def test_tla_011_paused_tooltip_names_recorded_actor_across_tiers(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        _save_dashboard_globals(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state

        bad_file = os.path.join(tmp.name, "bad.txt")
        with open(bad_file, "w", encoding="utf-8") as handle:
            handle.write("wrong")

        # 1. Automatic Steer pause after Incorrect claim.
        tid_inc = "res011incpause01"
        verdict, _ = state.verify_read_back(
            tid_inc, {"kind": "local-file", "path": bad_file, "expected_text": "right"}, done_clause=DONE_FILE
        )
        self.assertEqual(verdict, "Incorrect")

        # Consistency check on tid_inc across detail and notice strip while it is the sole waiting Run.
        detail_html = dashboard_module.run_detail(tid_inc, tier="simple", request=_panel_request(state))
        detail_body = detail_html if isinstance(detail_html, str) else detail_html.body.decode()
        self.assertNotIn("You paused", detail_body)
        self.assertIn("Iris paused this Run because a claim was Incorrect.", detail_body)

        window = _make_window(self, db_path, state)
        kind, strip_words, _buttons = window._strip_choice()
        self.assertEqual(kind, "waiting")
        self.assertNotIn("You paused", strip_words)
        self.assertIn("Iris paused this Run because a claim was Incorrect.", strip_words)

        # 2. Automatic Steer pause directly (no Incorrect claim).
        tid_steer = "res011steer00001"
        db_module.log_attempt(
            state.conn, trace_id=tid_steer, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
        )
        self.assertTrue(state.pause_run(tid_steer, reason="Steer pause"))

        # 3. Human pause.
        tid_human = "res011human00001"
        db_module.log_attempt(
            state.conn, trace_id=tid_human, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
        )
        self.assertTrue(state.pause_run(tid_human, reason="human pause"))

        # 4. Custom recorded automatic pause (journal row with another recorded cause).
        tid_custom = "res011custom0001"
        db_module.log_attempt(
            state.conn, trace_id=tid_custom, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
        )
        db_module.log_attempt(
            state.conn,
            trace_id=tid_custom,
            task_number=1,
            attempt=2,
            status="unknown",
            outcome="paused",
            reason="policy hold",
        )

        # 5. Human pause after an earlier Incorrect claim + verify/resume.
        tid_human_after_inc = "res011humaftinc1"
        v_hi, _ = state.verify_read_back(
            tid_human_after_inc,
            {"kind": "local-file", "path": bad_file, "expected_text": "right"},
            done_clause=DONE_FILE,
        )
        self.assertEqual(v_hi, "Incorrect")
        self.assertTrue(state.verify_run(tid_human_after_inc, done_clause=DONE_FILE))
        allowed, _why = state.retry_run(tid_human_after_inc)
        self.assertTrue(allowed)
        self.assertTrue(state.pause_run(tid_human_after_inc, reason="human pause"))

        # 6. Unrecorded pause reason (blank reason in journal).
        tid_blank = "res011blank00001"
        db_module.log_attempt(
            state.conn, trace_id=tid_blank, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
        )
        db_module.log_attempt(
            state.conn, trace_id=tid_blank, task_number=1, attempt=2, status="success", outcome="paused", reason=""
        )

        for tier in ("simple", "advanced", ""):
            html = dashboard_module.index(_panel_request(state), tier=tier)
            tip_inc = _paused_tooltip(_row_for_trace(html, tid_inc))
            self.assertNotIn("You paused", tip_inc)
            self.assertIn("Iris paused this Run because a claim was Incorrect.", tip_inc)

            tip_steer = _paused_tooltip(_row_for_trace(html, tid_steer))
            self.assertNotIn("You paused", tip_steer)
            self.assertIn("Iris paused this Run automatically.", tip_steer)

            tip_human = _paused_tooltip(_row_for_trace(html, tid_human))
            self.assertNotIn("Iris paused", tip_human)
            self.assertEqual(tip_human, "You paused this Run. Its next call is waiting.")

            tip_custom = _paused_tooltip(_row_for_trace(html, tid_custom))
            self.assertNotIn("You paused", tip_custom)
            self.assertEqual(tip_custom, "Iris paused this Run (policy hold). Its next call is waiting.")

            tip_human_after_inc = _paused_tooltip(_row_for_trace(html, tid_human_after_inc))
            self.assertNotIn("Iris paused", tip_human_after_inc)
            self.assertEqual(tip_human_after_inc, "You paused this Run. Its next call is waiting.")

            tip_blank = _paused_tooltip(_row_for_trace(html, tid_blank))
            self.assertNotIn("You paused", tip_blank)
            self.assertNotIn("Iris paused", tip_blank)
            self.assertEqual(tip_blank, "This Run is paused. Its next call is waiting.")

        # VERIFY_OK (still rendered as Paused until human resumes) preserves recorded pause actor.
        steer_rows = _rows_for(db_path, tid_steer)
        tip_verify_ok = dashboard_module._status_tip("VERIFY_OK", rows=steer_rows)
        self.assertNotIn("You paused", tip_verify_ok)
        self.assertIn("Iris paused this Run automatically.", tip_verify_ok)

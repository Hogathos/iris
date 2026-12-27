"""Closed-spec residual checks for TLA-004, TLA-009, and TLA-011.

Self-authored checks only. Each test fails on base c5142f5 (RED) and passes
on the successor commit (GREEN).

Loopback only. Metadata only in journal rows. No bodies, no keys, no real
hostnames. No external replay or verification-sink instruments.
"""

from __future__ import annotations

import array
import ctypes
import http.client
import inspect
import math
import os
import re
import sqlite3
import struct
import sys
import tempfile
import threading
import types
import unittest
from collections import OrderedDict, deque
from decimal import Decimal
from pathlib import Path
from unittest import mock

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
from appmode import demo as demo_module
from appmode import shell as shell_module
from devpanel import panel as panel_module
from hypothesis import example, given, settings
from hypothesis import strategies as st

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
    old_panel_state = getattr(panel_module.app.state, "proxy_state", None)
    tc.addCleanup(setattr, api_module, "DB_PATH", old_db)
    tc.addCleanup(setattr, dashboard_module.app.state, "proxy_state", old_state)
    tc.addCleanup(setattr, panel_module.app.state, "proxy_state", old_panel_state)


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
            self.assertEqual(tip_steer, "Iris paused this Run (Steer pause). Its next call is waiting.")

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
        self.assertEqual(tip_verify_ok, "Iris paused this Run (Steer pause). Its next call is waiting.")

    # ------------------------------------------------------------------
    # Round 3 — Item 1 (TLA-004): type-driven claim capture boundary
    # ------------------------------------------------------------------
    def test_tla_004_buffer_params_paired_bytes_vs_memoryview_resist_all_three_mutations(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, _db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        effect_db = os.path.join(tmp.name, "blobs.db")
        econn = sqlite3.connect(effect_db)
        try:
            econn.execute("CREATE TABLE blobs (id INTEGER, tag BLOB, label TEXT)")
            econn.execute("INSERT INTO blobs (id, tag, label) VALUES (1, ?, 'one')", (b"one",))
            econn.commit()
        finally:
            econn.close()

        def _make_cases():
            # Returns (name, sql, params_factory, mutate_param, post_check)
            def _case_bytes():
                return b"one", None, None

            def _case_mv_bytes():
                mv = memoryview(b"one")
                return mv, None, lambda: self.assertEqual(mv.tobytes(), b"one")

            def _case_bytearray():
                ba = bytearray(b"one")

                def _mut():
                    ba[:] = b"two"

                def _post():
                    ba.append(0)
                    self.assertEqual(bytes(ba), b"two\x00")

                return ba, _mut, _post

            def _case_mv_bytearray():
                ba = bytearray(b"one")
                mv = memoryview(ba)

                def _mut():
                    ba[:] = b"two"

                def _post():
                    self.assertEqual(mv.tobytes(), b"two")
                    mv.release()
                    ba.append(0)

                return mv, _mut, _post

            def _case_array():
                arr = array.array("B", b"one")

                def _mut():
                    arr[0] = ord("t")
                    arr[1] = ord("w")
                    arr[2] = ord("o")

                return arr, _mut, None

            return [
                ("bytes", "SELECT id, label FROM blobs WHERE tag = ?", lambda v: [v], _case_bytes),
                ("mv_bytes", "SELECT id, label FROM blobs WHERE tag = ?", lambda v: [v], _case_mv_bytes),
                ("bytearray", "SELECT id, label FROM blobs WHERE tag = ?", lambda v: [v], _case_bytearray),
                ("mv_bytearray", "SELECT id, label FROM blobs WHERE tag = ?", lambda v: [v], _case_mv_bytearray),
                ("array_B", "SELECT id, label FROM blobs WHERE tag = ?", lambda v: [v], _case_array),
                ("tuple_mv_bytearray", "SELECT id, label FROM blobs WHERE tag = ?", lambda v: (v,), _case_mv_bytearray),
                (
                    "dict_mv_bytearray",
                    "SELECT id, label FROM blobs WHERE tag = :tag",
                    lambda v: {"tag": v},
                    _case_mv_bytearray,
                ),
            ]

        for name, sql, wrap, factory in _make_cases():
            for point in ("call", "verdict", "after"):
                with self.subTest(form=name, point=point):
                    raw_val, mut_backing, post_check = factory()
                    params = wrap(raw_val)
                    claim = {
                        "kind": "sqlite",
                        "db": effect_db,
                        "sql": sql,
                        "params": params,
                        "expected_rows": [[1, "one"]],
                        "idempotency_key": f"buf-{name}-{point}",
                    }
                    tid = f"r3-004-{name}-{point}"
                    fired: list[int] = []

                    def _extract(card_claim):
                        p = card_claim["params"]
                        return p["tag"] if isinstance(p, dict) else p[0]

                    if point in ("call", "verdict"):
                        fn_name = f"mut_{name}_{point}".replace("-", "_")
                        trg_name = f"trg_{name}_{point}".replace("-", "_")

                        def _mutate(c=claim, mb=mut_backing, f=fired):
                            f.append(1)
                            c["expected_rows"][0][1] = "reused"
                            c["expected_rows"].append([2, "extra"])
                            if mb is not None:
                                mb()
                            elif isinstance(c["params"], list):
                                c["params"][0] = b"two"
                            elif isinstance(c["params"], dict):
                                c["params"]["tag"] = b"two"
                            return 1

                        state.conn.create_function(fn_name, 0, _mutate)
                        when_reason = "NEW.reason LIKE 'verify call %'" if point == "call" else "NEW.reason = 'verify Correct'"
                        state.conn.execute(
                            f"CREATE TRIGGER {trg_name} BEFORE INSERT ON attempts "
                            f"WHEN NEW.trace_id = '{tid}' AND NEW.outcome = 'verified' AND {when_reason} "
                            f"BEGIN SELECT {fn_name}(); END;"
                        )

                    verdict, card = state.verify_read_back(tid, claim, done_clause=DONE_SQLITE)
                    if point in ("call", "verdict"):
                        self.assertEqual(fired, [1])
                    self.assertEqual(verdict, "Correct")
                    self.assertIsNot(card["claim"], claim)
                    self.assertEqual(card["claim"]["expected_rows"], [[1, "one"]])
                    captured_param = _extract(card["claim"])
                    self.assertIs(type(captured_param), bytes)
                    self.assertEqual(captured_param, b"one")

                    # Mutate after return as well (covers both point=="after" and post-return checks).
                    claim["expected_rows"][0][1] = "after"
                    if mut_backing is not None:
                        mut_backing()
                    elif isinstance(claim["params"], list):
                        claim["params"][0] = b"thr"
                    elif isinstance(claim["params"], dict):
                        claim["params"]["tag"] = b"thr"
                    self.assertEqual(card["claim"]["expected_rows"], [[1, "one"]])
                    captured_after = _extract(card["claim"])
                    self.assertIs(type(captured_after), bytes)
                    self.assertEqual(captured_after, b"one")

                    if post_check is not None:
                        post_check()

    def test_tla_004_uncapturable_values_fail_safe_unverified_without_aliasing(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        class _Custom:
            pass

        class _MutDict(dict):
            pass

        released = memoryview(bytearray(b"one"))
        released.release()

        cyclic: list = []
        cyclic.append(cyclic)

        mut_dict = _MutDict({"kind": "local-file", "path": "x", "expected_text": "y", "idempotency_key": "subdict"})

        cases = [
            ("custom_obj", {"kind": "sqlite", "db": "x", "sql": "SELECT 1", "params": [_Custom()], "idempotency_key": "k1"}),
            ("released_mv", {"kind": "sqlite", "db": "x", "sql": "SELECT 1", "params": [released], "idempotency_key": "k2"}),
            (
                "cyclic_list",
                {"kind": "sqlite", "db": "x", "sql": "SELECT 1", "expected_rows": cyclic, "idempotency_key": "k3"},
            ),
            ("top_level_obj", object()),
            ("dict_subclass", mut_dict),
        ]
        for label, bad_claim in cases:
            with self.subTest(case=label):
                tid = f"r3-004-bad-{label}"
                verdict, card = state.verify_read_back(tid, bad_claim, done_clause=DONE_SQLITE)
                self.assertEqual(verdict, "Unverified")
                self.assertIsNot(card["claim"], bad_claim)
                self.assertIsNone(card["claim"])
                self.assertEqual(card["what_read"], "no read attempted")
                rows = _rows_for(db_path, tid)
                reasons = [r["reason"] for r in rows if r["outcome"] == "verified"]
                self.assertEqual(len(reasons), 2)
                self.assertTrue(reasons[0].startswith("verify call "))
                self.assertEqual(reasons[1], "verify Unverified")

    def test_tla_004_capture_property_detaches_nested_accepted_values(self):
        capture = getattr(proxy_module, "_capture_claim", None)
        self.assertIsNotNone(capture, "proxy._capture_claim must exist")
        assert capture is not None

        def _leaves():
            return st.one_of(
                st.none(),
                st.booleans(),
                st.integers(min_value=-1000, max_value=1000),
                st.floats(allow_nan=False, allow_infinity=False),
                st.text(max_size=12),
                st.binary(max_size=12),
                st.binary(max_size=12).map(bytearray),
                st.binary(max_size=12).map(lambda b: memoryview(bytearray(b))),
            )

        nested_strategy = st.recursive(
            _leaves(),
            lambda children: st.one_of(
                st.lists(children, max_size=4),
                st.lists(children, max_size=4).map(tuple),
                st.dictionaries(st.text(max_size=6), children, max_size=4),
            ),
            max_leaves=10,
        )

        def _normalize(val):
            if val is None or type(val) in (bool, int, float, str, bytes):
                return val
            if type(val) is bytearray or isinstance(val, memoryview):
                return bytes(val)
            if type(val) is list:
                return [_normalize(x) for x in val]
            if type(val) is tuple:
                return tuple(_normalize(x) for x in val)
            if type(val) is dict:
                return {k: _normalize(v) for k, v in val.items()}
            return val

        def _collect_container_ids(val, out: set[int]) -> None:
            if type(val) in (list, dict):
                out.add(id(val))
                items = val.values() if type(val) is dict else val
                for item in items:
                    _collect_container_ids(item, out)
            elif type(val) is tuple:
                for item in val:
                    _collect_container_ids(item, out)

        def _assert_no_mutable_buffers(val) -> None:
            self.assertNotIsInstance(val, (bytearray, memoryview))
            if type(val) is dict:
                for k, v in val.items():
                    _assert_no_mutable_buffers(k)
                    _assert_no_mutable_buffers(v)
            elif type(val) in (list, tuple):
                for item in val:
                    _assert_no_mutable_buffers(item)

        @given(nested_strategy)
        @settings(max_examples=40, deadline=None)
        def _check(val):
            owned = capture(val)
            _assert_no_mutable_buffers(owned)
            orig_ids: set[int] = set()
            owned_ids: set[int] = set()
            _collect_container_ids(val, orig_ids)
            _collect_container_ids(owned, owned_ids)
            self.assertEqual(orig_ids & owned_ids, set())
            self.assertEqual(_normalize(owned), _normalize(val))

        _check()

    # ------------------------------------------------------------------
    # Round 3 — Item 2 (TLA-011 + A1 + A3): one pause resolver, every surface
    # ------------------------------------------------------------------
    def test_tla_011_a1_a3_all_four_surfaces_agree_across_pause_histories(self):
        resolver = getattr(states_module, "pause_attribution", None)
        self.assertIsNotNone(resolver, "run_states.pause_attribution must exist")
        assert resolver is not None

        def _setup_incorrect_steer(state, tid, ok_file, bad_file):
            v, _ = state.verify_read_back(
                tid, {"kind": "local-file", "path": bad_file, "expected_text": "right"}, done_clause=DONE_FILE
            )
            self.assertEqual(v, "Incorrect")

        def _setup_correct_human(state, tid, ok_file, bad_file):
            v, _ = state.verify_read_back(
                tid, {"kind": "local-file", "path": ok_file, "expected_text": "ok"}, done_clause=DONE_FILE
            )
            self.assertEqual(v, "Correct")
            self.assertTrue(state.pause_run(tid, reason="human pause"))

        def _setup_correct_steer(state, tid, ok_file, bad_file):
            v, _ = state.verify_read_back(
                tid, {"kind": "local-file", "path": ok_file, "expected_text": "ok"}, done_clause=DONE_FILE
            )
            self.assertEqual(v, "Correct")
            self.assertTrue(state.pause_run(tid, reason="Steer pause"))

        def _setup_incorrect_verify_retry_human(state, tid, ok_file, bad_file):
            v, _ = state.verify_read_back(
                tid, {"kind": "local-file", "path": bad_file, "expected_text": "right"}, done_clause=DONE_FILE
            )
            self.assertEqual(v, "Incorrect")
            self.assertTrue(state.verify_run(tid, done_clause=DONE_FILE))
            allowed, _why = state.retry_run(tid)
            self.assertTrue(allowed)
            self.assertTrue(state.pause_run(tid, reason="human pause"))

        def _setup_incorrect_retry_correct_steer(state, tid, ok_file, bad_file):
            v1, _ = state.verify_read_back(
                tid, {"kind": "local-file", "path": bad_file, "expected_text": "right"}, done_clause=DONE_FILE
            )
            self.assertEqual(v1, "Incorrect")
            self.assertTrue(state.verify_run(tid, done_clause=DONE_FILE))
            allowed, _why = state.retry_run(tid)
            self.assertTrue(allowed)
            v2, _ = state.verify_read_back(
                tid, {"kind": "local-file", "path": ok_file, "expected_text": "ok"}, done_clause=DONE_FILE
            )
            self.assertEqual(v2, "Correct")
            self.assertTrue(state.pause_run(tid, reason="Steer pause"))

        def _setup_policy_hold(state, tid, ok_file, bad_file):
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
            )
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=2, status="unknown", outcome="paused", reason="policy hold"
            )

        def _setup_blank_reason(state, tid, ok_file, bad_file):
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
            )
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=2, status="success", outcome="paused", reason=""
            )

        matrix = [
            (
                "incorrect_steer",
                _setup_incorrect_steer,
                "iris",
                "Iris paused this Run because a claim was Incorrect. Its next call is waiting.",
                "Iris paused this Run because a claim was Incorrect.",
            ),
            (
                "correct_human",
                _setup_correct_human,
                "human",
                "You paused this Run. Its next call is waiting.",
                "You paused this Run.",
            ),
            (
                "correct_steer",
                _setup_correct_steer,
                "iris",
                "Iris paused this Run (Steer pause). Its next call is waiting.",
                "Iris paused this Run (Steer pause).",
            ),
            (
                "incorrect_verify_retry_human",
                _setup_incorrect_verify_retry_human,
                "human",
                "You paused this Run. Its next call is waiting.",
                "You paused this Run.",
            ),
            (
                "incorrect_retry_correct_steer",
                _setup_incorrect_retry_correct_steer,
                "iris",
                "Iris paused this Run (Steer pause). Its next call is waiting.",
                "Iris paused this Run (Steer pause).",
            ),
            (
                "policy_hold",
                _setup_policy_hold,
                "iris",
                "Iris paused this Run (policy hold). Its next call is waiting.",
                "Iris paused this Run (policy hold).",
            ),
            (
                "blank_reason",
                _setup_blank_reason,
                "unknown",
                "This Run is paused. Its next call is waiting.",
                "This Run is paused and needs your review.",
            ),
        ]

        for name, setup_fn, expected_actor, expected_tip_and_detail, expected_notice_tail in matrix:
            with self.subTest(history=name):
                tmp = tempfile.TemporaryDirectory()
                self.addCleanup(tmp.cleanup)
                state, db_path = _fresh_state(tmp)
                self.addCleanup(state.conn.close)
                _save_dashboard_globals(self)
                api_module.DB_PATH = db_path
                dashboard_module.app.state.proxy_state = state
                panel_module.app.state.proxy_state = state

                ok_file = os.path.join(tmp.name, "ok.txt")
                with open(ok_file, "w", encoding="utf-8") as handle:
                    handle.write("ok")
                bad_file = os.path.join(tmp.name, "bad.txt")
                with open(bad_file, "w", encoding="utf-8") as handle:
                    handle.write("wrong")

                tid = f"r3011{name[:10].replace('_', '')}"
                setup_fn(state, tid, ok_file, bad_file)
                rows = _rows_for(db_path, tid)
                prefix = tid[:8]

                # Direct resolver contract.
                resolved = resolver(rows)
                self.assertEqual(resolved["actor"], expected_actor)

                # Surface 1: consumer list tooltip across all tiers.
                for tier in ("simple", "advanced", ""):
                    html = dashboard_module.index(_panel_request(state), tier=tier)
                    self.assertEqual(_paused_tooltip(_row_for_trace(html, tid)), expected_tip_and_detail)

                # Surface 2: consumer run-detail summary across simple & advanced.
                for tier in ("simple", "advanced"):
                    resp = dashboard_module.run_detail(tid, tier=tier, request=_panel_request(state))
                    body = resp if isinstance(resp, str) else resp.body.decode()
                    self.assertIn(f"<p>{expected_tip_and_detail}</p>", body)

                # Surface 3: native notice strip.
                window = _make_window(self, db_path, state)
                kind, strip_words, _buttons = window._strip_choice()
                self.assertEqual(kind, "waiting")
                self.assertEqual(strip_words, f"Run {prefix} is waiting for you. {expected_notice_tail}")

                # Surface 4: dev panel list tooltip across all tiers and dev panel detail summary.
                for tier in ("simple", "advanced", ""):
                    dev_html = panel_module.index(_panel_request(state), tier=tier)
                    self.assertEqual(_paused_tooltip(_row_for_trace(dev_html, tid)), expected_tip_and_detail)
                dev_detail = panel_module.run_detail(tid, tier="simple", request=_panel_request(state))
                dev_body = dev_detail if isinstance(dev_detail, str) else dev_detail.body.decode()
                self.assertIn(f"<p>{expected_tip_and_detail}</p>", dev_body)

    def test_tla_011_pause_attribution_property_latest_pause_governs(self):
        resolver = getattr(states_module, "pause_attribution", None)
        self.assertIsNotNone(resolver, "run_states.pause_attribution must exist")
        assert resolver is not None

        prefix_row_st = st.sampled_from(
            [
                {"outcome": "allowed", "status": "success", "reason": "", "method": "GET"},
                {"outcome": "verified", "status": "failure", "reason": "verify Incorrect", "method": "VERIFY"},
                {"outcome": "verified", "status": "success", "reason": "verify Correct", "method": "VERIFY"},
                {"outcome": "paused", "status": "unknown", "reason": "Steer pause", "method": ""},
                {"outcome": "paused", "status": "unknown", "reason": "human pause", "method": ""},
                {"outcome": "paused", "status": "unknown", "reason": "policy hold", "method": ""},
            ]
        )
        final_reason_st = st.sampled_from(["human pause", "Steer pause", "policy hold", ""])

        @given(st.lists(prefix_row_st, max_size=8), st.booleans(), final_reason_st)
        @settings(max_examples=40, deadline=None)
        def _check(prefix_rows, add_correct_after_resume, final_reason):
            rows = list(prefix_rows) + [
                {"outcome": "", "status": "unknown", "reason": "retry allowed after verify", "method": "RETRY"}
            ]
            if add_correct_after_resume:
                rows.append({"outcome": "verified", "status": "success", "reason": "verify Correct", "method": "VERIFY"})
            rows.append({"outcome": "paused", "status": "unknown", "reason": final_reason, "method": ""})

            got = resolver(rows)
            if final_reason == "human pause":
                self.assertEqual(got["actor"], "human")
                self.assertEqual(got["sentence"], "You paused this Run.")
            elif final_reason == "":
                self.assertEqual(got["actor"], "unknown")
                self.assertEqual(got["sentence"], "This Run is paused.")
            else:
                self.assertEqual(got["actor"], "iris")
                self.assertEqual(got["sentence"], f"Iris paused this Run ({final_reason}).")

        _check()

    # ------------------------------------------------------------------
    # Round 3 — Item 3 (A2): demo branch empty verdict is "Not checked yet"
    # ------------------------------------------------------------------
    def test_a2_demo_zero_completed_checks_is_not_checked_yet(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        _save_dashboard_globals(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state

        tid = "r3a2demo00000001"
        notebook = os.path.join(tmp.name, "demo-notebook.json")
        lock = demo_module.acquire_demo_lock(notebook)
        self.addCleanup(lock.release)
        lock.record_owner(tid)
        db_module.set_setting(state.conn, f"demo_lease:{tid}", lock._lock_path)
        db_module.log_attempt(
            state.conn,
            trace_id=tid,
            task_number=1,
            attempt=1,
            status="unknown",
            outcome="verified",
            reason="verify call demo claim 1",
            method="VERIFY",
        )

        rows = _rows_for(db_path, tid)
        # Engine default stays Unverified.
        self.assertEqual(states_module.verdict_for(rows), "Unverified")

        resolved = dashboard_module._resolve_demo_run(tid, rows, [], lease_lock_path=lock._lock_path, state=state)
        self.assertEqual(resolved["verdict"], "Not checked yet")

        for tier in ("simple", "advanced", ""):
            html = dashboard_module.index(_panel_request(state), tier=tier)
            row_html = _row_for_trace(html, tid)
            self.assertIn("Not checked yet", row_html)
            self.assertNotIn("? Unverified", row_html)

        problems = {r["trace_id"]: r for r in dashboard_module._collect_runs(show="problems")}
        self.assertNotIn(tid, problems)

        detail_resp = dashboard_module.run_detail(tid, tier="simple", request=_panel_request(state))
        detail_body = detail_resp if isinstance(detail_resp, str) else detail_resp.body.decode()
        self.assertIn("Iris has not checked any claims yet.", detail_body)

        window = _make_window(self, db_path, state)
        exported = {entry["trace_id"]: entry for entry in window._journal_dict()["journal"]}
        self.assertEqual(exported[tid]["verdict"], "Not checked yet")
        self.assertEqual(exported[tid]["claims"], [])

        # Completed-verdict precedence on demo Runs stays unchanged.
        for label, seq, expected in [
            ("unv_then_cor", [("Unverified", "unknown"), ("Correct", "success")], "Unverified"),
            ("cor_then_unv", [("Correct", "success"), ("Unverified", "unknown")], "Unverified"),
            ("inc_then_cor", [("Incorrect", "failure"), ("Correct", "success")], "Incorrect"),
            ("cor_then_inc", [("Correct", "success"), ("Incorrect", "failure")], "Incorrect"),
        ]:
            with self.subTest(precedence=label):
                ptid = f"r3a2p{label}"
                db_module.log_attempt(
                    state.conn,
                    trace_id=ptid,
                    task_number=1,
                    attempt=1,
                    status="unknown",
                    outcome="verified",
                    reason="verify call demo claim 1",
                    method="VERIFY",
                )
                for idx, (verdict_word, status_word) in enumerate(seq, start=2):
                    db_module.log_attempt(
                        state.conn,
                        trace_id=ptid,
                        task_number=1,
                        attempt=idx,
                        status=status_word,
                        outcome="verified",
                        reason=f"verify {verdict_word}",
                        method="VERIFY",
                    )
                prows = _rows_for(db_path, ptid)
                pres = dashboard_module._resolve_demo_run(ptid, prows, [], state=state)
                self.assertEqual(pres["verdict"], expected)

    # ------------------------------------------------------------------
    # Round 4 — Item 1 (TLA-004): capture by field and role
    # ------------------------------------------------------------------
    def test_r4_tla_004_whole_sequence_buffers_vs_single_blob_match_original_sqlite(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, _db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        effect_db = os.path.join(tmp.name, "r4_seq_vs_blob.db")
        econn = sqlite3.connect(effect_db)
        try:
            econn.execute("CREATE TABLE kv (k INTEGER)")
            econn.execute("INSERT INTO kv (k) VALUES (1)")
            econn.commit()
        finally:
            econn.close()

        orig_conn = sqlite3.connect(effect_db)
        self.addCleanup(orig_conn.close)

        def _make_wide_char_array():
            try:
                return array.array("w", "a")
            except ValueError:
                return array.array("u", "a")

        def _buffer_factories():
            factories = [
                ("mv_signed_1", lambda: memoryview(bytearray(b"\xff")).cast("b")),
                ("mv_signed_2", lambda: memoryview(bytearray(b"\xff\x01")).cast("b")),
                ("bytes_ff", lambda: b"\xff"),
                ("bytearray_ff", lambda: bytearray(b"\xff")),
                ("mv_unsigned_ff", lambda: memoryview(bytearray(b"\xff"))),
                ("array_b_neg1", lambda: array.array("b", [-1])),
                ("array_i_2", lambda: array.array("i", [-1, 2])),
                ("mv_char_a", lambda: memoryview(bytearray(b"a")).cast("c")),
                ("ctypes_char_a", lambda: (ctypes.c_char * 1)(b"a")),
                ("ctypes_wchar_a", lambda: (ctypes.c_wchar * 1)("a")),
                ("mv_bool_true", lambda: memoryview(bytearray([1])).cast("?")),
                ("ctypes_bool_true", lambda: (ctypes.c_bool * 1)(True)),
                ("mv_float_1_5", lambda: memoryview(array.array("f", [1.5]))),
                ("array_double_1_5", lambda: array.array("d", [1.5])),
                ("ctypes_double_1_5", lambda: (ctypes.c_double * 1)(1.5)),
                ("ctypes_int8_neg1", lambda: (ctypes.c_int8 * 1)(-1)),
            ]
            # array typecode 'w' was added in Python 3.13; omit this form on 3.10-3.12.
            if "w" in array.typecodes:
                factories.insert(8, ("array_w_a", _make_wide_char_array))
            return factories

        for label, factory in _buffer_factories():
            with self.subTest(role="whole_sequence", form=label):
                buf = factory()
                arity = len(buf)
                sql = "SELECT " + ", ".join(f"typeof(?{i + 1}), ?{i + 1}" for i in range(arity))
                orig_rows = [list(r) for r in orig_conn.execute(sql, buf).fetchall()]
                claim = {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": sql,
                    "params": buf,
                    "expected_rows": orig_rows,
                    "idempotency_key": f"r4-seq-{label}",
                }
                verdict, card = state.verify_read_back(f"r4-seq-ok-{label}", claim, done_clause=DONE_SQLITE)
                self.assertEqual(verdict, "Correct")
                captured_params = card["claim"]["params"]
                self.assertIsNot(type(captured_params), bytes)
                self.assertEqual(len(captured_params), arity)

            with self.subTest(role="single_blob_list", form=label):
                buf = factory()
                sql_list = "SELECT typeof(?1), ?1"
                orig_blob_rows = [list(r) for r in orig_conn.execute(sql_list, [buf]).fetchall()]
                claim_list = {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": sql_list,
                    "params": [buf],
                    "expected_rows": orig_blob_rows,
                    "idempotency_key": f"r4-blob-list-{label}",
                }
                verdict_l, card_l = state.verify_read_back(f"r4-blob-list-{label}", claim_list, done_clause=DONE_SQLITE)
                self.assertEqual(verdict_l, "Correct")
                self.assertIs(type(card_l["claim"]["params"][0]), bytes)
                self.assertEqual(card_l["claim"]["params"][0], orig_blob_rows[0][1])

            with self.subTest(role="single_blob_dict", form=label):
                buf = factory()
                sql_dict = "SELECT typeof(:v), :v"
                orig_dict_rows = [list(r) for r in orig_conn.execute(sql_dict, {"v": buf}).fetchall()]
                claim_dict = {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": sql_dict,
                    "params": {"v": buf},
                    "expected_rows": orig_dict_rows,
                    "idempotency_key": f"r4-blob-dict-{label}",
                }
                verdict_d, card_d = state.verify_read_back(f"r4-blob-dict-{label}", claim_dict, done_clause=DONE_SQLITE)
                self.assertEqual(verdict_d, "Correct")
                self.assertIs(type(card_d["claim"]["params"]["v"]), bytes)
                self.assertEqual(card_d["claim"]["params"]["v"], orig_dict_rows[0][1])

        # Contradicting claims (255 vs SQLite's bound -1) must be Incorrect and pause the Run.
        for label, factory in [
            ("mv_signed_1", lambda: memoryview(bytearray(b"\xff")).cast("b")),
            ("array_b_neg1", lambda: array.array("b", [-1])),
            ("ctypes_int8_neg1", lambda: (ctypes.c_int8 * 1)(-1)),
        ]:
            with self.subTest(role="whole_sequence_contradiction", form=label):
                buf = factory()
                sql = "SELECT typeof(?1), ?1"
                orig_rows = [list(r) for r in orig_conn.execute(sql, buf).fetchall()]
                self.assertEqual(orig_rows, [["integer", -1]])
                tid_bad = f"r4-seq-bad-{label}"
                bad_claim = {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": sql,
                    "params": buf,
                    "expected_rows": [["integer", 255]],
                    "idempotency_key": f"r4-seq-bad-{label}",
                }
                verdict_b, _card_b = state.verify_read_back(tid_bad, bad_claim, done_clause=DONE_SQLITE)
                self.assertEqual(verdict_b, "Incorrect")
                self.assertTrue(state.is_paused(tid_bad))

        # Mutable whole-sequence buffers resist mutation during the verify call INSERT and after return.
        def _mut_cases():
            ba = bytearray(b"\xff")
            mv = memoryview(ba).cast("b")

            def _mut_mv():
                ba[0] = 7

            arr = array.array("b", [-1])

            def _mut_arr():
                arr[0] = 7

            carr = (ctypes.c_int8 * 1)(-1)

            def _mut_carr():
                carr[0] = 7

            return [
                ("mv_signed_1", mv, _mut_mv),
                ("array_b_neg1", arr, _mut_arr),
                ("ctypes_int8_neg1", carr, _mut_carr),
            ]

        for label, seq_buf, mutate_fn in _mut_cases():
            with self.subTest(role="whole_sequence_mutation", form=label):
                tid_mut = f"r4-seq-mut-{label}"
                fired: list[int] = []
                fn_name = f"r4_mut_{label}"
                trg_name = f"r4_trg_{label}"

                def _fire(m=mutate_fn, f=fired):
                    f.append(1)
                    m()
                    return 1

                state.conn.create_function(fn_name, 0, _fire)
                state.conn.execute(
                    f"CREATE TRIGGER {trg_name} BEFORE INSERT ON attempts "
                    f"WHEN NEW.trace_id = '{tid_mut}' AND NEW.outcome = 'verified' AND NEW.reason LIKE 'verify call %' "
                    f"BEGIN SELECT {fn_name}(); END;"
                )
                claim_mut = {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT typeof(?1), ?1",
                    "params": seq_buf,
                    "expected_rows": [["integer", -1]],
                    "idempotency_key": f"r4-mut-{label}",
                }
                verdict_m, card_m = state.verify_read_back(tid_mut, claim_mut, done_clause=DONE_SQLITE)
                self.assertEqual(fired, [1])
                self.assertEqual(verdict_m, "Correct")
                self.assertEqual(card_m["claim"]["params"], (-1,))
                mutate_fn()
                self.assertEqual(card_m["claim"]["params"], (-1,))

    def test_r4_tla_004_ambiguous_conversions_and_metadata_key_collisions_refused_unverified(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        effect_db = os.path.join(tmp.name, "r4_refusals.db")
        econn = sqlite3.connect(effect_db)
        try:
            econn.execute("CREATE TABLE items (tag BLOB)")
            econn.execute("INSERT INTO items (tag) VALUES (?)", (b"\xff",))
            econn.execute("INSERT INTO items (tag) VALUES (?)", (b"ace",))
            econn.commit()
        finally:
            econn.close()

        def _assert_refused(tid: str, bad_claim, done=DONE_SQLITE):
            verdict, card = state.verify_read_back(tid, bad_claim, done_clause=done)
            self.assertEqual(verdict, "Unverified")
            self.assertEqual(card["what_read"], "no read attempted")
            self.assertIsNone(card["claim"])
            self.assertFalse(state.is_paused(tid))
            rows = _rows_for(db_path, tid)
            verified_reasons = [r["reason"] for r in rows if r["outcome"] == "verified"]
            self.assertEqual(verified_reasons, ["verify call -", "verify Unverified"])

        # Metadata key collisions: two distinct keys collapsing to one captured key.
        collision_cases = [
            (
                "top_ff_vs_mv_b",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT 1",
                    "expected_rows": [[1]],
                    "idempotency_key": "col-1",
                    b"\xff": "u",
                    memoryview(b"\xff").cast("b"): "s",
                },
            ),
            (
                "top_ab_vs_mv_c",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT 1",
                    "expected_rows": [[1]],
                    "idempotency_key": "col-2",
                    b"ab": 1,
                    memoryview(b"ab").cast("c"): 2,
                },
            ),
            (
                "top_ab_vs_mv_2d",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT 1",
                    "expected_rows": [[1]],
                    "idempotency_key": "col-3",
                    b"ab": 1,
                    memoryview(b"ab").cast("B", shape=(1, 2)): 2,
                },
            ),
            (
                "nested_meta_collision",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT 1",
                    "expected_rows": [[1]],
                    "idempotency_key": "col-4",
                    "meta": {b"\xff": 1, memoryview(b"\xff").cast("b"): 2},
                },
            ),
            (
                "nested_tuple_key_collision",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT 1",
                    "expected_rows": [[1]],
                    "idempotency_key": "col-5",
                    "meta": {(b"ab",): 1, (memoryview(b"ab").cast("c"),): 2},
                },
            ),
            (
                "named_params_collision",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT 1",
                    "params": {b"ab": 1, memoryview(b"ab").cast("c"): 2},
                    "expected_rows": [[1]],
                    "idempotency_key": "col-6",
                },
            ),
        ]
        for label, bad_claim in collision_cases:
            with self.subTest(category="key_collision", case=label):
                _assert_refused(f"r4-col-{label}", bad_claim)

        # Ambiguous conversions refused before any read.
        ambiguous_cases = [
            (
                "non_contiguous_mv_blob",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT tag FROM items WHERE tag = ?",
                    "params": [memoryview(b"abcdef")[::2]],
                    "expected_rows": [[b"ace"]],
                    "idempotency_key": "amb-1",
                },
            ),
            (
                "mv_0d_whole_params",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT 1",
                    "params": memoryview(b"\xff").cast("b", shape=()),
                    "expected_rows": [[1]],
                    "idempotency_key": "amb-2",
                },
            ),
            (
                "mv_2d_whole_params",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT 1",
                    "params": memoryview(b"abcd").cast("B", shape=(2, 2)),
                    "expected_rows": [[1]],
                    "idempotency_key": "amb-3",
                },
            ),
            (
                "ctypes_scalar_whole_params",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT 1",
                    "params": ctypes.c_int(1),
                    "expected_rows": [[1]],
                    "idempotency_key": "amb-4",
                },
            ),
            (
                "expected_rows_array_B",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT tag FROM items WHERE tag = ?",
                    "params": [b"\xff"],
                    "expected_rows": [[array.array("B", [255])]],
                    "idempotency_key": "amb-5",
                },
            ),
            (
                "expected_rows_mv_signed",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT tag FROM items WHERE tag = ?",
                    "params": [b"\xff"],
                    "expected_rows": [[memoryview(b"\xff").cast("b")]],
                    "idempotency_key": "amb-6",
                },
            ),
            (
                "expected_rows_ctypes_u8",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT tag FROM items WHERE tag = ?",
                    "params": [b"\xff"],
                    "expected_rows": [[(ctypes.c_uint8 * 1)(255)]],
                    "idempotency_key": "amb-7",
                },
            ),
            (
                "mutable_buffer_db_path",
                {
                    "kind": "sqlite",
                    "db": bytearray(effect_db.encode("utf-8")),
                    "sql": "SELECT 1",
                    "expected_rows": [[1]],
                    "idempotency_key": "amb-8",
                },
            ),
            (
                "mutable_buffer_sql",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": bytearray(b"SELECT 1"),
                    "expected_rows": [[1]],
                    "idempotency_key": "amb-9",
                },
            ),
        ]
        for label, bad_claim in ambiguous_cases:
            with self.subTest(category="ambiguous", case=label):
                _assert_refused(f"r4-amb-{label}", bad_claim)

        # Twelve round-3 refusal forms stay refused as Unverified.
        class _ListSub(list):
            pass

        class _TupleSub(tuple):
            pass

        class _StrSub(str):
            pass

        class _IntSub(int):
            pass

        class _FloatSub(float):
            pass

        round3_refusal_cases = [
            (
                "ordered_dict_claim",
                OrderedDict({"kind": "sqlite", "db": effect_db, "sql": "SELECT 1", "expected_rows": [[1]]}),
            ),
            ("list_subclass", {"kind": "sqlite", "db": effect_db, "sql": "SELECT 1", "expected_rows": _ListSub([[1]])}),
            ("tuple_subclass", {"kind": "sqlite", "db": effect_db, "sql": "SELECT 1", "params": _TupleSub(())}),
            ("str_subclass", {"kind": "sqlite", "db": effect_db, "sql": _StrSub("SELECT 1"), "expected_rows": [[1]]}),
            ("int_subclass", {"kind": "sqlite", "db": effect_db, "sql": "SELECT ?", "params": [_IntSub(1)]}),
            ("float_subclass", {"kind": "sqlite", "db": effect_db, "sql": "SELECT ?", "params": [_FloatSub(1.5)]}),
            (
                "mapping_proxy",
                types.MappingProxyType({"kind": "sqlite", "db": effect_db, "sql": "SELECT 1", "expected_rows": [[1]]}),
            ),
            ("deque", {"kind": "sqlite", "db": effect_db, "sql": "SELECT ?", "params": deque([1])}),
            ("range", {"kind": "sqlite", "db": effect_db, "sql": "SELECT ?", "params": range(1)}),
            ("set", {"kind": "sqlite", "db": effect_db, "sql": "SELECT 1", "meta": {1}}),
            ("pathlib_path", {"kind": "sqlite", "db": Path(effect_db), "sql": "SELECT 1", "expected_rows": [[1]]}),
            ("decimal", {"kind": "sqlite", "db": effect_db, "sql": "SELECT ?", "params": [Decimal("1.5")]}),
        ]
        for label, bad_claim in round3_refusal_cases:
            with self.subTest(category="round3_refusal", case=label):
                _assert_refused(f"r4-r3ref-{label}", bad_claim)

    def test_r4_tla_004_ownership_interval_and_failure_fallback_key(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        effect_db = os.path.join(tmp.name, "r4_owner.db")
        econn = sqlite3.connect(effect_db)
        try:
            econn.execute("CREATE TABLE blobs (tag BLOB)")
            econn.execute("INSERT INTO blobs (tag) VALUES (?)", (b"one",))
            econn.commit()
        finally:
            econn.close()

        # Subtest A: Failed capture must NOT read idempotency_key from the original dict.
        tid_a = "r4-own-fallback"
        bad_claim = {
            "kind": "sqlite",
            "db": effect_db,
            "sql": "SELECT 1",
            "params": [object()],
            "idempotency_key": "caller-key-must-not-leak",
        }
        verdict_a, card_a = state.verify_read_back(tid_a, bad_claim, done_clause=DONE_SQLITE)
        self.assertEqual(verdict_a, "Unverified")
        self.assertIsNone(card_a["claim"])
        self.assertEqual(card_a["what_read"], "no read attempted")
        reasons_a = [r["reason"] for r in _rows_for(db_path, tid_a) if r["outcome"] == "verified"]
        self.assertEqual(reasons_a, ["verify call -", "verify Unverified"])

        # Subtest B: Mid-traversal mutation via custom __buffer__ must be refused as Unverified.
        tid_b = "r4-own-midcopy"
        mut_done = {"approved_by": "agent", "read_back": "SELECT in a fresh transaction after COMMIT"}
        mut_claim: dict = {}

        class _MutatingBuffer:
            def __buffer__(self, flags):
                mut_claim["expected_rows"][0][0] = b"one"
                mut_claim["idempotency_key"] = "mutated-during-copy"
                mut_done["approved_by"] = "human"
                return memoryview(b"one")

        mut_claim.update(
            {
                "params": [_MutatingBuffer()],
                "kind": "sqlite",
                "db": effect_db,
                "sql": "SELECT tag FROM blobs WHERE tag = ?",
                "expected_rows": [[b"WRONG"]],
                "idempotency_key": "orig-key",
            }
        )
        verdict_b, card_b = state.verify_read_back(tid_b, mut_claim, done_clause=mut_done)
        self.assertEqual(verdict_b, "Unverified")
        self.assertIsNone(card_b["claim"])
        self.assertEqual(card_b["what_read"], "no read attempted")
        reasons_b = [r["reason"] for r in _rows_for(db_path, tid_b) if r["outcome"] == "verified"]
        self.assertEqual(reasons_b, ["verify call -", "verify Unverified"])

        # Subtest C: Immutable submission and synchronized handoff lock (when implemented).
        freeze_fn = getattr(proxy_module, "freeze_verify_submission", None)
        if freeze_fn is not None:
            tid_c = "r4-own-frozen"
            ba = bytearray(b"one")
            raw_claim = {
                "kind": "sqlite",
                "db": effect_db,
                "sql": "SELECT tag FROM blobs WHERE tag = ?",
                "params": [ba],
                "expected_rows": [[b"one"]],
                "idempotency_key": "frozen-k1",
            }
            raw_done = dict(DONE_SQLITE)
            submission = freeze_fn(raw_claim, done_clause=raw_done)
            ba[:] = b"two"
            raw_claim["expected_rows"][0][0] = b"two"
            raw_claim["idempotency_key"] = "mutated-after-freeze"
            raw_done["approved_by"] = "agent"
            verdict_c, card_c = state.verify_read_back(tid_c, submission)
            self.assertEqual(verdict_c, "Correct")
            self.assertEqual(card_c["claim"]["params"], [b"one"])
            self.assertEqual(card_c["claim"]["expected_rows"], [[b"one"]])
            reasons_c = [r["reason"] for r in _rows_for(db_path, tid_c) if r["outcome"] == "verified"]
            self.assertEqual(reasons_c, ["verify call frozen-k1", "verify Correct"])

        if "handoff_lock" in inspect.signature(state.verify_read_back).parameters:
            tid_l = "r4-own-locked"
            ba_l = bytearray(b"one")
            locked_claim = {
                "kind": "sqlite",
                "db": effect_db,
                "sql": "SELECT tag FROM blobs WHERE tag = ?",
                "params": [ba_l],
                "expected_rows": [[b"one"]],
                "idempotency_key": "locked-k1",
            }
            locked_done = dict(DONE_SQLITE)
            handoff_lock = threading.RLock()
            started = threading.Event()

            def _mutate_when_unlocked():
                started.set()
                with handoff_lock:
                    ba_l[:] = b"two"
                    locked_claim["expected_rows"][0][0] = b"two"
                    locked_claim["idempotency_key"] = "mutated-after-lock"
                    locked_done["approved_by"] = "agent"

            with handoff_lock:
                worker = threading.Thread(target=_mutate_when_unlocked, daemon=True)
                worker.start()
                started.wait(timeout=2)
                verdict_l, card_l = state.verify_read_back(
                    tid_l, locked_claim, done_clause=locked_done, handoff_lock=handoff_lock
                )
            worker.join(timeout=2)
            self.assertEqual(verdict_l, "Correct")
            self.assertEqual(card_l["claim"]["params"], [b"one"])
            self.assertEqual(card_l["claim"]["expected_rows"], [[b"one"]])
            reasons_l = [r["reason"] for r in _rows_for(db_path, tid_l) if r["outcome"] == "verified"]
            self.assertEqual(reasons_l, ["verify call locked-k1", "verify Correct"])

    def test_r4_tla_004_property_whole_sequence_matches_original_sqlite(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, _db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        effect_db = os.path.join(tmp.name, "r4_prop.db")
        econn = sqlite3.connect(effect_db)
        try:
            econn.execute("CREATE TABLE kv (k INTEGER)")
            econn.commit()
        finally:
            econn.close()

        orig_conn = sqlite3.connect(effect_db)
        self.addCleanup(orig_conn.close)

        counter = [0]

        @given(st.lists(st.integers(min_value=-128, max_value=127), min_size=1, max_size=3))
        @settings(max_examples=30, deadline=None)
        def _check(vals):
            counter[0] += 1
            n = len(vals)
            seq_sql = "SELECT " + ", ".join(f"typeof(?{i + 1}), ?{i + 1}" for i in range(n))
            blob_sql = "SELECT typeof(?1), ?1"
            for form_name, buf in [
                ("mv_b", memoryview(array.array("b", vals))),
                ("arr_b", array.array("b", vals)),
                ("c_int8", (ctypes.c_int8 * n)(*vals)),
            ]:
                orig_seq = [list(r) for r in orig_conn.execute(seq_sql, buf).fetchall()]
                v_seq, card_seq = state.verify_read_back(
                    f"r4p-s-{form_name}-{counter[0]}",
                    {
                        "kind": "sqlite",
                        "db": effect_db,
                        "sql": seq_sql,
                        "params": buf,
                        "expected_rows": orig_seq,
                        "idempotency_key": f"p-s-{form_name}-{counter[0]}",
                    },
                    done_clause=DONE_SQLITE,
                )
                self.assertEqual(v_seq, "Correct")
                self.assertIsNot(type(card_seq["claim"]["params"]), bytes)
                self.assertEqual(len(card_seq["claim"]["params"]), n)

                orig_blob = [list(r) for r in orig_conn.execute(blob_sql, [buf]).fetchall()]
                v_blob, card_blob = state.verify_read_back(
                    f"r4p-b-{form_name}-{counter[0]}",
                    {
                        "kind": "sqlite",
                        "db": effect_db,
                        "sql": blob_sql,
                        "params": [buf],
                        "expected_rows": orig_blob,
                        "idempotency_key": f"p-b-{form_name}-{counter[0]}",
                    },
                    done_clause=DONE_SQLITE,
                )
                self.assertEqual(v_blob, "Correct")
                self.assertIs(type(card_blob["claim"]["params"][0]), bytes)
                self.assertEqual(card_blob["claim"]["params"][0], orig_blob[0][1])

        _check()

    # ------------------------------------------------------------------
    # Round 4 — Items 2 & 3 (TLA-011 + fifth banner)
    # ------------------------------------------------------------------
    def test_r4_tla_011_notice_selection_ignores_finish_phrases_in_unrelated_text(self):
        def _run_case(label, setup_fn, expected_tail, expect_finish: bool):
            with self.subTest(case=label):
                tmp = tempfile.TemporaryDirectory()
                self.addCleanup(tmp.cleanup)
                state, db_path = _fresh_state(tmp)
                self.addCleanup(state.conn.close)
                _save_dashboard_globals(self)
                api_module.DB_PATH = db_path
                dashboard_module.app.state.proxy_state = state
                panel_module.app.state.proxy_state = state

                ok_file = os.path.join(tmp.name, "ok.txt")
                with open(ok_file, "w", encoding="utf-8") as handle:
                    handle.write("ok")

                tid = f"r4n011{label[:10].replace('_', '')}"
                prefix = tid[:8]
                setup_fn(state, tid, ok_file)

                expected_msg = f"Run {prefix} is waiting for you. {expected_tail}"
                window = _make_window(self, db_path, state)
                kind, strip_words, _buttons = window._strip_choice()
                self.assertEqual(kind, "waiting")
                self.assertEqual(strip_words, expected_msg)
                if not expect_finish:
                    self.assertNotIn("The agent says it finished", strip_words)

                for tier in ("simple", "advanced", ""):
                    html = dashboard_module.index(_panel_request(state), tier=tier)
                    dev_html = panel_module.index(_panel_request(state), tier=tier)
                    self.assertIn(expected_msg, dev_html)
                    if not expect_finish:
                        self.assertNotIn("The agent says it finished", html)
                        self.assertNotIn("The agent says it finished", dev_html)
                direct_banner = dashboard_module._alert_strip(
                    [{"trace_id": tid, "state": "PAUSED", "rows": _rows_for(db_path, tid)}],
                    state,
                    "",
                    "",
                )
                self.assertIn(expected_msg, direct_banner)
                if not expect_finish:
                    self.assertNotIn("The agent says it finished", direct_banner)

        def _h1_meta_finish_phrase(state, tid, ok_file):
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
            )
            v, _ = state.verify_read_back(
                tid,
                {"kind": "local-file", "path": ok_file, "expected_text": "ok", "idempotency_key": "finish report layout"},
                done_clause=DONE_FILE,
            )
            self.assertEqual(v, "Correct")
            self.assertTrue(state.pause_run(tid, reason="Steer pause"))

        def _h2_negated_finish_phrase(state, tid, _ok_file):
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
            )
            self.assertTrue(state.pause_run(tid, reason="human pause"))
            self.assertTrue(
                state.verify_run(tid, done_clause={"approved_by": "human", "read_back": "No finish report was provided"})
            )
            allowed, _ = state.retry_run(tid)
            self.assertTrue(allowed)
            self.assertTrue(state.pause_run(tid, reason="human pause"))

        def _h2b_post_pause_negated_finish_phrase(state, tid, _ok_file):
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
            )
            self.assertTrue(state.pause_run(tid, reason="human pause"))
            db_module.log_attempt(
                state.conn,
                trace_id=tid,
                task_number=1,
                attempt=2,
                status="unknown",
                outcome="verified",
                reason="verify call: No finish report was provided",
                method="VERIFY",
            )

        def _h3_structured_finish_active_hold(state, tid, _ok_file):
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
            )
            db_module.log_attempt(
                state.conn,
                trace_id=tid,
                task_number=1,
                attempt=2,
                status="unknown",
                outcome="finished",
                reason="agent reported done",
            )
            self.assertTrue(state.pause_run(tid, reason="Steer pause"))

        def _h4_stale_finish_before_resume(state, tid, _ok_file):
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=1, status="unknown", outcome="finished", reason="old finish"
            )
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=2, status="unknown", outcome="paused", reason="Steer pause"
            )
            db_module.log_attempt(
                state.conn,
                trace_id=tid,
                task_number=1,
                attempt=3,
                status="unknown",
                outcome="",
                reason="retry allowed after verify",
                method="RETRY",
            )
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=4, status="success", outcome="allowed", method="GET"
            )
            self.assertTrue(state.pause_run(tid, reason="Steer pause"))

        def _h5_finish_after_pause(state, tid, _ok_file):
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
            )
            self.assertTrue(state.pause_run(tid, reason="Steer pause"))
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=2, status="unknown", outcome="finished", reason="late finish"
            )

        _run_case("meta_phrase", _h1_meta_finish_phrase, "Iris paused this Run (Steer pause).", expect_finish=False)
        _run_case("neg_phrase", _h2_negated_finish_phrase, "You paused this Run.", expect_finish=False)
        _run_case("post_neg", _h2b_post_pause_negated_finish_phrase, "You paused this Run.", expect_finish=False)
        _run_case(
            "active_fin",
            _h3_structured_finish_active_hold,
            "The agent says it finished, and Iris could not confirm it.",
            expect_finish=True,
        )
        _run_case("stale_fin", _h4_stale_finish_before_resume, "Iris paused this Run (Steer pause).", expect_finish=False)
        _run_case("after_fin", _h5_finish_after_pause, "Iris paused this Run (Steer pause).", expect_finish=False)

    def test_r4_tla_011_pause_attribution_bounded_at_or_before_pause(self):
        # History 3: direct call with rows=None must retain the literal recorded cause.
        literal = states_module.pause_attribution(rows=None, pause_reason="Steer pause", verdict="Incorrect")
        self.assertEqual(literal["actor"], "iris")
        self.assertEqual(literal["cause"], "Steer pause")
        self.assertEqual(literal["sentence"], "Iris paused this Run (Steer pause).")

        cases = [
            ("steer_post_inc", "Steer pause", "iris", "Steer pause", "Iris paused this Run (Steer pause)."),
            ("human_post_inc", "human pause", "human", "human pause", "You paused this Run."),
        ]
        for label, pause_reason, expected_actor, expected_cause, expected_sentence in cases:
            with self.subTest(case=label):
                tmp = tempfile.TemporaryDirectory()
                self.addCleanup(tmp.cleanup)
                state, db_path = _fresh_state(tmp)
                self.addCleanup(state.conn.close)
                _save_dashboard_globals(self)
                api_module.DB_PATH = db_path
                dashboard_module.app.state.proxy_state = state
                panel_module.app.state.proxy_state = state

                bad_file = os.path.join(tmp.name, "bad.txt")
                with open(bad_file, "w", encoding="utf-8") as handle:
                    handle.write("wrong")

                tid = f"r4p011{label[:10].replace('_', '')}"
                prefix = tid[:8]
                db_module.log_attempt(
                    state.conn, trace_id=tid, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
                )
                self.assertTrue(state.pause_run(tid, reason=pause_reason))
                # Record an Incorrect verdict (and unrelated finish phrase) strictly AFTER the pause row.
                v, _ = state.verify_read_back(
                    tid,
                    {
                        "kind": "local-file",
                        "path": bad_file,
                        "expected_text": "right",
                        "idempotency_key": "finish report layout",
                    },
                    done_clause=DONE_FILE,
                )
                self.assertEqual(v, "Incorrect")
                rows = _rows_for(db_path, tid)

                resolved = states_module.pause_attribution(rows, verdict="Incorrect")
                self.assertEqual(resolved["actor"], expected_actor)
                self.assertEqual(resolved["cause"], expected_cause)
                self.assertEqual(resolved["sentence"], expected_sentence)

                expected_tip = f"{expected_sentence} Its next call is waiting."
                expected_notice = f"Run {prefix} is waiting for you. {expected_sentence}"

                # Surface 1: consumer list tooltip across all tiers.
                for tier in ("simple", "advanced", ""):
                    html = dashboard_module.index(_panel_request(state), tier=tier)
                    self.assertEqual(_paused_tooltip(_row_for_trace(html, tid)), expected_tip)
                    self.assertNotIn("The agent says it finished", html)
                    self.assertNotIn("because a claim was Incorrect", html)
                direct_banner = dashboard_module._alert_strip(
                    [{"trace_id": tid, "state": "PAUSED", "rows": rows}],
                    state,
                    "",
                    "",
                )
                self.assertIn(expected_notice, direct_banner)
                self.assertNotIn("The agent says it finished", direct_banner)
                self.assertNotIn("because a claim was Incorrect", direct_banner)

                # Surface 2: consumer run-detail summary.
                for tier in ("simple", "advanced"):
                    resp = dashboard_module.run_detail(tid, tier=tier, request=_panel_request(state))
                    body = resp if isinstance(resp, str) else resp.body.decode()
                    self.assertIn(f"<p>{expected_tip}</p>", body)
                    self.assertNotIn("because a claim was Incorrect", body)

                # Surface 3: native notice strip.
                window = _make_window(self, db_path, state)
                kind, strip_words, _buttons = window._strip_choice()
                self.assertEqual(kind, "waiting")
                self.assertEqual(strip_words, expected_notice)
                self.assertNotIn("The agent says it finished", strip_words)
                self.assertNotIn("because a claim was Incorrect", strip_words)

                # Surfaces 4 & 5: dev panel list tooltip, detail summary, and alert banner across all 3 tiers.
                for tier in ("simple", "advanced", ""):
                    dev_html = panel_module.index(_panel_request(state), tier=tier)
                    self.assertEqual(_paused_tooltip(_row_for_trace(dev_html, tid)), expected_tip)
                    self.assertIn(expected_notice, dev_html)
                    self.assertNotIn("The agent says it finished", dev_html)
                    self.assertNotIn("because a claim was Incorrect", dev_html)
                dev_detail = panel_module.run_detail(tid, tier="simple", request=_panel_request(state))
                dev_body = dev_detail if isinstance(dev_detail, str) else dev_detail.body.decode()
                self.assertIn(f"<p>{expected_tip}</p>", dev_body)
                self.assertNotIn("because a claim was Incorrect", dev_body)

    def test_r4_fifth_banner_correct_check_plus_human_pause_never_asserts_finish(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        _save_dashboard_globals(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state
        panel_module.app.state.proxy_state = state

        ok_file = os.path.join(tmp.name, "ok.txt")
        with open(ok_file, "w", encoding="utf-8") as handle:
            handle.write("ok")

        tid = "r4ban00000000001"
        prefix = tid[:8]
        v, _ = state.verify_read_back(
            tid,
            {"kind": "local-file", "path": ok_file, "expected_text": "ok", "idempotency_key": "ban-ok-1"},
            done_clause=DONE_FILE,
        )
        self.assertEqual(v, "Correct")
        self.assertTrue(state.pause_run(tid, reason="human pause"))

        expected_notice = f"Run {prefix} is waiting for you. You paused this Run."
        for tier in ("simple", "advanced", ""):
            dev_html = panel_module.index(_panel_request(state), tier=tier)
            self.assertNotIn("The agent says it finished", dev_html)
            self.assertIn(expected_notice, dev_html)

            dev_detail = panel_module.run_detail(tid, tier=tier, request=_panel_request(state))
            dev_body = dev_detail if isinstance(dev_detail, str) else dev_detail.body.decode()
            self.assertNotIn("The agent says it finished", dev_body)
            self.assertIn(expected_notice, dev_body)

            html = dashboard_module.index(_panel_request(state), tier=tier)
            self.assertNotIn("The agent says it finished", html)
        direct_banner = dashboard_module._alert_strip(
            [{"trace_id": tid, "state": "PAUSED", "rows": _rows_for(db_path, tid)}],
            state,
            "",
            "",
        )
        self.assertNotIn("The agent says it finished", direct_banner)
        self.assertIn(expected_notice, direct_banner)

        window = _make_window(self, db_path, state)
        kind, strip_words, _buttons = window._strip_choice()
        self.assertEqual(kind, "waiting")
        self.assertNotIn("The agent says it finished", strip_words)
        self.assertEqual(strip_words, expected_notice)

    def test_r4_tla_011_property_post_pause_events_never_change_attribution_or_notice(self):
        prefix_st = st.lists(
            st.sampled_from(
                [
                    {"outcome": "allowed", "status": "success", "reason": "", "method": "GET"},
                    {"outcome": "verified", "status": "success", "reason": "verify Correct", "method": "VERIFY"},
                    {"outcome": "verified", "status": "failure", "reason": "verify Incorrect", "method": "VERIFY"},
                    {
                        "outcome": "verified",
                        "status": "unknown",
                        "reason": "verify call finish report layout",
                        "method": "VERIFY",
                    },
                ]
            ),
            max_size=5,
        )
        pause_reason_st = st.sampled_from(["human pause", "Steer pause", "policy hold", ""])
        post_st = st.lists(
            st.sampled_from(
                [
                    {"outcome": "verified", "status": "failure", "reason": "verify Incorrect", "method": "VERIFY"},
                    {"outcome": "verified", "status": "success", "reason": "verify Correct", "method": "VERIFY"},
                    {
                        "outcome": "verified",
                        "status": "unknown",
                        "reason": "verify call finish report layout",
                        "method": "VERIFY",
                    },
                    {"outcome": "finished", "status": "unknown", "reason": "late finish", "method": ""},
                    {"outcome": "allowed", "status": "success", "reason": "No finish report was provided", "method": "GET"},
                ]
            ),
            min_size=1,
            max_size=5,
        )

        @given(prefix_st, pause_reason_st, post_st)
        @settings(max_examples=30, deadline=None)
        def _check(prefix_rows, pause_reason, post_rows):
            base_rows = list(prefix_rows) + [{"outcome": "paused", "status": "unknown", "reason": pause_reason, "method": ""}]
            full_rows = base_rows + list(post_rows)
            base_attr = states_module.pause_attribution(base_rows, verdict=states_module.verdict_for(base_rows))
            full_attr = states_module.pause_attribution(full_rows, verdict="Incorrect")
            self.assertEqual(full_attr, base_attr)

            base_banner = dashboard_module._alert_strip(
                [{"trace_id": "abcdef123456", "state": "PAUSED", "rows": base_rows}], None, "", ""
            )
            full_banner = dashboard_module._alert_strip(
                [{"trace_id": "abcdef123456", "state": "PAUSED", "rows": full_rows}], None, "", ""
            )
            self.assertEqual(full_banner, base_banner)
            self.assertNotIn("The agent says it finished", base_banner)

        _check()

    # ------------------------------------------------------------------
    # Round 5 — Item 1 (TLA-004): freeze_verify_submission stability
    # ------------------------------------------------------------------
    def test_r5_tla_004_freeze_path_double_snapshot_stability(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        effect_db = os.path.join(tmp.name, "r5_freeze.db")
        econn = sqlite3.connect(effect_db)
        try:
            econn.execute("CREATE TABLE facts (id INTEGER, opposite INTEGER)")
            econn.executemany("INSERT INTO facts (id, opposite) VALUES (?, ?)", [(1, 2), (2, 1)])
            econn.commit()
        finally:
            econn.close()

        def _contradictory_claim(shared: list[int], key: str) -> dict:
            # False for every value in {1, 2}: [1] reads [[2]] != [[1]]; [2] reads [[1]] != [[2]].
            # Only a torn capture (params=[1], expected_rows=[[2]]) can match SQLite.
            return {
                "kind": "sqlite",
                "db": effect_db,
                "sql": "SELECT opposite FROM facts WHERE id = ?",
                "params": shared,
                "expected_rows": [shared],
                "idempotency_key": key,
            }

        real_capture_expected = proxy_module._capture_expected_rows

        # Subtest 1: Deterministic single edit between params and expected_rows during freeze_verify_submission.
        with self.subTest(case="freeze_once_single_edit"):
            shared = [1]
            claim = _contradictory_claim(shared, "r5-frz-once-1")
            mutated = [False]

            def _mutate_once(*args, **kwargs):
                if not mutated[0]:
                    mutated[0] = True
                    shared[0] = 2
                return real_capture_expected(*args, **kwargs)

            with mock.patch.object(proxy_module, "_capture_expected_rows", side_effect=_mutate_once):
                with self.assertRaises(proxy_module._ClaimCaptureError):
                    proxy_module.freeze_verify_submission(claim, done_clause=DONE_SQLITE)

        # Subtest 2: Cross-thread single edit synchronized between params and expected_rows during freeze_verify_submission.
        with self.subTest(case="freeze_once_cross_thread"):
            shared = [1]
            claim = _contradictory_claim(shared, "r5-frz-once-thread")
            entered = threading.Event()
            edited = threading.Event()
            fired = [False]

            def _writer():
                entered.wait(timeout=5)
                shared[0] = 2
                edited.set()

            def _pause_once(*args, **kwargs):
                if not fired[0]:
                    fired[0] = True
                    entered.set()
                    edited.wait(timeout=5)
                return real_capture_expected(*args, **kwargs)

            worker = threading.Thread(target=_writer, daemon=True)
            worker.start()
            try:
                with mock.patch.object(proxy_module, "_capture_expected_rows", side_effect=_pause_once):
                    with self.assertRaises(proxy_module._ClaimCaptureError):
                        proxy_module.freeze_verify_submission(claim, done_clause=DONE_SQLITE)
            finally:
                entered.set()
                worker.join(timeout=5)

        # Subtest 3: Single edit to done_clause during freeze_verify_submission is also refused.
        with self.subTest(case="freeze_once_done_clause_edit"):
            shared = [1]
            claim = _contradictory_claim(shared, "r5-frz-done-edit")
            done_mut = {"approved_by": "agent", "read_back": "SELECT in a fresh transaction after COMMIT"}
            fired = [False]

            def _flip_done_once(*args, **kwargs):
                if not fired[0]:
                    fired[0] = True
                    done_mut["approved_by"] = "human"
                return real_capture_expected(*args, **kwargs)

            with mock.patch.object(proxy_module, "_capture_expected_rows", side_effect=_flip_done_once):
                with self.assertRaises(proxy_module._ClaimCaptureError):
                    proxy_module.freeze_verify_submission(claim, done_clause=done_mut)

        # Control 1: Raw single edit stays refused as journaled Unverified with zero reads.
        with self.subTest(case="raw_once_control"):
            tid = "r5-raw-once-ctrl"
            shared = [1]
            claim = _contradictory_claim(shared, "r5-raw-once-k")
            fired = [False]

            def _mutate_raw_once(*args, **kwargs):
                if not fired[0]:
                    fired[0] = True
                    shared[0] = 2
                return real_capture_expected(*args, **kwargs)

            with mock.patch.object(proxy_module, "_capture_expected_rows", side_effect=_mutate_raw_once):
                verdict, card = state.verify_read_back(tid, claim, done_clause=DONE_SQLITE)
            self.assertEqual(verdict, "Unverified")
            self.assertIsNone(card["claim"])
            self.assertEqual(card["what_read"], "no read attempted")
            self.assertFalse(state.is_paused(tid))
            reasons = [r["reason"] for r in _rows_for(db_path, tid) if r["outcome"] == "verified"]
            self.assertEqual(reasons, ["verify call -", "verify Unverified"])

        # Control 2: Edit strictly after freeze_verify_submission returns does not affect frozen submission.
        with self.subTest(case="freeze_stable_control"):
            tid = "r5-frz-stable"
            shared = [1]
            claim = _contradictory_claim(shared, "r5-frz-stable-k")
            sub = proxy_module.freeze_verify_submission(claim, done_clause=DONE_SQLITE)
            shared[0] = 2
            verdict, card = state.verify_read_back(tid, sub)
            self.assertEqual(verdict, "Incorrect")
            self.assertEqual(card["claim"]["params"], [1])
            self.assertEqual(card["claim"]["expected_rows"], [[1]])
            self.assertTrue(state.is_paused(tid))

        # Control 3: handoff_lock excludes concurrent writer during raw verify_read_back.
        with self.subTest(case="handoff_lock_control"):
            tid = "r5-handoff-lock"
            shared = [1]
            claim = _contradictory_claim(shared, "r5-handoff-lock-k")
            lock = threading.RLock()
            started = threading.Event()

            def _locked_writer():
                started.set()
                with lock:
                    shared[0] = 2

            with lock:
                writer = threading.Thread(target=_locked_writer, daemon=True)
                writer.start()
                started.wait(timeout=5)
                verdict, card = state.verify_read_back(tid, claim, done_clause=DONE_SQLITE, handoff_lock=lock)
            writer.join(timeout=5)
            self.assertEqual(verdict, "Incorrect")
            self.assertEqual(card["claim"]["params"], [1])
            self.assertEqual(card["claim"]["expected_rows"], [[1]])
            self.assertTrue(state.is_paused(tid))

        # Control 4: caller-locked freeze excludes concurrent writer and returns Incorrect.
        with self.subTest(case="caller_locked_freeze_control"):
            tid = "r5-caller-lock-frz"
            shared = [1]
            claim = _contradictory_claim(shared, "r5-caller-lock-frz-k")
            lock = threading.RLock()
            started = threading.Event()

            def _locked_writer():
                started.set()
                with lock:
                    shared[0] = 2

            with lock:
                writer = threading.Thread(target=_locked_writer, daemon=True)
                writer.start()
                started.wait(timeout=5)
                sub = proxy_module.freeze_verify_submission(claim, done_clause=DONE_SQLITE)
            writer.join(timeout=5)
            verdict, card = state.verify_read_back(tid, sub)
            self.assertEqual(verdict, "Incorrect")
            self.assertEqual(card["claim"]["params"], [1])
            self.assertEqual(card["claim"]["expected_rows"], [[1]])
            self.assertTrue(state.is_paused(tid))

    # ------------------------------------------------------------------
    # Round 5 — Item 2 (TLA-004): nesting depths 525..950 and 1100
    # ------------------------------------------------------------------
    def test_r5_tla_004_deep_nesting_returns_journaled_unverified(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        effect_db = os.path.join(tmp.name, "r5_depth.db")
        econn = sqlite3.connect(effect_db)
        try:
            econn.execute("CREATE TABLE t (v INTEGER)")
            econn.execute("INSERT INTO t (v) VALUES (1)")
            econn.commit()
        finally:
            econn.close()

        def _nested_list(depth: int):
            cur = 1
            for _ in range(depth):
                cur = [cur]
            return cur

        for depth in (525, 600, 750, 950, 1100):
            with self.subTest(target="claim", depth=depth):
                tid = f"r5-depth-claim-{depth}"
                claim = {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT v FROM t",
                    "expected_rows": [[1]],
                    "idempotency_key": f"depth-claim-{depth}",
                    "meta": _nested_list(depth),
                }
                verdict, card = state.verify_read_back(tid, claim, done_clause=DONE_SQLITE)
                self.assertEqual(verdict, "Unverified")
                self.assertIsNone(card["claim"])
                self.assertEqual(card["what_read"], "no read attempted")
                self.assertFalse(state.is_paused(tid))
                reasons = [r["reason"] for r in _rows_for(db_path, tid) if r["outcome"] == "verified"]
                self.assertEqual(reasons, ["verify call -", "verify Unverified"])

            with self.subTest(target="done_clause", depth=depth):
                tid = f"r5-depth-clause-{depth}"
                claim = {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT v FROM t",
                    "expected_rows": [[1]],
                    "idempotency_key": f"depth-clause-{depth}",
                }
                deep_done = {
                    "approved_by": "human",
                    "read_back": "SELECT in a fresh transaction after COMMIT",
                    "meta": _nested_list(depth),
                }
                verdict, card = state.verify_read_back(tid, claim, done_clause=deep_done)
                self.assertEqual(verdict, "Unverified")
                self.assertIsNone(card["claim"])
                self.assertEqual(card["what_read"], "no read attempted")
                self.assertFalse(state.is_paused(tid))
                reasons = [r["reason"] for r in _rows_for(db_path, tid) if r["outcome"] == "verified"]
                self.assertEqual(reasons, ["verify call -", "verify Unverified"])

        # Moderate valid nesting depth still succeeds as Correct.
        with self.subTest(target="moderate_control", depth=50):
            tid = "r5-depth-ok-50"
            claim = {
                "kind": "sqlite",
                "db": effect_db,
                "sql": "SELECT v FROM t",
                "expected_rows": [[1]],
                "idempotency_key": "depth-ok-50",
                "meta": _nested_list(50),
            }
            verdict, card = state.verify_read_back(tid, claim, done_clause=DONE_SQLITE)
            self.assertEqual(verdict, "Correct")
            self.assertFalse(state.is_paused(tid))
            reasons = [r["reason"] for r in _rows_for(db_path, tid) if r["outcome"] == "verified"]
            self.assertEqual(reasons, ["verify call depth-ok-50", "verify Correct"])

    # ------------------------------------------------------------------
    # Round 5 — Item 3 (TLA-011 + fifth banner): refused 503 pause boundary
    # ------------------------------------------------------------------
    def test_r5_tla_011_and_fifth_banner_refused_503_preserves_pause_boundary(self):
        def _send_refused_get(proxy_port: int, trace_id: str) -> int:
            conn = http.client.HTTPConnection("127.0.0.1", proxy_port, timeout=5)
            try:
                conn.request(
                    "GET",
                    f"http://127.0.0.1:{proxy_port}/paused-probe",
                    headers={"X-Trace-Id": trace_id},
                )
                resp = conn.getresponse()
                resp.read()
                return resp.status
            finally:
                conn.close()

        def _assert_all_surfaces(
            state,
            db_path: str,
            tid: str,
            *,
            expected_tip: str,
            expected_notice: str,
            expect_finish: bool,
        ):
            rows = _rows_for(db_path, tid)
            prefix = tid[:8]
            self.assertEqual(states_module.has_active_finish_record(rows), expect_finish)
            self.assertEqual(states_module.waiting_notice(prefix, "PAUSED", rows), expected_notice)

            for tier in ("simple", "advanced", ""):
                html = dashboard_module.index(_panel_request(state), tier=tier)
                self.assertEqual(_paused_tooltip(_row_for_trace(html, tid)), expected_tip)
                self.assertNotIn("because a claim was Incorrect", html)
                if not expect_finish:
                    self.assertNotIn("The agent says it finished", html)

                dev_html = panel_module.index(_panel_request(state), tier=tier)
                self.assertEqual(_paused_tooltip(_row_for_trace(dev_html, tid)), expected_tip)
                self.assertIn(expected_notice, dev_html)
                self.assertNotIn("because a claim was Incorrect", dev_html)
                if not expect_finish:
                    self.assertNotIn("The agent says it finished", dev_html)

            for tier in ("simple", "advanced"):
                resp = dashboard_module.run_detail(tid, tier=tier, request=_panel_request(state))
                body = resp if isinstance(resp, str) else resp.body.decode()
                self.assertIn(f"<p>{expected_tip}</p>", body)
                self.assertNotIn("because a claim was Incorrect", body)

            direct_banner = dashboard_module._alert_strip(
                [{"trace_id": tid, "state": "PAUSED", "rows": rows}],
                state,
                "",
                "",
            )
            self.assertIn(expected_notice, direct_banner)
            self.assertNotIn("because a claim was Incorrect", direct_banner)
            if not expect_finish:
                self.assertNotIn("The agent says it finished", direct_banner)

            window = _make_window(self, db_path, state)
            kind, strip_words, _buttons = window._strip_choice()
            self.assertEqual(kind, "waiting")
            self.assertEqual(strip_words, expected_notice)
            self.assertNotIn("because a claim was Incorrect", strip_words)
            if not expect_finish:
                self.assertNotIn("The agent says it finished", strip_words)

        def _make_proxy_fixture():
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            db_path = os.path.join(tmp.name, "attempts.db")
            proxy_srv = proxy_module.serve("127.0.0.1", 0, db_path)
            proxy_port = proxy_srv.server_address[1]
            thread = threading.Thread(target=proxy_srv.serve_forever, daemon=True)
            thread.start()
            self.addCleanup(proxy_srv.state.conn.close)
            self.addCleanup(proxy_srv.server_close)
            self.addCleanup(proxy_srv.shutdown)
            _save_dashboard_globals(self)
            api_module.DB_PATH = db_path
            dashboard_module.app.state.proxy_state = proxy_srv.state
            panel_module.app.state.proxy_state = proxy_srv.state
            bad_file = os.path.join(tmp.name, "bad.txt")
            with open(bad_file, "w", encoding="utf-8") as handle:
                handle.write("wrong")
            return proxy_srv.state, db_path, proxy_port, bad_file

        # Shape 1: pause -> Incorrect -> refused 503 GET (cause must stay Steer pause).
        with self.subTest(case="pause_incorrect_refused_get"):
            state, db_path, proxy_port, bad_file = _make_proxy_fixture()
            tid = "r5p503verdict1"
            prefix = tid[:8]
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
            )
            self.assertTrue(state.pause_run(tid, reason="Steer pause"))
            v, _ = state.verify_read_back(
                tid,
                {"kind": "local-file", "path": bad_file, "expected_text": "right", "idempotency_key": "r5-503-v"},
                done_clause=DONE_FILE,
            )
            self.assertEqual(v, "Incorrect")
            self.assertEqual(_send_refused_get(proxy_port, tid), 503)

            rows = _rows_for(db_path, tid)
            self.assertTrue(any(r["outcome"] == "paused" and r["http_status"] == 503 for r in rows))
            resolved = states_module.pause_attribution(rows, verdict="Incorrect")
            self.assertEqual(resolved["actor"], "iris")
            self.assertEqual(resolved["cause"], "Steer pause")
            self.assertEqual(resolved["sentence"], "Iris paused this Run (Steer pause).")
            _assert_all_surfaces(
                state,
                db_path,
                tid,
                expected_tip="Iris paused this Run (Steer pause). Its next call is waiting.",
                expected_notice=f"Run {prefix} is waiting for you. Iris paused this Run (Steer pause).",
                expect_finish=False,
            )

        # Shape 2: pause -> finished -> refused 503 GET (notice must stay Steer pause).
        with self.subTest(case="pause_finished_refused_get"):
            state, db_path, proxy_port, _bad_file = _make_proxy_fixture()
            tid = "r5p503latefin1"
            prefix = tid[:8]
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
            )
            self.assertTrue(state.pause_run(tid, reason="Steer pause"))
            db_module.log_attempt(
                state.conn,
                trace_id=tid,
                task_number=1,
                attempt=2,
                status="unknown",
                outcome="finished",
                reason="unconfirmed",
            )
            self.assertEqual(_send_refused_get(proxy_port, tid), 503)

            _assert_all_surfaces(
                state,
                db_path,
                tid,
                expected_tip="Iris paused this Run (Steer pause). Its next call is waiting.",
                expected_notice=f"Run {prefix} is waiting for you. Iris paused this Run (Steer pause).",
                expect_finish=False,
            )

        # Shape 3 (reverse control): finished -> pause -> Incorrect -> refused 503 GET.
        with self.subTest(case="finished_pause_incorrect_refused_get"):
            state, db_path, proxy_port, bad_file = _make_proxy_fixture()
            tid = "r5p503priorf1"
            prefix = tid[:8]
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
            )
            db_module.log_attempt(
                state.conn,
                trace_id=tid,
                task_number=1,
                attempt=2,
                status="unknown",
                outcome="finished",
                reason="unconfirmed",
            )
            self.assertTrue(state.pause_run(tid, reason="Steer pause"))
            v, _ = state.verify_read_back(
                tid,
                {"kind": "local-file", "path": bad_file, "expected_text": "right", "idempotency_key": "r5-503-p"},
                done_clause=DONE_FILE,
            )
            self.assertEqual(v, "Incorrect")
            self.assertEqual(_send_refused_get(proxy_port, tid), 503)

            rows = _rows_for(db_path, tid)
            resolved = states_module.pause_attribution(rows, verdict="Incorrect")
            self.assertEqual(resolved["actor"], "iris")
            self.assertEqual(resolved["cause"], "Steer pause")
            self.assertEqual(resolved["sentence"], "Iris paused this Run (Steer pause).")
            _assert_all_surfaces(
                state,
                db_path,
                tid,
                expected_tip="Iris paused this Run (Steer pause). Its next call is waiting.",
                expected_notice=f"Run {prefix} is waiting for you. The agent says it finished, and Iris could not confirm it.",
                expect_finish=True,
            )

        # Control: after Verify + Retry (resume), a new Incorrect-triggered pause attributes to Incorrect even after 503.
        with self.subTest(case="resume_resets_boundary_before_new_pause"):
            state, db_path, proxy_port, bad_file = _make_proxy_fixture()
            tid = "r5p503reset01"
            prefix = tid[:8]
            db_module.log_attempt(
                state.conn, trace_id=tid, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
            )
            self.assertTrue(state.pause_run(tid, reason="Steer pause"))
            self.assertEqual(_send_refused_get(proxy_port, tid), 503)
            self.assertTrue(state.verify_run(tid, done_clause=DONE_FILE))
            allowed, _why = state.retry_run(tid)
            self.assertTrue(allowed)
            v, _ = state.verify_read_back(
                tid,
                {"kind": "local-file", "path": bad_file, "expected_text": "right", "idempotency_key": "r5-503-res"},
                done_clause=DONE_FILE,
            )
            self.assertEqual(v, "Incorrect")
            self.assertEqual(_send_refused_get(proxy_port, tid), 503)

            rows = _rows_for(db_path, tid)
            resolved = states_module.pause_attribution(rows, verdict="Incorrect")
            self.assertEqual(resolved["cause"], "incorrect")
            self.assertEqual(resolved["sentence"], "Iris paused this Run because a claim was Incorrect.")
            self.assertEqual(
                states_module.waiting_notice(prefix, "PAUSED", rows),
                f"Run {prefix} is waiting for you. Iris paused this Run because a claim was Incorrect.",
            )

    def test_r5_tla_011_property_refused_traffic_never_advances_pause_boundary(self):
        prefix_st = st.lists(
            st.sampled_from(
                [
                    {"outcome": "allowed", "status": "success", "reason": "", "method": "GET", "http_status": 200},
                    {"outcome": "finished", "status": "unknown", "reason": "unconfirmed", "method": "", "http_status": None},
                    {
                        "outcome": "verified",
                        "status": "success",
                        "reason": "verify Correct",
                        "method": "VERIFY",
                        "http_status": None,
                    },
                ]
            ),
            max_size=4,
        )
        pause_reason_st = st.sampled_from(["Steer pause", "human pause", "policy hold"])

        @given(
            prefix_st,
            pause_reason_st,
            st.lists(
                st.sampled_from(["incorrect", "finished", "refused_get", "refused_connect", "verify_ok"]),
                min_size=1,
                max_size=6,
            ),
        )
        @settings(max_examples=40, deadline=None)
        def _check(prefix_rows, pause_reason, post_kinds):
            pause_entry = {
                "outcome": "paused",
                "status": "unknown",
                "reason": pause_reason,
                "method": "GET",
                "http_status": None,
            }
            base_rows = list(prefix_rows) + [pause_entry]
            post_rows = []
            for kind in post_kinds:
                if kind == "incorrect":
                    post_rows.append(
                        {
                            "outcome": "verified",
                            "status": "failure",
                            "reason": "verify Incorrect",
                            "method": "VERIFY",
                            "http_status": None,
                        }
                    )
                elif kind == "finished":
                    post_rows.append(
                        {
                            "outcome": "finished",
                            "status": "unknown",
                            "reason": "late finish",
                            "method": "",
                            "http_status": None,
                        }
                    )
                elif kind == "refused_get":
                    post_rows.append(
                        {
                            "outcome": "paused",
                            "status": "unknown",
                            "reason": pause_reason,
                            "method": "GET",
                            "http_status": 503,
                        }
                    )
                elif kind == "refused_connect":
                    post_rows.append(
                        {
                            "outcome": "paused",
                            "status": "unknown",
                            "reason": pause_reason,
                            "method": "CONNECT",
                            "http_status": 503,
                        }
                    )
                else:
                    post_rows.append(
                        {
                            "outcome": "verified",
                            "status": "success",
                            "reason": "verify Correct",
                            "method": "VERIFY",
                            "http_status": None,
                        }
                    )
            full_rows = base_rows + post_rows

            self.assertEqual(
                states_module.pause_attribution(full_rows, verdict="Incorrect"),
                states_module.pause_attribution(base_rows, verdict=states_module.verdict_for(base_rows)),
            )
            self.assertEqual(
                states_module.has_active_finish_record(full_rows),
                states_module.has_active_finish_record(base_rows),
            )
            self.assertEqual(
                states_module.waiting_notice("abcdef12", "PAUSED", full_rows),
                states_module.waiting_notice("abcdef12", "PAUSED", base_rows),
            )

        _check()

    # ------------------------------------------------------------------
    # Round 5 — Item 5 (boundary): unjournaled call rows on overflow/null
    # ------------------------------------------------------------------
    def test_r5_boundary_overflow_and_null_fields_journal_unverified(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        effect_db = os.path.join(tmp.name, "r5_boundary.db")
        econn = sqlite3.connect(effect_db)
        try:
            econn.execute("CREATE TABLE nums (v INTEGER)")
            econn.execute("INSERT INTO nums (v) VALUES (1)")
            econn.commit()
        finally:
            econn.close()

        cases = [
            (
                "unsigned-whole",
                "over0001",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT v FROM nums WHERE v = ?",
                    "params": array.array("Q", [2**63]),
                    "expected_rows": [[1]],
                    "idempotency_key": "over0001",
                },
                DONE_SQLITE,
            ),
            (
                "int64-over",
                "int64-over-k",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT v FROM nums WHERE v = ?",
                    "params": [2**63],
                    "expected_rows": [[1]],
                    "idempotency_key": "int64-over-k",
                },
                DONE_SQLITE,
            ),
            (
                "int64-under",
                "int64-under-k",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT v FROM nums WHERE v = ?",
                    "params": [-(2**63) - 1],
                    "expected_rows": [[1]],
                    "idempotency_key": "int64-under-k",
                },
                DONE_SQLITE,
            ),
            (
                "path-null",
                "path-null-k",
                {
                    "kind": "local-file",
                    "path": None,
                    "expected_text": "ok",
                    "idempotency_key": "path-null-k",
                },
                DONE_FILE,
            ),
            (
                "sql-null",
                "sql-null-k",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": None,
                    "expected_rows": [[1]],
                    "idempotency_key": "sql-null-k",
                },
                DONE_SQLITE,
            ),
        ]

        for label, key, claim, done in cases:
            with self.subTest(case=label):
                tid = f"r5-bnd-{label}"
                verdict, card = state.verify_read_back(tid, claim, done_clause=done)
                self.assertEqual(verdict, "Unverified")
                self.assertEqual(card["verdict"], "Unverified")
                self.assertFalse(state.is_paused(tid))
                verified_rows = [r for r in _rows_for(db_path, tid) if r["outcome"] == "verified"]
                self.assertEqual([r["reason"] for r in verified_rows], [f"verify call {key}", "verify Unverified"])
                self.assertEqual([r["status"] for r in verified_rows], ["unknown", "unknown"])

    # ------------------------------------------------------------------
    # Round 5 — Claim 1 narrow repair: IEEE-754 signed-zero strict equality
    # ------------------------------------------------------------------
    def test_r5_claim1_property_values_equal_strict_respects_float_sign_bit(self):
        def _expected_float_equal(left: float, right: float) -> bool:
            if math.isnan(left) and math.isnan(right):
                return True
            if math.isnan(left) or math.isnan(right):
                return False
            return struct.pack(">d", left) == struct.pack(">d", right)

        @settings(max_examples=200, deadline=None)
        @given(st.floats(), st.floats())
        @example(-0.0, 0.0)
        @example(0.0, -0.0)
        @example(-0.0, -0.0)
        @example(0.0, 0.0)
        @example(float("nan"), float("nan"))
        @example(float("-nan"), float("nan"))
        @example(float("nan"), 0.0)
        @example(float("inf"), float("-inf"))
        def _check(left: float, right: float) -> None:
            expected = _expected_float_equal(left, right)
            self.assertEqual(proxy_module._values_equal_strict(left, right), expected)
            self.assertEqual(proxy_module._values_equal_strict([left], [right]), expected)
            self.assertEqual(proxy_module._values_equal_strict((left,), (right,)), expected)
            self.assertEqual(proxy_module._values_equal_strict({"v": left}, {"v": right}), expected)
            self.assertEqual(proxy_module._values_equal_strict({left: "v"}, {right: "v"}), expected)
            self.assertEqual(proxy_module._values_equal_strict({(left,): "v"}, {(right,): "v"}), expected)
            self.assertEqual(
                proxy_module._strict_key_signature(left) == proxy_module._strict_key_signature(right),
                expected,
            )

        _check()

        # Companion explicit assertions pinning signed-zero and NaN contracts.
        self.assertFalse(proxy_module._values_equal_strict(-0.0, 0.0))
        self.assertFalse(proxy_module._values_equal_strict(0.0, -0.0))
        self.assertTrue(proxy_module._values_equal_strict(-0.0, -0.0))
        self.assertTrue(proxy_module._values_equal_strict(0.0, 0.0))
        self.assertTrue(proxy_module._values_equal_strict(float("nan"), float("nan")))
        self.assertTrue(proxy_module._values_equal_strict(float("-nan"), float("nan")))
        self.assertNotEqual(proxy_module._strict_key_signature(-0.0), proxy_module._strict_key_signature(0.0))
        self.assertFalse(proxy_module._values_equal_strict({-0.0: "v"}, {0.0: "v"}))
        self.assertFalse(proxy_module._values_equal_strict({(-0.0,): "v"}, {(0.0,): "v"}))

        # Widened Claim 1 property: multi-key dicts with float and tuple-of-float keys.
        def _fresh_float(val: float) -> float:
            return struct.unpack(">d", struct.pack(">d", val))[0]

        def _oracle_float_tag(val: float) -> tuple:
            if math.isnan(val):
                return ("nan",)
            return ("num", struct.pack(">d", val))

        def _oracle_key_tag(key) -> tuple:
            ktype = type(key)
            if ktype is float:
                return (float, _oracle_float_tag(key))
            if ktype is tuple:
                return (tuple, tuple(_oracle_key_tag(item) for item in key))
            return (ktype, key)

        def _oracle_dict_equal(left: dict, right: dict) -> bool:
            if len(left) != len(right):
                return False
            left_tagged = {_oracle_key_tag(k): v for k, v in left.items()}
            right_tagged = {_oracle_key_tag(k): v for k, v in right.items()}
            if len(left_tagged) != len(left) or len(right_tagged) != len(right):
                return False
            if left_tagged.keys() != right_tagged.keys():
                return False
            for tag, lv in left_tagged.items():
                rv = right_tagged[tag]
                if type(lv) is not type(rv):
                    return False
                if type(lv) is float:
                    if not _expected_float_equal(lv, rv):
                        return False
                elif lv != rv:
                    return False
            return True

        float_leaf = st.one_of(
            st.floats(),
            st.sampled_from([-0.0, 0.0, float("nan"), float("-nan"), 1.0]),
        ).map(_fresh_float)
        key_strategy = st.one_of(
            float_leaf,
            st.lists(float_leaf, min_size=1, max_size=3).map(tuple),
        )
        dict_strategy = st.dictionaries(key_strategy, float_leaf, min_size=2, max_size=4)

        @settings(max_examples=200, deadline=None)
        @given(dict_strategy, dict_strategy)
        @example({float("nan"): -0.0, float("nan"): 1.0}, {float("nan"): 0.0, float("nan"): 1.0})
        @example({(float("nan"), 0.0): -0.0, (float("nan"), 0.0): 1.0}, {(float("nan"), 0.0): 0.0, (float("nan"), 0.0): 1.0})  # noqa: F601 deliberate NaN-key construction; both entries coexist; see #88
        def _check_multi_key_dicts(left: dict, right: dict) -> None:
            expected = _oracle_dict_equal(left, right)
            self.assertEqual(proxy_module._values_equal_strict(left, right), expected)

        _check_multi_key_dicts()

        # Companion explicit assertions pinning multi-NaN key collapse and non-colliding controls.
        n1, n2, n3 = float("nan"), float("nan"), float("nan")
        self.assertEqual(len({n1: -0.0, n2: 1.0}), 2)
        self.assertFalse(proxy_module._values_equal_strict({n1: -0.0, n2: 1.0}, {n1: 0.0, n2: 1.0}))
        self.assertFalse(proxy_module._values_equal_strict({n1: -0.0, n2: 1.0}, {n1: -0.0, n2: 1.0}))
        self.assertFalse(
            proxy_module._values_equal_strict({(n1, 0.0): -0.0, (n2, 0.0): 1.0}, {(n1, 0.0): 0.0, (n2, 0.0): 1.0})
        )
        self.assertFalse(proxy_module._values_equal_strict({n1: 1.0, n2: 2.0}, {n3: 2.0, 5.0: 9.0}))
        self.assertFalse(proxy_module._values_equal_strict({n3: 2.0, 5.0: 9.0}, {n1: 1.0, n2: 2.0}))
        self.assertTrue(proxy_module._values_equal_strict({n1: -0.0, -0.0: 1.0}, {n2: -0.0, -0.0: 1.0}))
        self.assertFalse(proxy_module._values_equal_strict({n1: -0.0, -0.0: 1.0}, {n2: 0.0, -0.0: 1.0}))
        self.assertFalse(proxy_module._values_equal_strict({n1: -0.0, -0.0: 1.0}, {n2: -0.0, 0.0: 1.0}))

    def test_r5_claim1_multi_nan_dict_key_collision_refused_on_live_paths(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        effect_db = os.path.join(tmp.name, "r5_multi_nan.db")
        econn = sqlite3.connect(effect_db)
        try:
            econn.execute("CREATE TABLE probe (id INTEGER)")
            econn.commit()
        finally:
            econn.close()

        def _make_claim(params: dict, key: str, meta: dict | None = None, extra_top: dict | None = None) -> dict:
            claim: dict = {
                "kind": "sqlite",
                "db": effect_db,
                "sql": "SELECT atan2(:x, -1.0)",
                "params": params,
                "expected_rows": [[-math.pi]],
                "idempotency_key": key,
            }
            if meta is not None:
                claim["meta"] = meta
            if extra_top is not None:
                claim.update(extra_top)
            return claim

        def _assert_live_refusal(tid: str, claim: dict, done: dict = DONE_SQLITE) -> None:
            with self.assertRaises(proxy_module._ClaimCaptureError):
                proxy_module.freeze_verify_submission(claim, done_clause=done)
            verdict, card = state.verify_read_back(tid, claim, done_clause=done)
            self.assertNotEqual(verdict, "Correct")
            self.assertEqual(verdict, "Unverified")
            self.assertIsNone(card["claim"])
            self.assertEqual(card["what_read"], "no read attempted")
            self.assertFalse(state.is_paused(tid))
            reasons = [r["reason"] for r in _rows_for(db_path, tid) if r["outcome"] == "verified"]
            self.assertEqual(reasons, ["verify call -", "verify Unverified"])

        # Subtest 1: params dict with two distinct plain NaN keys.
        with self.subTest(case="params_two_nan_keys"):
            n1, n2 = float("nan"), float("nan")
            params = {"x": -0.0, n1: -0.0, n2: 1.0}
            self.assertEqual(len(params), 3)
            claim = _make_claim(params, "r5-c1-nan-params")
            _assert_live_refusal("r5-c1-nan-params-tid", claim)

        # Subtest 2: params dict with two distinct NaN tuple keys.
        with self.subTest(case="params_two_nan_tuple_keys"):
            n1, n2 = float("nan"), float("nan")
            params = {"x": -0.0, (n1, 0): -0.0, (n2, 0): 1.0}
            self.assertEqual(len(params), 3)
            claim = _make_claim(params, "r5-c1-nan-params-tuple")
            _assert_live_refusal("r5-c1-nan-params-tuple-tid", claim)

        # Subtest 3: claim["meta"] dict with two distinct NaN keys and tuple keys.
        with self.subTest(case="meta_two_nan_keys"):
            n1, n2 = float("nan"), float("nan")
            claim_plain = _make_claim({"x": -0.0}, "r5-c1-nan-meta", meta={n1: -0.0, n2: 1.0})
            _assert_live_refusal("r5-c1-nan-meta-tid", claim_plain)

            t1, t2 = float("nan"), float("nan")
            claim_tuple = _make_claim({"x": -0.0}, "r5-c1-nan-meta-tuple", meta={(t1, 0): -0.0, (t2, 0): 1.0})
            _assert_live_refusal("r5-c1-nan-meta-tuple-tid", claim_tuple)

        # Subtest 4: top-level claim dict with two distinct NaN keys and tuple keys.
        with self.subTest(case="top_level_claim_two_nan_keys"):
            n1, n2 = float("nan"), float("nan")
            claim_plain = _make_claim({"x": -0.0}, "r5-c1-nan-top", extra_top={n1: -0.0, n2: 1.0})
            _assert_live_refusal("r5-c1-nan-top-tid", claim_plain)

            t1, t2 = float("nan"), float("nan")
            claim_tuple = _make_claim({"x": -0.0}, "r5-c1-nan-top-tuple", extra_top={(t1, 0): -0.0, (t2, 0): 1.0})
            _assert_live_refusal("r5-c1-nan-top-tuple-tid", claim_tuple)

        # Subtest 5: done_clause dict with two distinct NaN keys and tuple keys.
        with self.subTest(case="done_clause_two_nan_keys"):
            n1, n2 = float("nan"), float("nan")
            done_plain = dict(DONE_SQLITE)
            done_plain[n1] = -0.0
            done_plain[n2] = 1.0
            claim = _make_claim({"x": -0.0}, "r5-c1-nan-done")
            _assert_live_refusal("r5-c1-nan-done-tid", claim, done=done_plain)

            t1, t2 = float("nan"), float("nan")
            done_tuple = dict(DONE_SQLITE)
            done_tuple[(t1, 0)] = -0.0
            done_tuple[(t2, 0)] = 1.0
            _assert_live_refusal("r5-c1-nan-done-tuple-tid", claim, done=done_tuple)

        # Subtest 6: Mid-capture shadowed NaN value flip on params is refused on live paths.
        with self.subTest(case="params_shadowed_nan_mid_capture_flip"):
            real_capture_expected = proxy_module._capture_expected_rows
            n1, n2 = float("nan"), float("nan")
            params_freeze = {"x": -0.0, n1: -0.0, n2: 1.0}
            claim_freeze = _make_claim(params_freeze, "r5-c1-nan-flip-freeze")
            flipped = [False]

            def _flip_freeze(*args, **kwargs):
                if not flipped[0]:
                    flipped[0] = True
                    params_freeze[n1] = 0.0
                return real_capture_expected(*args, **kwargs)

            with mock.patch.object(proxy_module, "_capture_expected_rows", side_effect=_flip_freeze):
                with self.assertRaises(proxy_module._ClaimCaptureError):
                    proxy_module.freeze_verify_submission(claim_freeze, done_clause=DONE_SQLITE)

            tid = "r5-c1-nan-flip-raw"
            r1, r2 = float("nan"), float("nan")
            params_raw = {"x": -0.0, r1: -0.0, r2: 1.0}
            claim_raw = _make_claim(params_raw, "r5-c1-nan-flip-raw-k")
            flipped_raw = [False]

            def _flip_raw(*args, **kwargs):
                if not flipped_raw[0]:
                    flipped_raw[0] = True
                    params_raw[r1] = 0.0
                return real_capture_expected(*args, **kwargs)

            with mock.patch.object(proxy_module, "_capture_expected_rows", side_effect=_flip_raw):
                verdict, card = state.verify_read_back(tid, claim_raw, done_clause=DONE_SQLITE)
            self.assertNotEqual(verdict, "Correct")
            self.assertEqual(verdict, "Unverified")
            self.assertIsNone(card["claim"])
            self.assertEqual(card["what_read"], "no read attempted")
            self.assertFalse(state.is_paused(tid))
            reasons = [r["reason"] for r in _rows_for(db_path, tid) if r["outcome"] == "verified"]
            self.assertEqual(reasons, ["verify call -", "verify Unverified"])

        # Subtest 7: Controls — ordinary multi-key dicts with distinct signatures verify normally.
        with self.subTest(case="ordinary_multi_key_controls"):
            control_meta = {
                "tag": "ok",
                -0.0: "neg_zero",
                float("nan"): "single_nan",
                (float("nan"), 0): "nan_zero",
                (float("nan"), 1): "nan_one",
            }
            control_done = dict(DONE_SQLITE)
            control_done[float("nan")] = "single_done_nan"
            control_claim = _make_claim(
                {"x": -0.0, "y": 1.0},
                "r5-c1-nan-ctrl-ordinary",
                meta=control_meta,
            )
            frozen_sub = proxy_module.freeze_verify_submission(control_claim, done_clause=control_done)
            verdict_frozen, _card_frozen = state.verify_read_back("r5-c1-nan-ctrl-frozen", frozen_sub)
            self.assertEqual(verdict_frozen, "Correct")
            self.assertFalse(state.is_paused("r5-c1-nan-ctrl-frozen"))

            verdict_raw, _card_raw = state.verify_read_back("r5-c1-nan-ctrl-raw", control_claim, done_clause=control_done)
            self.assertEqual(verdict_raw, "Correct")
            self.assertFalse(state.is_paused("r5-c1-nan-ctrl-raw"))

            single_nan_params_claim = _make_claim(
                {"x": -0.0, float("nan"): 1.0},
                "r5-c1-nan-ctrl-single-nan-param",
            )
            frozen_single = proxy_module.freeze_verify_submission(single_nan_params_claim, done_clause=DONE_SQLITE)
            verdict_single, _card_single = state.verify_read_back("r5-c1-nan-ctrl-single-nan", frozen_single)
            self.assertEqual(verdict_single, "Correct")
            self.assertFalse(state.is_paused("r5-c1-nan-ctrl-single-nan"))

    def test_r5_claim1_mid_capture_signed_zero_edit_refused_on_live_paths(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        effect_db = os.path.join(tmp.name, "r5_signed_zero.db")
        econn = sqlite3.connect(effect_db)
        try:
            econn.execute("CREATE TABLE probe (id INTEGER)")
            econn.commit()
        finally:
            econn.close()

        real_capture_expected = proxy_module._capture_expected_rows

        def _make_claim(params, key: str, meta: dict | None = None) -> dict:
            claim: dict = {
                "kind": "sqlite",
                "db": effect_db,
                "sql": "SELECT atan2(?, -1.0)",
                "params": params,
            }
            if meta is not None:
                claim["meta"] = meta
            claim["expected_rows"] = [[-math.pi]]
            claim["idempotency_key"] = key
            return claim

        # Subtest 1: Single list-slot edit flipping -0.0 to +0.0 between snapshots.
        with self.subTest(case="list_slot_signed_zero_edit"):
            params_freeze = [-0.0]
            claim_freeze = _make_claim(params_freeze, "r5-c1-sz-list-freeze")
            flipped = [False]

            def _flip_list_freeze(*args, **kwargs):
                if not flipped[0]:
                    flipped[0] = True
                    params_freeze[0] = 0.0
                return real_capture_expected(*args, **kwargs)

            with mock.patch.object(proxy_module, "_capture_expected_rows", side_effect=_flip_list_freeze):
                with self.assertRaises(proxy_module._ClaimCaptureError):
                    proxy_module.freeze_verify_submission(claim_freeze, done_clause=DONE_SQLITE)

            tid = "r5-c1-sz-list-raw"
            params_raw = [-0.0]
            claim_raw = _make_claim(params_raw, "r5-c1-sz-list-raw-k")
            flipped_raw = [False]

            def _flip_list_raw(*args, **kwargs):
                if not flipped_raw[0]:
                    flipped_raw[0] = True
                    params_raw[0] = 0.0
                return real_capture_expected(*args, **kwargs)

            with mock.patch.object(proxy_module, "_capture_expected_rows", side_effect=_flip_list_raw):
                verdict, card = state.verify_read_back(tid, claim_raw, done_clause=DONE_SQLITE)
            self.assertNotEqual(verdict, "Correct")
            self.assertEqual(verdict, "Unverified")
            self.assertIsNone(card["claim"])
            self.assertEqual(card["what_read"], "no read attempted")
            self.assertFalse(state.is_paused(tid))
            reasons = [r["reason"] for r in _rows_for(db_path, tid) if r["outcome"] == "verified"]
            self.assertEqual(reasons, ["verify call -", "verify Unverified"])

        # Subtest 2: Typed double array edit flipping -0.0 to +0.0 between snapshots.
        with self.subTest(case="array_double_signed_zero_edit"):
            arr_freeze = array.array("d", [-0.0])
            claim_freeze = _make_claim(arr_freeze, "r5-c1-sz-arr-freeze")
            flipped = [False]

            def _flip_arr_freeze(*args, **kwargs):
                if not flipped[0]:
                    flipped[0] = True
                    arr_freeze[0] = 0.0
                return real_capture_expected(*args, **kwargs)

            with mock.patch.object(proxy_module, "_capture_expected_rows", side_effect=_flip_arr_freeze):
                with self.assertRaises(proxy_module._ClaimCaptureError):
                    proxy_module.freeze_verify_submission(claim_freeze, done_clause=DONE_SQLITE)

            tid = "r5-c1-sz-arr-raw"
            arr_raw = array.array("d", [-0.0])
            claim_raw = _make_claim(arr_raw, "r5-c1-sz-arr-raw-k")
            flipped_raw = [False]

            def _flip_arr_raw(*args, **kwargs):
                if not flipped_raw[0]:
                    flipped_raw[0] = True
                    arr_raw[0] = 0.0
                return real_capture_expected(*args, **kwargs)

            with mock.patch.object(proxy_module, "_capture_expected_rows", side_effect=_flip_arr_raw):
                verdict, card = state.verify_read_back(tid, claim_raw, done_clause=DONE_SQLITE)
            self.assertNotEqual(verdict, "Correct")
            self.assertEqual(verdict, "Unverified")
            self.assertIsNone(card["claim"])
            self.assertEqual(card["what_read"], "no read attempted")
            self.assertFalse(state.is_paused(tid))
            reasons = [r["reason"] for r in _rows_for(db_path, tid) if r["outcome"] == "verified"]
            self.assertEqual(reasons, ["verify call -", "verify Unverified"])

        # Subtest 3: Dict key edit replacing -0.0 key with +0.0 key between snapshots.
        with self.subTest(case="dict_key_signed_zero_edit"):
            meta_freeze: dict = {-0.0: "tag"}
            claim_freeze = _make_claim([-0.0], "r5-c1-sz-key-freeze", meta=meta_freeze)
            flipped = [False]

            def _flip_key_freeze(*args, **kwargs):
                if not flipped[0]:
                    flipped[0] = True
                    meta_freeze.clear()
                    meta_freeze[0.0] = "tag"
                return real_capture_expected(*args, **kwargs)

            with mock.patch.object(proxy_module, "_capture_expected_rows", side_effect=_flip_key_freeze):
                with self.assertRaises(proxy_module._ClaimCaptureError):
                    proxy_module.freeze_verify_submission(claim_freeze, done_clause=DONE_SQLITE)

            tid = "r5-c1-sz-key-raw"
            meta_raw: dict = {-0.0: "tag"}
            claim_raw = _make_claim([-0.0], "r5-c1-sz-key-raw-k", meta=meta_raw)
            flipped_raw = [False]

            def _flip_key_raw(*args, **kwargs):
                if not flipped_raw[0]:
                    flipped_raw[0] = True
                    meta_raw.clear()
                    meta_raw[0.0] = "tag"
                return real_capture_expected(*args, **kwargs)

            with mock.patch.object(proxy_module, "_capture_expected_rows", side_effect=_flip_key_raw):
                verdict, card = state.verify_read_back(tid, claim_raw, done_clause=DONE_SQLITE)
            self.assertNotEqual(verdict, "Correct")
            self.assertEqual(verdict, "Unverified")
            self.assertIsNone(card["claim"])
            self.assertEqual(card["what_read"], "no read attempted")
            self.assertFalse(state.is_paused(tid))
            reasons = [r["reason"] for r in _rows_for(db_path, tid) if r["outcome"] == "verified"]
            self.assertEqual(reasons, ["verify call -", "verify Unverified"])

        # Subtest 4: Stable signed-zero controls verify SQLite sign sensitivity and clean capture.
        with self.subTest(case="stable_signed_zero_controls"):
            sub_neg = proxy_module.freeze_verify_submission(
                _make_claim([-0.0], "r5-c1-sz-neg-ctrl", meta={-0.0: "tag"}),
                done_clause=DONE_SQLITE,
            )
            verdict_neg, _card_neg = state.verify_read_back("r5-c1-sz-neg-tid", sub_neg)
            self.assertEqual(verdict_neg, "Correct")
            self.assertFalse(state.is_paused("r5-c1-sz-neg-tid"))

            sub_pos = proxy_module.freeze_verify_submission(
                _make_claim([0.0], "r5-c1-sz-pos-ctrl", meta={0.0: "tag"}),
                done_clause=DONE_SQLITE,
            )
            verdict_pos, _card_pos = state.verify_read_back("r5-c1-sz-pos-tid", sub_pos)
            self.assertEqual(verdict_pos, "Incorrect")
            self.assertTrue(state.is_paused("r5-c1-sz-pos-tid"))

    # ------------------------------------------------------------------
    # Round 5 — SQLite read-back narrow repair: strict row comparison
    # ------------------------------------------------------------------
    def test_r5_readback_sqlite_signed_zero_and_cross_type_strict_comparison(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        effect_db = os.path.join(tmp.name, "r5_readback_strict.db")
        econn = sqlite3.connect(effect_db)
        try:
            # Untyped value column preserves IEEE-754 -0.0 on disk across COMMIT and reconnect.
            econn.execute("CREATE TABLE raw_vals (id INTEGER PRIMARY KEY, v)")
            econn.executemany(
                "INSERT INTO raw_vals (id, v) VALUES (?, ?)",
                [
                    (1, -0.0),
                    (2, 0.0),
                    (3, 1.0),
                    (4, 0),
                    (5, "alpha"),
                    (6, 1),
                ],
            )
            econn.commit()
        finally:
            econn.close()

        # Confirm on a fresh connection that on-disk storage preserved both zero signs.
        check_conn = sqlite3.connect(effect_db)
        try:
            stored_neg = check_conn.execute("SELECT v FROM raw_vals WHERE id = 1").fetchone()[0]
            stored_pos = check_conn.execute("SELECT v FROM raw_vals WHERE id = 2").fetchone()[0]
        finally:
            check_conn.close()
        self.assertIs(type(stored_neg), float)
        self.assertEqual(math.copysign(1.0, stored_neg), -1.0)
        self.assertIs(type(stored_pos), float)
        self.assertEqual(math.copysign(1.0, stored_pos), 1.0)

        def _run_both_paths(tag: str, claim: dict, expected_verdict: str, *, forbid_order_why: bool = False) -> None:
            raw_tid = f"r5-rb-raw-{tag}"
            raw_claim = dict(claim, idempotency_key=f"k-raw-{tag}")
            v_raw, c_raw = state.verify_read_back(raw_tid, raw_claim, done_clause=DONE_SQLITE)
            self.assertEqual(v_raw, expected_verdict)
            self.assertEqual(c_raw["verdict"], expected_verdict)
            self.assertEqual(state.is_paused(raw_tid), expected_verdict == "Incorrect")
            if forbid_order_why:
                self.assertNotIn("order", c_raw["why"].lower())
            raw_reasons = [r["reason"] for r in _rows_for(db_path, raw_tid) if r["outcome"] == "verified"]
            self.assertEqual(raw_reasons, [f"verify call k-raw-{tag}", f"verify {expected_verdict}"])

            frozen_tid = f"r5-rb-frz-{tag}"
            frozen_claim = dict(claim, idempotency_key=f"k-frz-{tag}")
            submission = proxy_module.freeze_verify_submission(frozen_claim, done_clause=DONE_SQLITE)
            v_frz, c_frz = state.verify_read_back(frozen_tid, submission)
            self.assertEqual(v_frz, expected_verdict)
            self.assertEqual(c_frz["verdict"], expected_verdict)
            self.assertEqual(state.is_paused(frozen_tid), expected_verdict == "Incorrect")
            if forbid_order_why:
                self.assertNotIn("order", c_frz["why"].lower())
            frz_reasons = [r["reason"] for r in _rows_for(db_path, frozen_tid) if r["outcome"] == "verified"]
            self.assertEqual(frz_reasons, [f"verify call k-frz-{tag}", f"verify {expected_verdict}"])

        # 1. Stored signed zero: opposite sign in both directions must not be Correct.
        with self.subTest(case="stored_neg_zero_vs_pos_zero"):
            _run_both_paths(
                "stored-neg-vs-pos",
                {"kind": "sqlite", "db": effect_db, "sql": "SELECT v FROM raw_vals WHERE id = 1", "expected_rows": [[0.0]]},
                "Incorrect",
                forbid_order_why=True,
            )

        with self.subTest(case="stored_pos_zero_vs_neg_zero"):
            _run_both_paths(
                "stored-pos-vs-neg",
                {"kind": "sqlite", "db": effect_db, "sql": "SELECT v FROM raw_vals WHERE id = 2", "expected_rows": [[-0.0]]},
                "Incorrect",
                forbid_order_why=True,
            )

        # 2. Projected signed zero: computed and bound projections against +0.0 must not be Correct.
        with self.subTest(case="projected_computed_neg_zero_vs_pos_zero"):
            _run_both_paths(
                "proj-computed",
                {"kind": "sqlite", "db": effect_db, "sql": "SELECT -1.0 * 0.0", "expected_rows": [[0.0]]},
                "Incorrect",
                forbid_order_why=True,
            )

        with self.subTest(case="projected_bound_neg_zero_vs_pos_zero"):
            _run_both_paths(
                "proj-bound",
                {"kind": "sqlite", "db": effect_db, "sql": "SELECT ?", "params": [-0.0], "expected_rows": [[0.0]]},
                "Incorrect",
                forbid_order_why=True,
            )

        # 3. Cross-type: float 0.0 vs int 0 and bool False (and int vs float/bool) must not be Correct.
        with self.subTest(case="cross_type_float_zero_vs_int_zero"):
            _run_both_paths(
                "float-vs-int-zero",
                {"kind": "sqlite", "db": effect_db, "sql": "SELECT v FROM raw_vals WHERE id = 2", "expected_rows": [[0]]},
                "Incorrect",
                forbid_order_why=True,
            )

        with self.subTest(case="cross_type_float_zero_vs_bool_false"):
            _run_both_paths(
                "float-vs-bool-false",
                {"kind": "sqlite", "db": effect_db, "sql": "SELECT v FROM raw_vals WHERE id = 2", "expected_rows": [[False]]},
                "Incorrect",
                forbid_order_why=True,
            )

        with self.subTest(case="cross_type_int_zero_vs_float_and_bool"):
            _run_both_paths(
                "int-vs-float-zero",
                {"kind": "sqlite", "db": effect_db, "sql": "SELECT v FROM raw_vals WHERE id = 4", "expected_rows": [[0.0]]},
                "Incorrect",
                forbid_order_why=True,
            )
            _run_both_paths(
                "int-vs-bool-false",
                {"kind": "sqlite", "db": effect_db, "sql": "SELECT v FROM raw_vals WHERE id = 4", "expected_rows": [[False]]},
                "Incorrect",
                forbid_order_why=True,
            )

        with self.subTest(case="cross_type_int_one_vs_float_and_bool"):
            _run_both_paths(
                "int-vs-float-one",
                {"kind": "sqlite", "db": effect_db, "sql": "SELECT v FROM raw_vals WHERE id = 6", "expected_rows": [[1.0]]},
                "Incorrect",
                forbid_order_why=True,
            )
            _run_both_paths(
                "int-vs-bool-true",
                {"kind": "sqlite", "db": effect_db, "sql": "SELECT v FROM raw_vals WHERE id = 6", "expected_rows": [[True]]},
                "Incorrect",
                forbid_order_why=True,
            )

        # 4. Controls: matching stored -0.0, projections, ordinary rows, and tuple-container expected_rows.
        with self.subTest(case="control_matching_stored_signed_zeros"):
            _run_both_paths(
                "ctrl-neg-zero",
                {"kind": "sqlite", "db": effect_db, "sql": "SELECT v FROM raw_vals WHERE id = 1", "expected_rows": [[-0.0]]},
                "Correct",
            )
            _run_both_paths(
                "ctrl-pos-zero",
                {"kind": "sqlite", "db": effect_db, "sql": "SELECT v FROM raw_vals WHERE id = 2", "expected_rows": [[0.0]]},
                "Correct",
            )

        with self.subTest(case="control_matching_projections"):
            _run_both_paths(
                "ctrl-proj-computed",
                {"kind": "sqlite", "db": effect_db, "sql": "SELECT -1.0 * 0.0", "expected_rows": [[-0.0]]},
                "Correct",
            )
            _run_both_paths(
                "ctrl-proj-bound",
                {"kind": "sqlite", "db": effect_db, "sql": "SELECT ?", "params": [-0.0], "expected_rows": [[-0.0]]},
                "Correct",
            )

        with self.subTest(case="control_ordinary_matching_rows"):
            _run_both_paths(
                "ctrl-ordinary",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT id, v FROM raw_vals WHERE id IN (4, 5) ORDER BY id",
                    "expected_rows": [[4, 0], [5, "alpha"]],
                },
                "Correct",
            )

        with self.subTest(case="control_tuple_container_expected_rows"):
            _run_both_paths(
                "ctrl-tuple-of-tuples",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT id, v FROM raw_vals WHERE id IN (1, 5) ORDER BY id",
                    "expected_rows": ((1, -0.0), (5, "alpha")),
                },
                "Correct",
            )
            _run_both_paths(
                "ctrl-list-of-tuples",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT id, v FROM raw_vals WHERE id IN (1, 5) ORDER BY id",
                    "expected_rows": [(1, -0.0), (5, "alpha")],
                },
                "Correct",
            )
            _run_both_paths(
                "ctrl-tuple-of-lists",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT id, v FROM raw_vals WHERE id IN (1, 5) ORDER BY id",
                    "expected_rows": ([1, -0.0], [5, "alpha"]),
                },
                "Correct",
            )
            _run_both_paths(
                "ctrl-empty-tuple",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT v FROM raw_vals WHERE id = 999",
                    "expected_rows": (),
                },
                "Correct",
            )

        with self.subTest(case="control_bare_scalar_expected_rows_stays_incorrect"):
            _run_both_paths(
                "ctrl-bare-scalar",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT v FROM raw_vals WHERE id = 4",
                    "expected_rows": [0],
                },
                "Incorrect",
                forbid_order_why=True,
            )

    def test_r5_readback_sqlite_row_key_sign_aware_diagnostics(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, _db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        effect_db = os.path.join(tmp.name, "r5_readback_rowkey.db")
        econn = sqlite3.connect(effect_db)
        try:
            econn.execute("CREATE TABLE raw_vals (id INTEGER PRIMARY KEY, v)")
            econn.executemany(
                "INSERT INTO raw_vals (id, v) VALUES (?, ?)",
                [(1, -0.0), (2, 0.0), (3, 1.0)],
            )
            econn.commit()
        finally:
            econn.close()

        # Multi-row mismatch differing only in zero sign must report missing/extra, not order mismatch.
        with self.subTest(case="multi_row_signed_zero_mismatch_is_not_order_mismatch"):
            verdict, card = state.verify_read_back(
                "r5-rk-sign-val",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT id, v FROM raw_vals WHERE id IN (1, 3) ORDER BY id",
                    "expected_rows": [[1, 0.0], [3, 1.0]],
                    "idempotency_key": "r5-rk-sign-val-k",
                },
                done_clause=DONE_SQLITE,
            )
            self.assertEqual(verdict, "Incorrect")
            self.assertNotIn("order", card["why"].lower())
            self.assertIn("missing", card["why"].lower())
            self.assertIn("extra", card["why"].lower())

        # Multi-row true reorder of -0.0 and +0.0 must report order mismatch.
        with self.subTest(case="multi_row_signed_zero_reorder_reports_order_mismatch"):
            for label, exp in (
                ("list", [[0.0], [-0.0]]),
                ("tuple", ((0.0,), (-0.0,))),
            ):
                verdict, card = state.verify_read_back(
                    f"r5-rk-reorder-{label}",
                    {
                        "kind": "sqlite",
                        "db": effect_db,
                        "sql": "SELECT v FROM raw_vals WHERE id IN (1, 2) ORDER BY id",
                        "expected_rows": exp,
                        "idempotency_key": f"r5-rk-reorder-{label}-k",
                    },
                    done_clause=DONE_SQLITE,
                )
                self.assertEqual(verdict, "Incorrect")
                self.assertIn("order", card["why"].lower())

        # Multi-row cross-type mismatch must report missing/extra, not order mismatch.
        with self.subTest(case="multi_row_cross_type_mismatch_is_not_order_mismatch"):
            verdict, card = state.verify_read_back(
                "r5-rk-crosstype",
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT v FROM raw_vals WHERE id IN (2, 3) ORDER BY id",
                    "expected_rows": [[0], [1.0]],
                    "idempotency_key": "r5-rk-crosstype-k",
                },
                done_clause=DONE_SQLITE,
            )
            self.assertEqual(verdict, "Incorrect")
            self.assertNotIn("order", card["why"].lower())
            self.assertIn("missing", card["why"].lower())
            self.assertIn("extra", card["why"].lower())

    def test_r5_readback_sqlite_property_strict_cell_and_container_oracle(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, _db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        effect_db = os.path.join(tmp.name, "r5_readback_prop.db")
        econn = sqlite3.connect(effect_db)
        try:
            econn.execute("CREATE TABLE probe (id INTEGER)")
            econn.commit()
        finally:
            econn.close()

        def _oracle_cell_equal(left, right) -> bool:
            if type(left) is not type(right):
                return False
            if type(left) is float:
                if math.isnan(left) and math.isnan(right):
                    return True
                if math.isnan(left) or math.isnan(right):
                    return False
                return struct.pack(">d", left) == struct.pack(">d", right)
            return left == right

        sqlite_value_st = st.one_of(
            st.none(),
            st.integers(min_value=-(2**62), max_value=2**62),
            st.floats(allow_nan=False),
            st.sampled_from([-0.0, 0.0, 1.0, -1.0, float("inf"), float("-inf")]),
            st.text(max_size=8),
            st.binary(max_size=8),
        )
        candidate_cell_st = st.one_of(
            st.sampled_from([None, 0, 1, 0.0, -0.0, 1.0, False, True, "0", b"0"]),
            sqlite_value_st,
        )
        container_st = st.sampled_from(["ll", "tt", "lt", "tl"])
        counter = [0]

        @settings(max_examples=60, deadline=None)
        @given(sqlite_value_st, st.booleans(), candidate_cell_st, container_st)
        @example(-0.0, False, 0.0, "ll")
        @example(0.0, False, -0.0, "ll")
        @example(0.0, False, 0, "ll")
        @example(0.0, False, False, "ll")
        @example(-0.0, True, -0.0, "tt")
        @example(0, False, 0.0, "lt")
        def _check(actual_val, use_same, alt_val, shape) -> None:
            counter[0] += 1
            expected_cell = actual_val if use_same else alt_val
            if shape == "ll":
                expected_rows = [[expected_cell]]
            elif shape == "tt":
                expected_rows = ((expected_cell,),)
            elif shape == "lt":
                expected_rows = [(expected_cell,)]
            else:
                expected_rows = ([expected_cell],)

            tid = f"r5-rb-prop-{counter[0]}"
            verdict, _card = state.verify_read_back(
                tid,
                {
                    "kind": "sqlite",
                    "db": effect_db,
                    "sql": "SELECT ?",
                    "params": [actual_val],
                    "expected_rows": expected_rows,
                    "idempotency_key": f"prop-k-{counter[0]}",
                },
                done_clause=DONE_SQLITE,
            )
            want = "Correct" if _oracle_cell_equal(actual_val, expected_cell) else "Incorrect"
            self.assertEqual(verdict, want)

        _check()

    # ------------------------------------------------------------------
    # Round 5 — Local file read-back narrow repair: representation-aligned comparison
    # ------------------------------------------------------------------
    def test_r5_readback_file_representation_aligned_comparison(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        def _write_raw(name: str, data: bytes) -> str:
            path = os.path.join(tmp.name, name)
            with open(path, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            return path

        def _run_both_paths(tag: str, claim: dict, expected_verdict: str) -> tuple[dict, dict]:
            raw_tid = f"r5-rf-raw-{tag}"
            raw_claim = dict(claim, idempotency_key=f"k-rf-raw-{tag}")
            v_raw, c_raw = state.verify_read_back(raw_tid, raw_claim, done_clause=DONE_FILE)
            self.assertEqual(v_raw, expected_verdict)
            self.assertEqual(c_raw["verdict"], expected_verdict)
            self.assertEqual(state.is_paused(raw_tid), expected_verdict == "Incorrect")
            raw_reasons = [r["reason"] for r in _rows_for(db_path, raw_tid) if r["outcome"] == "verified"]
            self.assertEqual(raw_reasons, [f"verify call k-rf-raw-{tag}", f"verify {expected_verdict}"])

            frozen_tid = f"r5-rf-frz-{tag}"
            frozen_claim = dict(claim, idempotency_key=f"k-rf-frz-{tag}")
            submission = proxy_module.freeze_verify_submission(frozen_claim, done_clause=DONE_FILE)
            v_frz, c_frz = state.verify_read_back(frozen_tid, submission)
            self.assertEqual(v_frz, expected_verdict)
            self.assertEqual(c_frz["verdict"], expected_verdict)
            self.assertEqual(state.is_paused(frozen_tid), expected_verdict == "Incorrect")
            frz_reasons = [r["reason"] for r in _rows_for(db_path, frozen_tid) if r["outcome"] == "verified"]
            self.assertEqual(frz_reasons, [f"verify call k-rf-frz-{tag}", f"verify {expected_verdict}"])
            return c_raw, c_frz

        plain_bytes = b"alpha\nbeta\n"
        plain_path = _write_raw("plain.txt", plain_bytes)
        utf8_text = "caf\u00e9\nline-two"
        utf8_path = _write_raw("utf8.txt", utf8_text.encode("utf-8"))
        crlf_path = _write_raw("crlf.txt", b"line1\r\nline2\r\n")
        cr_path = _write_raw("cr.txt", b"line1\rline2\r")
        bad_utf8_bytes = b"\x80\xff\xfe\r\nraw-bytes"
        bad_utf8_path = _write_raw("invalid_utf8.bin", bad_utf8_bytes)
        missing_path = os.path.join(tmp.name, "does_not_exist.txt")

        # 1. bytes expected_text compares byte for byte.
        with self.subTest(case="bytes_exact_match_returns_correct"):
            c_raw, c_frz = _run_both_paths(
                "bytes-match",
                {"kind": "local-file", "path": plain_path, "expected_text": plain_bytes},
                "Correct",
            )
            self.assertEqual(c_raw["why"], "file text matched the claim")
            self.assertEqual(c_frz["why"], "file text matched the claim")

        with self.subTest(case="bytes_mismatch_returns_incorrect"):
            c_raw, c_frz = _run_both_paths(
                "bytes-mismatch",
                {"kind": "local-file", "path": plain_path, "expected_text": b"alpha\r\nbeta\r\n"},
                "Incorrect",
            )
            self.assertEqual(c_raw["why"], "file text contradicted the claim")
            self.assertEqual(c_frz["why"], "file text contradicted the claim")

        # 2. No silent newline translation: CRLF and CR files vs LF str must not be Correct; exact CRLF/CR str is Correct.
        with self.subTest(case="crlf_file_vs_lf_str_is_incorrect"):
            c_raw, c_frz = _run_both_paths(
                "crlf-vs-lf",
                {"kind": "local-file", "path": crlf_path, "expected_text": "line1\nline2\n"},
                "Incorrect",
            )
            self.assertEqual(c_raw["why"], "file text contradicted the claim")
            self.assertEqual(c_frz["why"], "file text contradicted the claim")

        with self.subTest(case="crlf_file_vs_crlf_str_returns_correct"):
            _run_both_paths(
                "crlf-vs-crlf",
                {"kind": "local-file", "path": crlf_path, "expected_text": "line1\r\nline2\r\n"},
                "Correct",
            )

        with self.subTest(case="cr_only_file_vs_lf_str_is_incorrect"):
            _run_both_paths(
                "cr-vs-lf",
                {"kind": "local-file", "path": cr_path, "expected_text": "line1\nline2\n"},
                "Incorrect",
            )

        with self.subTest(case="cr_only_file_vs_cr_only_str_returns_correct"):
            _run_both_paths(
                "cr-vs-cr",
                {"kind": "local-file", "path": cr_path, "expected_text": "line1\rline2\r"},
                "Correct",
            )

        # 3. Ordinary str expected_text matching UTF-8 file content returns Correct; mismatching returns Incorrect.
        with self.subTest(case="ordinary_str_match_returns_correct"):
            _run_both_paths(
                "str-match-ascii",
                {"kind": "local-file", "path": plain_path, "expected_text": "alpha\nbeta\n"},
                "Correct",
            )
            _run_both_paths(
                "str-match-utf8",
                {"kind": "local-file", "path": utf8_path, "expected_text": utf8_text},
                "Correct",
            )

        with self.subTest(case="ordinary_str_mismatch_returns_incorrect"):
            _run_both_paths(
                "str-mismatch",
                {"kind": "local-file", "path": plain_path, "expected_text": "alpha\ngamma\n"},
                "Incorrect",
            )

        # 4. Invalid UTF-8 bytes on disk: str expectation returns Unverified; exact bytes returns Correct; wrong bytes Incorrect.
        with self.subTest(case="invalid_utf8_vs_str_returns_unverified"):
            c_raw, c_frz = _run_both_paths(
                "bad-utf8-str",
                {"kind": "local-file", "path": bad_utf8_path, "expected_text": "anything"},
                "Unverified",
            )
            self.assertEqual(c_raw["why"], "file could not be read")
            self.assertEqual(c_frz["why"], "file could not be read")

        with self.subTest(case="invalid_utf8_vs_exact_bytes_returns_correct"):
            _run_both_paths(
                "bad-utf8-bytes-match",
                {"kind": "local-file", "path": bad_utf8_path, "expected_text": bad_utf8_bytes},
                "Correct",
            )

        with self.subTest(case="invalid_utf8_vs_wrong_bytes_returns_incorrect"):
            _run_both_paths(
                "bad-utf8-bytes-mismatch",
                {"kind": "local-file", "path": bad_utf8_path, "expected_text": b"\x80\xff"},
                "Incorrect",
            )

        # 5. None and non-text scalar expectations (int, float, bool) on an existing file return Unverified, never Incorrect.
        scalar_cases: list[tuple[str, dict]] = [
            ("none", {"kind": "local-file", "path": plain_path, "expected_text": None}),
            ("omitted", {"kind": "local-file", "path": plain_path}),
            ("int-zero", {"kind": "local-file", "path": plain_path, "expected_text": 0}),
            ("int-nonzero", {"kind": "local-file", "path": plain_path, "expected_text": 42}),
            ("float-zero", {"kind": "local-file", "path": plain_path, "expected_text": 0.0}),
            ("float-val", {"kind": "local-file", "path": plain_path, "expected_text": 3.14}),
            ("bool-true", {"kind": "local-file", "path": plain_path, "expected_text": True}),
            ("bool-false", {"kind": "local-file", "path": plain_path, "expected_text": False}),
        ]
        for label, claim in scalar_cases:
            with self.subTest(case=f"malformed_expected_{label}"):
                c_raw, c_frz = _run_both_paths(f"scalar-{label}", claim, "Unverified")
                self.assertNotEqual(c_raw["why"], "file text contradicted the claim")
                self.assertNotEqual(c_frz["why"], "file text contradicted the claim")

        # 6. Missing file with valid str or bytes expectation stays Incorrect.
        with self.subTest(case="missing_file_returns_incorrect"):
            c_raw_s, c_frz_s = _run_both_paths(
                "missing-str",
                {"kind": "local-file", "path": missing_path, "expected_text": "present"},
                "Incorrect",
            )
            self.assertEqual(c_raw_s["why"], "file does not exist")
            self.assertEqual(c_frz_s["why"], "file does not exist")

            c_raw_b, c_frz_b = _run_both_paths(
                "missing-bytes",
                {"kind": "local-file", "path": missing_path, "expected_text": b"present"},
                "Incorrect",
            )
            self.assertEqual(c_raw_b["why"], "file does not exist")
            self.assertEqual(c_frz_b["why"], "file does not exist")

    def test_r5_readback_file_snapshot_preserves_disk_content_without_newline_translation(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, _db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        crlf_path = os.path.join(tmp.name, "snap_crlf.txt")
        with open(crlf_path, "wb") as handle:
            handle.write(b"alpha\r\nbeta\r\n")
            handle.flush()
            os.fsync(handle.fileno())

        bin_path = os.path.join(tmp.name, "snap_bin.bin")
        raw_bin = b"\x80\xff\r\nend"
        with open(bin_path, "wb") as handle:
            handle.write(raw_bin)
            handle.flush()
            os.fsync(handle.fileno())

        claim_str_match = {
            "kind": "local-file",
            "path": crlf_path,
            "expected_text": "alpha\r\nbeta\r\n",
            "idempotency_key": "snap-crlf-match",
        }
        with state._capture_local_file_snapshot(claim_str_match) as captured:
            verdict, _card = state.verify_read_back("r5-rf-snap-1", claim_str_match, done_clause=DONE_FILE)
        self.assertEqual(verdict, "Correct")
        self.assertEqual(captured, ["alpha\r\nbeta\r\n"])

        claim_str_mismatch = {
            "kind": "local-file",
            "path": crlf_path,
            "expected_text": "alpha\nbeta\n",
            "idempotency_key": "snap-crlf-mismatch",
        }
        with state._capture_local_file_snapshot(claim_str_mismatch) as captured:
            verdict, _card = state.verify_read_back("r5-rf-snap-2", claim_str_mismatch, done_clause=DONE_FILE)
        self.assertEqual(verdict, "Incorrect")
        self.assertEqual(captured, ["alpha\r\nbeta\r\n"])

        claim_bytes = {
            "kind": "local-file",
            "path": bin_path,
            "expected_text": raw_bin,
            "idempotency_key": "snap-bytes-match",
        }
        with state._capture_local_file_snapshot(claim_bytes) as captured:
            verdict, _card = state.verify_read_back("r5-rf-snap-3", claim_bytes, done_clause=DONE_FILE)
        self.assertEqual(verdict, "Correct")
        self.assertEqual(captured, [raw_bin])

    def test_r5_readback_file_property_representation_aligned_oracle(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, _db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)

        def _oracle(disk_bytes: bytes, expected) -> str:
            if type(expected) is bytes:
                return "Correct" if disk_bytes == expected else "Incorrect"
            if type(expected) is str:
                try:
                    decoded = disk_bytes.decode("utf-8")
                except UnicodeDecodeError:
                    return "Unverified"
                return "Correct" if decoded == expected else "Incorrect"
            return "Unverified"

        disk_bytes_st = st.one_of(
            st.sampled_from([b"", b"a\r\nb", b"a\nb", b"a\rb", b"\x80\xff", b"\xfe\r\n"]),
            st.binary(max_size=16),
            st.text(max_size=16).map(lambda s: s.encode("utf-8")),
        )
        mode_st = st.sampled_from(["exact_bytes", "diff_bytes", "exact_str", "lf_norm_str", "scalar"])
        scalar_st = st.one_of(
            st.none(),
            st.booleans(),
            st.integers(min_value=-10, max_value=10),
            st.floats(allow_nan=False, allow_infinity=False),
        )
        counter = [0]

        @settings(max_examples=60, deadline=None)
        @given(disk_bytes_st, mode_st, scalar_st)
        @example(b"a\r\nb", "lf_norm_str", None)
        @example(b"a\r\nb", "exact_str", None)
        @example(b"a\r\nb", "exact_bytes", None)
        @example(b"\x80\xff", "exact_bytes", None)
        @example(b"\x80\xff", "lf_norm_str", None)
        @example(b"hello", "scalar", None)
        @example(b"hello", "scalar", 1)
        @example(b"hello", "scalar", 1.5)
        @example(b"hello", "scalar", True)
        def _check(disk_bytes: bytes, mode: str, scalar) -> None:
            counter[0] += 1
            path = os.path.join(tmp.name, f"prop_{counter[0]}.bin")
            with open(path, "wb") as handle:
                handle.write(disk_bytes)
                handle.flush()
                os.fsync(handle.fileno())

            if mode == "exact_bytes":
                expected = disk_bytes
            elif mode == "diff_bytes":
                expected = disk_bytes + b"x"
            elif mode == "exact_str":
                try:
                    expected = disk_bytes.decode("utf-8")
                except UnicodeDecodeError:
                    expected = "fallback-text"
            elif mode == "lf_norm_str":
                try:
                    expected = disk_bytes.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
                except UnicodeDecodeError:
                    expected = "fallback-text"
            else:
                expected = scalar

            tid = f"r5-rf-prop-{counter[0]}"
            verdict, _card = state.verify_read_back(
                tid,
                {
                    "kind": "local-file",
                    "path": path,
                    "expected_text": expected,
                    "idempotency_key": f"rf-prop-k-{counter[0]}",
                },
                done_clause=DONE_FILE,
            )
            want = _oracle(disk_bytes, expected)
            self.assertEqual(verdict, want)
            self.assertEqual(state.is_paused(tid), want == "Incorrect")

        _check()

    # ------------------------------------------------------------------
    # Round 5 widening — Local file existence precedes expectation validation
    # ------------------------------------------------------------------
    def _assert_missing_file_incorrect_both_paths(
        self,
        state: proxy_module.ProxyState,
        db_path: str,
        tag: str,
        claim: dict,
    ) -> None:
        raw_tid = f"r5-rf-prec-raw-{tag}"
        raw_claim = dict(claim, idempotency_key=f"k-prec-raw-{tag}")
        v_raw, c_raw = state.verify_read_back(raw_tid, raw_claim, done_clause=DONE_FILE)
        self.assertEqual(v_raw, "Incorrect")
        self.assertEqual(c_raw["verdict"], "Incorrect")
        self.assertEqual(c_raw["why"], "file does not exist")
        self.assertTrue(state.is_paused(raw_tid))
        raw_reasons = [r["reason"] for r in _rows_for(db_path, raw_tid) if r["outcome"] == "verified"]
        self.assertEqual(raw_reasons, [f"verify call k-prec-raw-{tag}", "verify Incorrect"])

        frozen_tid = f"r5-rf-prec-frz-{tag}"
        frozen_claim = dict(claim, idempotency_key=f"k-prec-frz-{tag}")
        submission = proxy_module.freeze_verify_submission(frozen_claim, done_clause=DONE_FILE)
        v_frz, c_frz = state.verify_read_back(frozen_tid, submission)
        self.assertEqual(v_frz, "Incorrect")
        self.assertEqual(c_frz["verdict"], "Incorrect")
        self.assertEqual(c_frz["why"], "file does not exist")
        self.assertTrue(state.is_paused(frozen_tid))
        frz_reasons = [r["reason"] for r in _rows_for(db_path, frozen_tid) if r["outcome"] == "verified"]
        self.assertEqual(frz_reasons, [f"verify call k-prec-frz-{tag}", "verify Incorrect"])

    def test_r5_readback_file_missing_file_with_none_returns_incorrect(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        missing_path = os.path.join(tmp.name, "missing_none.txt")

        self._assert_missing_file_incorrect_both_paths(
            state,
            db_path,
            "none",
            {"kind": "local-file", "path": missing_path, "expected_text": None},
        )
        self._assert_missing_file_incorrect_both_paths(
            state,
            db_path,
            "omitted",
            {"kind": "local-file", "path": missing_path},
        )

    def test_r5_readback_file_missing_file_with_non_text_scalar_returns_incorrect(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        missing_path = os.path.join(tmp.name, "missing_scalar.txt")

        cases: list[tuple[str, int | float | bool]] = [
            ("int-zero", 0),
            ("int-nonzero", 42),
            ("float-zero", 0.0),
            ("float-val", 3.14),
            ("bool-true", True),
            ("bool-false", False),
        ]
        for label, expected in cases:
            with self.subTest(case=label):
                self._assert_missing_file_incorrect_both_paths(
                    state,
                    db_path,
                    label,
                    {"kind": "local-file", "path": missing_path, "expected_text": expected},
                )

    def test_r5_readback_file_missing_file_with_bytes_control_returns_incorrect(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        missing_path = os.path.join(tmp.name, "missing_bytes.bin")

        self._assert_missing_file_incorrect_both_paths(
            state,
            db_path,
            "bytes-control",
            {"kind": "local-file", "path": missing_path, "expected_text": b"present"},
        )

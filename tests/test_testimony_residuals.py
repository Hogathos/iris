"""Closed-spec residual checks for TLA-004, TLA-009, and TLA-011.

Self-authored checks only. Each test fails on base c5142f5 (RED) and passes
on the successor commit (GREEN).

Loopback only. Metadata only in journal rows. No bodies, no keys, no real
hostnames. No external replay or verification-sink instruments.
"""

from __future__ import annotations

import array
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
from appmode import demo as demo_module
from appmode import shell as shell_module
from devpanel import panel as panel_module
from hypothesis import given, settings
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

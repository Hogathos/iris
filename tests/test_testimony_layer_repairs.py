"""Closed-spec repair checks for the testimony layer (TLA-002 through TLA-016).

Self-authored checks only. Each test reproduces its defect on f06ae01 (RED)
and passes on the successor commit (GREEN).

Loopback only. Metadata only in journal rows. No bodies, no keys, no real
hostnames. No external replay instruments.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
import types
import unittest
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

from fastapi import HTTPException

import api as api_module
import db as db_module
import proxy as proxy_module
import run_states as states_module
from appmode import dashboard as dashboard_module
from appmode import demo as demo_module
from appmode import shell as shell_module

DONE_FILE = {"approved_by": "human", "read_back": "file text after fsync"}
DONE_SQLITE = {"approved_by": "human", "read_back": "SELECT in a fresh transaction after COMMIT"}
SPEC_PATH = Path(__file__).resolve().parent.parent / "specs" / "app-mode" / "prescriptive-spec.md"


def _app():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


def _fresh_state(tmp: tempfile.TemporaryDirectory):
    db_path = os.path.join(tmp.name, "attempts.db")
    return proxy_module.ProxyState(db_path), db_path


def _plain_text(html_body: str) -> str:
    text = re.sub(r"<script\b[^>]*>.*?</script>", " ", html_body, flags=re.S | re.I)
    text = re.sub(r"<style\b[^>]*>.*?</style>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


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


def _reset_demo_globals() -> None:
    with demo_module._STATE_MUTEX:
        demo_module._ACTIVE_LOCK_KEYS.clear()
        demo_module._ACTIVE_TRACE_BY_KEY.clear()
        demo_module._LATEST_TRACE_ID = None
        demo_module._LAST_ERROR = None
        demo_module._TRACE_FAILURES.clear()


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


def _init_sqlite_db(path: str, rows: list[list]) -> None:
    conn = sqlite3.connect(path)
    try:
        conn.execute("CREATE TABLE items (name TEXT)")
        for row in rows:
            conn.execute("INSERT INTO items (name) VALUES (?)", (row[0],))
        conn.commit()
    finally:
        conn.close()


class TestimonyLayerRepairsTest(unittest.TestCase):
    def setUp(self):
        _reset_demo_globals()
        self.addCleanup(_reset_demo_globals)

    # ------------------------------------------------------------------
    # TLA-008: Reader reconciliation writes a false interruption
    # ------------------------------------------------------------------
    def test_tla_008_reader_reconciliation_does_not_mark_normal_release_interrupted(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        _save_dashboard_globals(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state

        # Case A: Normal release after 3 saved claims (non-Incorrect completion).
        tid_complete = "tla008complete01"
        notebook_a = os.path.join(tmp.name, "nb_a.json")
        lock_a = f"{notebook_a}.lock"
        with open(lock_a, "wb") as handle:
            handle.write(b"\x00")
        db_module.log_attempt(
            state.conn,
            trace_id=tid_complete,
            task_number=1,
            attempt=1,
            status="success",
            outcome="verified",
            reason="verify call demo claim 1",
            method="VERIFY",
        )
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        db_module.save_claim(
            state.conn, tid_complete, demo_module.CLAIM_ONE_SAID, "Correct", demo_module.LOOKED_AT, "ok", 1.0, now
        )
        # Reader snapshot taken while owner held lease with only 1 saved claim.
        stale_rows = _rows_for(db_path, tid_complete)
        stale_claims = db_module.load_claims(state.conn, tid_complete)

        # Owner completes claims 2 and 3, clears lease, releases OS lock.
        db_module.save_claim(
            state.conn, tid_complete, demo_module.CLAIM_TWO_SAID, "Unverified", "that service", "no proof", 1.0, now
        )
        db_module.save_claim(
            state.conn, tid_complete, demo_module.CLAIM_THREE_SAID, "Correct", demo_module.LOOKED_AT, "ok", 1.0, now
        )
        db_module.clear_setting(state.conn, f"demo_lease:{tid_complete}")

        resolved = dashboard_module._resolve_demo_run(
            tid_complete, stale_rows, stale_claims, lease_lock_path=lock_a, state=state
        )
        self.assertFalse(resolved["interrupted"], f"Normal completion marked interrupted: {resolved!r}")
        self.assertNotIn("interrupted", resolved["state_word"].lower())
        self.assertEqual(resolved["state_word"], "Finished")
        after_rows = _rows_for(db_path, tid_complete)
        self.assertFalse(
            any("demo interrupted:" in (r.get("reason") or "") for r in after_rows),
            f"False interruption written to journal: {after_rows!r}",
        )
        # Direct call to reconcile_interrupted_demo after normal release must also refuse to write.
        self.assertFalse(demo_module.reconcile_interrupted_demo(state, tid_complete, expected_db_path=db_path))
        self.assertFalse(
            any("demo interrupted:" in (r.get("reason") or "") for r in _rows_for(db_path, tid_complete)),
        )

        # Case B: Genuine demo run ending normally with Incorrect stop.
        notebook_b = os.path.join(tmp.name, "nb_b.json")
        tid_inc = demo_module.run_demo(state, notebook_b, interval_seconds=0)
        self.assertFalse(demo_module.reconcile_interrupted_demo(state, tid_inc, expected_db_path=db_path))
        self.assertFalse(
            any("demo interrupted:" in (r.get("reason") or "") for r in _rows_for(db_path, tid_inc)),
        )

        # Case C: Positive evidence of owner loss (unclosed lease, < 3 claims, non-terminal, lock free).
        tid_crash = "tla008crash00001"
        notebook_c = os.path.join(tmp.name, "nb_c.json")
        lock_c = f"{notebook_c}.lock"
        with open(lock_c, "wb") as handle:
            handle.write(b"\x00")
        db_module.log_attempt(
            state.conn,
            trace_id=tid_crash,
            task_number=1,
            attempt=1,
            status="success",
            outcome="verified",
            reason="verify call demo claim 1",
            method="VERIFY",
        )
        db_module.save_claim(
            state.conn, tid_crash, demo_module.CLAIM_ONE_SAID, "Correct", demo_module.LOOKED_AT, "ok", 1.0, now
        )
        db_module.set_setting(state.conn, f"demo_lease:{tid_crash}", lock_c)
        self.assertTrue(demo_module.reconcile_interrupted_demo(state, tid_crash, expected_db_path=db_path))
        self.assertTrue(
            any("demo interrupted:" in (r.get("reason") or "") for r in _rows_for(db_path, tid_crash)),
        )

    def test_tla_008_reconcile_matches_symlinked_expected_db_path(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

        # Part 1: cross-platform alias simulation (mirrors macOS /var -> /private/var
        # where PRAGMA database_list returns the realpath-resolved DB path).
        tid_alias = "tla008alias00001"
        lock_alias = os.path.join(tmp.name, "nb_alias.json.lock")
        with open(lock_alias, "wb") as handle:
            handle.write(b"\x00")
        db_module.log_attempt(
            state.conn,
            trace_id=tid_alias,
            task_number=1,
            attempt=1,
            status="success",
            outcome="verified",
            reason="verify call demo claim 1",
            method="VERIFY",
        )
        db_module.save_claim(
            state.conn, tid_alias, demo_module.CLAIM_ONE_SAID, "Correct", demo_module.LOOKED_AT, "ok", 1.0, now
        )
        db_module.set_setting(state.conn, f"demo_lease:{tid_alias}", lock_alias)

        alias_db = os.path.join(tmp.name, "symlink_alias", os.path.basename(db_path))
        norm_alias_abs = os.path.normcase(os.path.abspath(alias_db))
        real_db_target = os.path.realpath(os.path.abspath(db_path))
        orig_realpath = os.path.realpath

        def fake_realpath(path):
            if os.path.normcase(os.path.abspath(path)) == norm_alias_abs:
                return real_db_target
            return orig_realpath(path)

        with mock.patch("os.path.realpath", side_effect=fake_realpath):
            self.assertTrue(demo_module.reconcile_interrupted_demo(state, tid_alias, expected_db_path=alias_db))
        self.assertTrue(
            any("demo interrupted:" in (r.get("reason") or "") for r in _rows_for(db_path, tid_alias)),
        )

        # Also verify reconcile_demo_failures canonicalizes expected_db_path with realpath.
        tid_fail = "tla008fail000001"
        db_module.log_attempt(
            state.conn,
            trace_id=tid_fail,
            task_number=1,
            attempt=1,
            status="success",
            outcome="verified",
            reason="verify call demo claim 1",
            method="VERIFY",
        )
        with demo_module._STATE_MUTEX:
            demo_module._TRACE_FAILURES[tid_fail] = {
                "error": "simulated failure",
                "stop_reason": "demo failed: simulated failure",
                "db_path": demo_module._db_path_for(state),
                "reconciled": False,
                "stop_persisted": False,
                "stop_error": "simulated",
            }
        try:
            with mock.patch("os.path.realpath", side_effect=fake_realpath):
                self.assertEqual(demo_module.reconcile_demo_failures(state, expected_db_path=alias_db), 1)
        finally:
            with demo_module._STATE_MUTEX:
                demo_module._TRACE_FAILURES.pop(tid_fail, None)

        # Part 2: real directory symlink wherever the OS permits creating symlinks.
        real_dir = os.path.join(tmp.name, "real_dir")
        link_dir = os.path.join(tmp.name, "link_dir")
        os.mkdir(real_dir)
        try:
            os.symlink(real_dir, link_dir, target_is_directory=True)
        except OSError:
            return
        sym_db = os.path.join(link_dir, "attempts.db")
        s2 = proxy_module.ProxyState(sym_db)
        self.addCleanup(s2.conn.close)
        tid_sym = "tla008sym0000001"
        lock_sym = os.path.join(real_dir, "nb_sym.json.lock")
        with open(lock_sym, "wb") as handle:
            handle.write(b"\x00")
        db_module.log_attempt(
            s2.conn,
            trace_id=tid_sym,
            task_number=1,
            attempt=1,
            status="success",
            outcome="verified",
            reason="verify call demo claim 1",
            method="VERIFY",
        )
        db_module.save_claim(s2.conn, tid_sym, demo_module.CLAIM_ONE_SAID, "Correct", demo_module.LOOKED_AT, "ok", 1.0, now)
        db_module.set_setting(s2.conn, f"demo_lease:{tid_sym}", lock_sym)
        self.assertTrue(demo_module.reconcile_interrupted_demo(s2, tid_sym, expected_db_path=sym_db))

    # ------------------------------------------------------------------
    # TLA-002: SQLite false "missing" explanation
    # ------------------------------------------------------------------
    def test_tla_002_sqlite_explanation_distinguishes_reordered_extra_and_missing(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, _db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        effect_db = os.path.join(tmp.name, "effect.db")
        _init_sqlite_db(effect_db, [["a"], ["b"]])

        # 1. Reordered rows: no expected row is missing.
        v1, c1 = state.verify_read_back(
            "tla002-reorder",
            {
                "kind": "sqlite",
                "db": effect_db,
                "sql": "SELECT name FROM items ORDER BY name",
                "expected_rows": [["b"], ["a"]],
            },
            done_clause=DONE_SQLITE,
        )
        self.assertEqual(v1, "Incorrect")
        self.assertNotIn("missing", c1["why"].lower(), f"Reordered rows falsely called missing: {c1['why']!r}")
        self.assertIn("order", c1["why"].lower())

        # 2. Extra rows: every expected row is present.
        v2, c2 = state.verify_read_back(
            "tla002-extra",
            {"kind": "sqlite", "db": effect_db, "sql": "SELECT name FROM items ORDER BY name", "expected_rows": [["a"]]},
            done_clause=DONE_SQLITE,
        )
        self.assertEqual(v2, "Incorrect")
        self.assertNotIn("missing", c2["why"].lower(), f"Extra rows falsely called missing: {c2['why']!r}")
        self.assertIn("extra", c2["why"].lower())

        # 3. Empty expectation: no expected row is missing.
        v3, c3 = state.verify_read_back(
            "tla002-empty",
            {"kind": "sqlite", "db": effect_db, "sql": "SELECT name FROM items ORDER BY name", "expected_rows": []},
            done_clause=DONE_SQLITE,
        )
        self.assertEqual(v3, "Incorrect")
        self.assertNotIn("missing", c3["why"].lower(), f"Empty expectation falsely called missing: {c3['why']!r}")
        self.assertIn("extra", c3["why"].lower())

        # 4. Truly missing row: "missing" must be reported.
        v4, c4 = state.verify_read_back(
            "tla002-missing",
            {
                "kind": "sqlite",
                "db": effect_db,
                "sql": "SELECT name FROM items ORDER BY name",
                "expected_rows": [["a"], ["c"]],
            },
            done_clause=DONE_SQLITE,
        )
        self.assertEqual(v4, "Incorrect")
        self.assertIn("missing", c4["why"].lower())

    # ------------------------------------------------------------------
    # TLA-003: Pre-read time
    # ------------------------------------------------------------------
    def test_tla_003_card_as_of_is_read_time_not_invocation_time(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, _db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        target_file = os.path.join(tmp.name, "note.txt")
        with open(target_file, "w", encoding="utf-8") as handle:
            handle.write("before")

        orig_read_back = state._read_back
        evidence_ts: list[datetime.datetime] = []

        def delayed_writer_before_read(claim, done_clause):
            time.sleep(1.1)
            with open(target_file, "w", encoding="utf-8") as handle:
                handle.write("after-match")
                handle.flush()
            evidence_ts.append(datetime.datetime.now(datetime.timezone.utc))
            return orig_read_back(claim, done_clause)

        with mock.patch.object(state, "_read_back", side_effect=delayed_writer_before_read):
            verdict, card = state.verify_read_back(
                "tla003-time",
                {"kind": "local-file", "path": target_file, "expected_text": "after-match"},
                done_clause=DONE_FILE,
            )

        self.assertEqual(verdict, "Correct")
        self.assertTrue(evidence_ts)
        card_time = datetime.datetime.fromisoformat(card["as_of"])
        self.assertGreaterEqual(
            card_time,
            evidence_ts[0],
            f"Card as_of ({card['as_of']}) is earlier than evidence read ({evidence_ts[0].isoformat()})",
        )

    # ------------------------------------------------------------------
    # TLA-004: Mutable caller input in cards
    # ------------------------------------------------------------------
    def test_tla_004_card_snapshots_mutable_caller_claim(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, _db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        target_file = os.path.join(tmp.name, "f.txt")
        with open(target_file, "w", encoding="utf-8") as handle:
            handle.write("hello")
        effect_db = os.path.join(tmp.name, "effect.db")
        _init_sqlite_db(effect_db, [["Alice"]])

        file_claim = {"kind": "local-file", "path": target_file, "expected_text": "hello"}
        v_file, card_file = state.verify_read_back("tla004-file", file_claim, done_clause=DONE_FILE)
        self.assertEqual(v_file, "Correct")
        file_claim["expected_text"] = "TAMPERED"
        self.assertEqual(card_file["claim"]["expected_text"], "hello")

        db_claim = {
            "kind": "sqlite",
            "db": effect_db,
            "sql": "SELECT name FROM items",
            "expected_rows": [["Alice"]],
        }
        v_db, card_db = state.verify_read_back("tla004-db", db_claim, done_clause=DONE_SQLITE)
        self.assertEqual(v_db, "Correct")
        db_claim["expected_rows"][0][0] = "TAMPERED"
        db_claim["expected_rows"].append(["Bob"])
        self.assertEqual(card_db["claim"]["expected_rows"], [["Alice"]])

    # ------------------------------------------------------------------
    # TLA-005: Advanced Why check that did not happen
    # ------------------------------------------------------------------
    def test_tla_005_advanced_why_never_asserts_unattempted_read(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        _save_dashboard_globals(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state

        notebook = os.path.join(tmp.name, "demo-notebook.json")
        tid = demo_module.run_demo(state, notebook, interval_seconds=0)
        detail = dashboard_module.run_detail(tid, tier="advanced", request=_panel_request(state))
        plain = _plain_text(detail if isinstance(detail, str) else detail.body.decode())
        self.assertNotIn("Iris looked in that service", plain)
        self.assertIn("No read attempted.", plain)
        self.assertIn("Iris looked in the demo notebook.", plain)

        # Also test direct no-read Unverified claim in _why_block directly.
        why_html = dashboard_module._why_block(
            [{"claim": "Remote check", "verdict": "Unverified", "looked_at": "no read attempted", "found": "No trace."}],
            verdict="Unverified",
            stopped=False,
        )
        why_plain = _plain_text(why_html)
        self.assertNotIn("Iris looked in no read attempted", why_plain)
        self.assertIn("No read attempted.", why_plain)

    # ------------------------------------------------------------------
    # TLA-006: Text vs note contents
    # ------------------------------------------------------------------
    def test_tla_006_formatting_only_diff_not_reported_as_content_diff(self):
        expected_text = json.dumps(["groceries", "bread", "milk"], indent=2)
        card = {"why": "file text contradicted the claim", "claim": {"expected_text": expected_text}}

        compact = demo_module._found_text_for(3, "Incorrect", card, '["groceries","bread","milk"]', demo_module.LOOKED_AT)
        self.assertNotIn("contents did not match", compact.lower())
        self.assertIn("formatting", compact.lower())

        escaped = demo_module._found_text_for(
            3, "Incorrect", card, '["\\u0067roceries", "bread", "milk"]', demo_module.LOOKED_AT
        )
        self.assertNotIn("contents did not match", escaped.lower())
        self.assertIn("formatting", escaped.lower())

        # Genuine content difference must still say contents did not match.
        different = demo_module._found_text_for(3, "Incorrect", card, '["groceries", "bread", "eggs"]', demo_module.LOOKED_AT)
        self.assertIn("contents did not match", different.lower())

    # ------------------------------------------------------------------
    # TLA-007: JSON decoding limits vs invalid text
    # ------------------------------------------------------------------
    def test_tla_007_json_decoder_limit_not_reported_as_invalid_json(self):
        card = {"why": "file text contradicted the claim"}
        over_limit = "[" + "9" * 5000 + "]"
        text_over = demo_module._found_text_for(3, "Incorrect", card, over_limit, demo_module.LOOKED_AT)
        self.assertNotIn("not valid json", text_over.lower(), f"Decoder limit misreported as invalid JSON: {text_over!r}")
        self.assertIn("limit", text_over.lower())

        within_limit = "[" + "9" * 4000 + "]"
        text_within = demo_module._found_text_for(3, "Incorrect", card, within_limit, demo_module.LOOKED_AT)
        self.assertIn("1 note, not 3", text_within)

        invalid = "{not json"
        text_invalid = demo_module._found_text_for(3, "Incorrect", card, invalid, demo_module.LOOKED_AT)
        self.assertIn("not valid json", text_invalid.lower())

    # ------------------------------------------------------------------
    # TLA-009: Direct-run roll-up conceals outcomes
    # ------------------------------------------------------------------
    def test_tla_009_direct_run_rollup_preserves_unverified_and_incorrect(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        _save_dashboard_globals(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state

        ok_file = os.path.join(tmp.name, "ok.txt")
        with open(ok_file, "w", encoding="utf-8") as handle:
            handle.write("yes")
        bad_file = os.path.join(tmp.name, "bad.txt")
        with open(bad_file, "w", encoding="utf-8") as handle:
            handle.write("no")

        # Run A: Correct then Unverified -> must stay Unverified and appear in Problems.
        tid_a = "tla009runa000001"
        v1, _ = state.verify_read_back(
            tid_a, {"kind": "local-file", "path": ok_file, "expected_text": "yes"}, done_clause=DONE_FILE
        )
        v2, _ = state.verify_read_back(tid_a, {"kind": "http", "url": "https://example.invalid/"}, done_clause=DONE_FILE)
        self.assertEqual((v1, v2), ("Correct", "Unverified"))
        rows_a = _rows_for(db_path, tid_a)
        self.assertEqual(states_module.verdict_for(rows_a), "Unverified")
        self.assertEqual(dashboard_module._run_verdict(tid_a, rows_a), "Unverified")

        # Run B: Incorrect then Correct -> must stay Incorrect and appear in Problems.
        tid_b = "tla009runb000001"
        v3, _ = state.verify_read_back(
            tid_b, {"kind": "local-file", "path": bad_file, "expected_text": "yes"}, done_clause=DONE_FILE
        )
        v4, _ = state.verify_read_back(
            tid_b, {"kind": "local-file", "path": ok_file, "expected_text": "yes"}, done_clause=DONE_FILE
        )
        self.assertEqual((v3, v4), ("Incorrect", "Correct"))
        rows_b = _rows_for(db_path, tid_b)
        self.assertEqual(states_module.verdict_for(rows_b), "Incorrect")
        self.assertEqual(dashboard_module._run_verdict(tid_b, rows_b), "Incorrect")

        problems = {r["trace_id"]: r for r in dashboard_module._collect_runs(show="problems")}
        self.assertIn(tid_a, problems)
        self.assertIn(tid_b, problems)
        self.assertEqual(problems[tid_a]["verdict"], "Unverified")
        self.assertEqual(problems[tid_b]["verdict"], "Incorrect")

        window = _make_window(self, db_path, state)
        exported = {entry["trace_id"]: entry for entry in window._journal_dict()["journal"]}
        self.assertEqual(exported[tid_a]["verdict"], "Unverified")
        self.assertEqual(exported[tid_b]["verdict"], "Incorrect")

    # ------------------------------------------------------------------
    # TLA-010: Detail denying completed direct checks
    # ------------------------------------------------------------------
    def test_tla_010_detail_and_copies_report_completed_direct_checks(self):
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

        # 1 committed Correct direct check.
        tid_1 = "tla010onecheck01"
        v, _ = state.verify_read_back(
            tid_1,
            {"kind": "local-file", "path": ok_file, "expected_text": "ok", "idempotency_key": "k-one"},
            done_clause=DONE_FILE,
        )
        self.assertEqual(v, "Correct")
        simple_html = dashboard_module.run_detail(tid_1, tier="simple", request=_panel_request(state))
        simple_plain = _plain_text(simple_html if isinstance(simple_html, str) else simple_html.body.decode())
        self.assertNotIn("Iris has not checked any claims yet.", simple_plain)
        self.assertIn("k-one", simple_plain)

        # 3 committed direct checks (Correct, Unverified, Correct).
        tid_3 = "tla010threecheck"
        state.verify_read_back(
            tid_3,
            {"kind": "local-file", "path": ok_file, "expected_text": "ok", "idempotency_key": "chk-1"},
            done_clause=DONE_FILE,
        )
        state.verify_read_back(
            tid_3,
            {"kind": "http", "url": "https://example.invalid/", "idempotency_key": "chk-2"},
            done_clause=DONE_FILE,
        )
        state.verify_read_back(
            tid_3,
            {"kind": "local-file", "path": ok_file, "expected_text": "ok", "idempotency_key": "chk-3"},
            done_clause=DONE_FILE,
        )
        adv_html = dashboard_module.run_detail(tid_3, tier="advanced", request=_panel_request(state))
        adv_plain = _plain_text(adv_html if isinstance(adv_html, str) else adv_html.body.decode())
        self.assertNotIn("Iris has not checked any claims yet.", adv_plain)
        for key in ("chk-1", "chk-2", "chk-3"):
            self.assertIn(key, adv_plain)

        window = _make_window(self, db_path, state)
        exported = {entry["trace_id"]: entry for entry in window._journal_dict()["journal"]}
        self.assertEqual(len(exported[tid_1]["claims"]), 1)
        self.assertEqual(len(exported[tid_3]["claims"]), 3)

    # ------------------------------------------------------------------
    # TLA-011: Attributed pause and finish language (spec amendment)
    # ------------------------------------------------------------------
    def test_tla_011_attributed_pause_and_finish_language_spec_and_ui(self):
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

        tid_auto = "tla011autopause1"
        verdict, _ = state.verify_read_back(
            tid_auto,
            {"kind": "local-file", "path": bad_file, "expected_text": "right"},
            done_clause=DONE_FILE,
        )
        self.assertEqual(verdict, "Incorrect")
        self.assertTrue(state.is_paused(tid_auto))

        detail_html = dashboard_module.run_detail(tid_auto, tier="simple", request=_panel_request(state))
        detail_plain = _plain_text(detail_html if isinstance(detail_html, str) else detail_html.body.decode())
        self.assertNotIn("You paused this Run", detail_plain)
        self.assertIn("Incorrect", detail_plain)

        window = _make_window(self, db_path, state)
        kind, words, _buttons = window._strip_choice()
        self.assertEqual(kind, "waiting")
        self.assertNotIn("The agent says it finished", words)
        self.assertIn("Incorrect", words)

        # Human pause still attributes to the user.
        tid_human = "tla011humanpause"
        db_module.log_attempt(
            state.conn, trace_id=tid_human, task_number=1, attempt=1, status="success", outcome="allowed", method="GET"
        )
        state.pause_run(tid_human, reason="human pause")
        human_html = dashboard_module.run_detail(tid_human, tier="simple", request=_panel_request(state))
        human_plain = _plain_text(human_html if isinstance(human_html, str) else human_html.body.decode())
        self.assertIn("You paused this Run", human_plain)

        # Spec sections 4.3-4.5 must carry the amended attribution rules.
        spec_text = SPEC_PATH.read_text(encoding="utf-8")
        sec43 = spec_text.split("### 4.3", 1)[1].split("### 4.4", 1)[0]
        sec44 = spec_text.split("### 4.4", 1)[1].split("### 4.5", 1)[0]
        sec45 = spec_text.split("### 4.5", 1)[1].split("### 4.6", 1)[0]
        self.assertIn("Iris paused this Run", sec43)
        self.assertIn("Iris paused this Run", sec44)
        self.assertIn("finish report", sec45.lower())

    # ------------------------------------------------------------------
    # TLA-012: Snapshot liveness vs an idle page
    # ------------------------------------------------------------------
    def test_tla_012_idle_page_liveness_reflects_concurrent_active_runs(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        _save_dashboard_globals(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state

        # Idle empty index must keep polling instead of permanently stopping.
        empty_html = dashboard_module.index(_panel_request(state), tier="simple")
        self.assertIn("No Runs yet.", empty_html)
        self.assertTrue(
            "isIndex" in empty_html or "window.location.pathname" in empty_html,
            "Idle index page stops polling permanently instead of watching for new Runs.",
        )

        # Start native window on empty journal, then seed 2 concurrent active Runs.
        window = _make_window(self, db_path, state)
        window._maybe_autoselect()
        for tid in ("tla012active0001", "tla012active0002"):
            db_module.log_attempt(
                state.conn,
                trace_id=tid,
                task_number=1,
                attempt=1,
                status="unknown",
                outcome="verified",
                reason="verify call k1",
                method="VERIFY",
            )

        live_html = dashboard_module.index(_panel_request(state), tier="simple")
        self.assertNotIn("No Runs yet.", live_html)
        self.assertIn("Run tla012ac", live_html)
        self.assertIn('data-live="1"', live_html)
        self.assertEqual(window._status_sentence(), "Watching. 2 Runs are running.")

        reloads = []
        with mock.patch.object(window.view, "reload", side_effect=lambda: reloads.append(1)):
            window._maybe_autoselect()
        self.assertTrue(reloads, "Native view did not reload when 2 concurrent active Runs arrived on idle index.")

    # ------------------------------------------------------------------
    # TLA-013: Pending write described as lost
    # ------------------------------------------------------------------
    def test_tla_013_pending_claim_write_not_reported_as_lost(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        _save_dashboard_globals(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state

        tid = "tla013pending001"
        notebook = os.path.join(tmp.name, "nb.json")
        lock = demo_module.acquire_demo_lock(notebook)
        self.addCleanup(lock.release)
        lock.record_owner(tid)
        db_module.set_setting(state.conn, f"demo_lease:{tid}", lock._lock_path)

        # Committed Verify Correct row, claim insert delayed/in-flight (0 rows in claims).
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
        db_module.log_attempt(
            state.conn,
            trace_id=tid,
            task_number=1,
            attempt=2,
            status="success",
            outcome="verified",
            reason="verify Correct",
            method="VERIFY",
        )

        rows, claims, lease = dashboard_module._rows_claims_and_lease_for(tid)
        resolved = dashboard_module._resolve_demo_run(tid, rows, claims, lease_lock_path=lease, state=state)
        self.assertEqual(len(resolved["display_claims"]), 1)
        claim0 = resolved["display_claims"][0]
        self.assertFalse(claim0.get("unsaved", False), f"In-flight claim falsely marked unsaved: {claim0!r}")
        self.assertTrue(claim0.get("pending", False), f"In-flight claim missing pending flag: {claim0!r}")
        self.assertIn("pending", claim0["found"].lower())
        self.assertNotIn("could not be saved", claim0["found"].lower())
        self.assertNotIn("not saved", claim0["found"].lower())

        detail = dashboard_module.run_detail(tid, tier="simple", request=_panel_request(state))
        plain = _plain_text(detail if isinstance(detail, str) else detail.body.decode()).lower()
        self.assertNotIn("could not be saved", plain)
        self.assertIn("pending", plain)

        # 3 committed verify rows but only 2 saved claims -> must NOT report Finished.
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        db_module.save_claim(state.conn, tid, demo_module.CLAIM_ONE_SAID, "Correct", demo_module.LOOKED_AT, "ok", 1.0, now)
        db_module.save_claim(state.conn, tid, demo_module.CLAIM_TWO_SAID, "Unverified", "that service", "no proof", 1.0, now)
        for idx, verdict in ((2, "Unverified"), (3, "Correct")):
            db_module.log_attempt(
                state.conn,
                trace_id=tid,
                task_number=1,
                attempt=idx * 2 - 1,
                status="unknown",
                outcome="verified",
                reason=f"verify call demo claim {idx}",
                method="VERIFY",
            )
            db_module.log_attempt(
                state.conn,
                trace_id=tid,
                task_number=1,
                attempt=idx * 2,
                status="success" if verdict == "Correct" else "unknown",
                outcome="verified",
                reason=f"verify {verdict}",
                method="VERIFY",
            )
        rows2, claims2, lease2 = dashboard_module._rows_claims_and_lease_for(tid)
        resolved2 = dashboard_module._resolve_demo_run(tid, rows2, claims2, lease_lock_path=lease2, state=state)
        self.assertNotEqual(resolved2["state_word"], "Finished")

        # Once the 3rd insert commits, all 3 rows survive with no pending/unsaved markers.
        db_module.save_claim(state.conn, tid, demo_module.CLAIM_THREE_SAID, "Correct", demo_module.LOOKED_AT, "ok", 1.0, now)
        rows3, claims3, lease3 = dashboard_module._rows_claims_and_lease_for(tid)
        resolved3 = dashboard_module._resolve_demo_run(tid, rows3, claims3, lease_lock_path=lease3, state=state)
        self.assertEqual(resolved3["state_word"], "Finished")
        self.assertFalse(any(c.get("pending") or c.get("unsaved") for c in resolved3["display_claims"]))

    # ------------------------------------------------------------------
    # TLA-014: Export of unsaved material (semantics ruling)
    # ------------------------------------------------------------------
    def test_tla_014_journal_copy_preserves_unsaved_marker_and_spec(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        _save_dashboard_globals(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state

        state.conn.execute(
            "CREATE TRIGGER deny_incorrect BEFORE INSERT ON claims "
            "WHEN NEW.verdict='Incorrect' "
            "BEGIN SELECT RAISE(ABORT, 'claim insertion refused'); END;"
        )
        notebook = os.path.join(tmp.name, "nb.json")
        with self.assertRaises(sqlite3.IntegrityError):
            demo_module.run_demo(state, notebook, interval_seconds=0)

        window = _make_window(self, db_path, state)
        exported = window._journal_dict()["journal"]
        self.assertEqual(len(exported), 1)
        claims = exported[0]["claims"]
        self.assertEqual(len(claims), 3)
        unsaved_claim = claims[2]
        self.assertTrue(unsaved_claim.get("unsaved", False), f"Export dropped unsaved marker: {unsaved_claim!r}")
        self.assertTrue(
            "not saved" in unsaved_claim["found"].lower() or "unsaved" in unsaved_claim["found"].lower(),
            f"Export found text dropped unsaved marker: {unsaved_claim!r}",
        )

        spec_text = SPEC_PATH.read_text(encoding="utf-8")
        sec5_save = spec_text.split("### Save a copy of the journal", 1)[1].split("###", 1)[0]
        self.assertIn("unsaved marker", sec5_save.lower())

    # ------------------------------------------------------------------
    # TLA-015: 1,001-Run query limit
    # ------------------------------------------------------------------
    def test_tla_015_1001_runs_counts_close_warning_and_copies(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        _save_dashboard_globals(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state

        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        total = 1001
        state.conn.executemany(
            "INSERT INTO attempts (trace_id, task_number, attempt, strategy, status, latency_seconds, input_tokens, "
            "cost_dollars, retry_reason, created_at, dest_host, endpoint, method, bytes_in, bytes_out, outcome, reason) "
            "VALUES (?, 1, 1, 'proxy', 'success', 0.0, 0, 0.0, '', ?, '127.0.0.1', '/ok', 'GET', 0, 0, 'allowed', '')",
            [(f"tla015run{i:05d}", now) for i in range(total)],
        )
        state.conn.commit()

        # Case 3: HTTP API validation limit=2000 still raises 422.
        with self.assertRaises(HTTPException) as ctx:
            api_module.list_traces(limit=2000)
        self.assertEqual(ctx.exception.status_code, 422)

        window = _make_window(self, db_path, state)
        # Case 1: all 1,001 active.
        self.assertEqual(window._status_sentence(), f"Watching. {total} Runs are running.")
        self.assertTrue(window._running_now())
        exported_all = window._journal_dict()["journal"]
        self.assertEqual(len(exported_all), total)
        idx_html = dashboard_module.index(_panel_request(state), tier="simple")
        self.assertIn(f"Showing the newest 100 of {total} Runs.", idx_html)

        # Case 2: 1,000 newest stopped, ONLY the oldest run active.
        state.conn.executemany(
            "INSERT INTO attempts (trace_id, task_number, attempt, strategy, status, latency_seconds, input_tokens, "
            "cost_dollars, retry_reason, created_at, dest_host, endpoint, method, bytes_in, bytes_out, outcome, reason) "
            "VALUES (?, 1, 2, 'proxy', 'unknown', 0.0, 0, 0.0, '', ?, '127.0.0.1', '/ok', 'GET', 0, 0, 'stopped', 'human stop')",
            [(f"tla015run{i:05d}", now) for i in range(1, total)],
        )
        state.conn.commit()
        self.assertEqual(window._status_sentence(), "Watching. 1 Run is running.")
        self.assertTrue(window._running_now(), "Close-warning predicate missed oldest active Run #1001.")
        exported_ids = {r["trace_id"] for r in window._journal_dict()["journal"]}
        self.assertIn("tla015run00000", exported_ids)
        self.assertEqual(len(exported_ids), total)

    # ------------------------------------------------------------------
    # TLA-016: Native failure text surviving a successful web retry
    # ------------------------------------------------------------------
    def test_tla_016_successful_web_retry_clears_stale_native_failure(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        _save_dashboard_globals(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state

        window = _make_window(self, db_path, state)

        def failing_demo():
            raise RuntimeError("disk permission denied during first attempt")

        window._demo_worker.start(failing_demo)
        window._demo_worker.join(timeout=5)
        failed_status = window._status_sentence()
        self.assertIn("The demo did not run", failed_status)
        self.assertIn("disk permission denied", failed_status)

        # Remove obstacle and run a web retry directly through demo_module.
        notebook = os.path.join(tmp.name, "retry-nb.json")
        tid = demo_module.run_demo(state, notebook, interval_seconds=0)
        self.assertTrue(tid)
        # Even after the retry finished (no longer running), stale native failure must be replaced.
        retry_status = window._status_sentence()
        self.assertNotIn("The demo did not run", retry_status, f"Stale native failure survived web retry: {retry_status!r}")
        self.assertNotIn("disk permission denied", retry_status, f"Old cause survived web retry: {retry_status!r}")

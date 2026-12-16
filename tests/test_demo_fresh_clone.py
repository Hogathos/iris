"""Fresh-clone demo path, end to end: the button a new user presses.

Written 2026-12-16 for the demo fix (specs/demo/requirements.md).
Every test here drives a real entry point a first-time user can hit:
the consumer dashboard's empty-state button, the native first-run
button through the live seams on the worker thread, or the demo
module itself on a journal and notebook that do not exist yet.

No listening sockets: ProxyState is built directly on a temp DB and
panel routes are called as plain functions. The demo threads the
buttons spawn are real threads; tests join or poll them with a
deadline, never a fixed sleep alone.

Qt notes, as in test_appmode_prescriptive: QT_QPA_PLATFORM=offscreen
before any Qt import, one QApplication per process, reused.
"""

import json
import os
import sqlite3
import sys
import tempfile
import threading
import time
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
from appmode import dashboard as dashboard_module
from appmode import demo as demo_module
from appmode import shell as shell_module


def _app():
    """The one QApplication for this module, offscreen, reused."""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


def _fresh_state(tmp):
    """A live ProxyState on a temp journal that does not exist yet."""
    db_path = os.path.join(tmp.name, "attempts.db")
    return proxy_module.ProxyState(db_path), db_path


def _verdicts(db_path, trace_id=None):
    """Demo claim verdicts, oldest first, from a fresh read connection."""
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        if trace_id:
            rows = conn.execute("SELECT verdict, found FROM claims WHERE trace_id = ? ORDER BY id", (trace_id,)).fetchall()
        else:
            rows = conn.execute("SELECT verdict, found, trace_id FROM claims ORDER BY id").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def _panel_request(state, port=8191):
    """A fake panel request carrying state and a loopback Host."""
    app_state = types.SimpleNamespace(proxy_state=state, panel_token=None, panel_port=None)
    app = types.SimpleNamespace(state=app_state)
    return types.SimpleNamespace(app=app, headers={"host": f"127.0.0.1:{port}"})


class _Controller:
    """The smallest controller the window needs, wired to real state."""

    def __init__(self, db_path, state, panel_port=8191, proxy_port=8891):
        self.db_path = db_path
        self.panel_port = panel_port
        self.proxy_port = proxy_port
        self.proxy_state = state

    def panel_url(self, tier="simple"):
        return shell_module.panel_url(self.panel_port, tier)

    def stop(self):
        pass


class _RaisingSeams:
    """Seams whose demo entry fails the way a first run can."""

    def run_demo(self):
        raise FileNotFoundError("the demo notebook folder is not there")

    def pause(self, trace_id):
        return False

    def verify(self, trace_id, read_back):
        return False

    def red_button(self):
        return None

    def set_watching(self, on):
        return False

    def redirect(self, trace_id, dest):
        return False

    def allow_place(self, dest):
        return False

    def unallow_place(self, dest):
        return False


class ConsumerButtonTest(unittest.TestCase):
    """The dashboard empty-state button a fresh user sees first."""

    def test_consumer_demo_button_runs_the_real_demo(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        old_db = api_module.DB_PATH
        api_module.DB_PATH = db_path
        self.addCleanup(setattr, api_module, "DB_PATH", old_db)
        old_token, old_port = dashboard_module._server_token, dashboard_module._server_port
        token = dashboard_module.install_identity(8191)
        self.addCleanup(setattr, dashboard_module, "_server_token", old_token)
        self.addCleanup(setattr, dashboard_module, "_server_port", old_port)
        dashboard_module.app.state.proxy_state = state

        # The empty state really renders this button...
        index_html = dashboard_module.index(_panel_request(state, 8191), tier="simple")
        self.assertIn('action="/tools/run-demo"', index_html)

        # ...and the consumer app really has a route behind it.
        def route_paths(routes):
            paths = set()
            for route in routes:
                if getattr(route, "path", None):
                    paths.add(route.path)
                inner = getattr(route, "original_router", None)
                if inner is not None:
                    paths.update(route_paths(inner.routes))
            return paths

        self.assertIn("/tools/run-demo", route_paths(dashboard_module.app.routes))

        reply = dashboard_module.run_demo_button(_panel_request(state, 8191), tier="simple", token=token)
        self.assertEqual(reply.status_code, 303)

        deadline = time.time() + 15
        verdicts = []
        while time.time() < deadline:
            verdicts = [c["verdict"] for c in _verdicts(db_path)]
            if len(verdicts) == 3:
                break
            time.sleep(0.1)
        self.assertEqual(verdicts, ["Correct", "Unverified", "Incorrect"])
        notebook = os.path.join(tmp.name, "demo-notebook.json")
        with open(notebook, encoding="utf-8") as handle:
            self.assertEqual(json.load(handle), ["groceries", "bread"])


class FreshJournalTest(unittest.TestCase):
    """First-run state: nothing exists until the demo makes it."""

    def test_demo_creates_a_missing_notebook_folder(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        notebook = os.path.join(tmp.name, "no-such-folder", "demo-notebook.json")
        trace_id = demo_module.run_demo(state, notebook, interval_seconds=0)
        claims = _verdicts(db_path, trace_id)
        self.assertEqual([c["verdict"] for c in claims], ["Correct", "Unverified", "Incorrect"])

    def test_second_demo_is_refused_while_one_is_running(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        notebook = os.path.join(tmp.name, "demo-notebook.json")
        errors = []

        def first():
            try:
                demo_module.run_demo(state, notebook, interval_seconds=0.5)
            except Exception as exc:  # pragma: no cover - failure path
                errors.append(exc)

        thread = threading.Thread(target=first, daemon=True)
        thread.start()
        deadline = time.time() + 10
        while not demo_module.demo_running() and time.time() < deadline:
            time.sleep(0.02)
        self.assertTrue(demo_module.demo_running())
        with self.assertRaises(demo_module.AlreadyRunning):
            demo_module.run_demo(state, notebook, interval_seconds=0)
        thread.join(timeout=10)
        self.assertEqual(errors, [])
        # The refused second press wrote no second set of claims.
        self.assertEqual(len(_verdicts(db_path)), 3)

    def test_found_text_never_claims_a_note_on_an_unverified_read(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        real_read_back = state.verify_read_back

        def unreadable(trace_id, claim, done_clause=None):
            return (
                "Unverified",
                {
                    "claim": claim,
                    "what_read": "local file " + claim.get("path", ""),
                    "source": "local filesystem",
                    "as_of": "",
                    "verdict": "Unverified",
                    "why": "file could not be read",
                    "next": "human checks the file, then Verify again",
                },
            )

        state.verify_read_back = unreadable
        self.addCleanup(setattr, state, "verify_read_back", real_read_back)
        notebook = os.path.join(tmp.name, "demo-notebook.json")
        trace_id = demo_module.run_demo(state, notebook, interval_seconds=0)
        claims = _verdicts(db_path, trace_id)
        self.assertEqual(claims[0]["verdict"], "Unverified")
        self.assertNotIn("is there", claims[0]["found"])
        self.assertIn("could not be read", claims[0]["found"])


class NativeButtonTest(unittest.TestCase):
    """The first-run screen button, through the live seams, on its thread."""

    def _window(self, db_path, state, seams=None):
        _app()
        controller = _Controller(db_path, state)
        window = shell_module.IrisWindow(controller, seams=seams)
        self.addCleanup(window.close)
        return window

    def test_first_run_button_lands_on_three_real_verdicts(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        old_db = api_module.DB_PATH
        api_module.DB_PATH = db_path
        self.addCleanup(setattr, api_module, "DB_PATH", old_db)
        window = self._window(db_path, state)
        window._choose_demo()
        window._demo_worker.join(timeout=15)
        claims = _verdicts(db_path)
        self.assertEqual([c["verdict"] for c in claims], ["Correct", "Unverified", "Incorrect"])
        self.assertTrue(window._first_run_page.isHidden())
        notebook = os.path.join(tmp.name, "demo-notebook.json")
        with open(notebook, encoding="utf-8") as handle:
            self.assertEqual(json.load(handle), ["groceries", "bread"])

    def test_a_demo_failure_says_so_in_the_status_bar(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        old_db = api_module.DB_PATH
        api_module.DB_PATH = db_path
        self.addCleanup(setattr, api_module, "DB_PATH", old_db)
        window = self._window(db_path, state, seams=_RaisingSeams())
        window._choose_demo()
        window._demo_worker.join(timeout=5)
        sentence = window._status_sentence()
        self.assertIn("demo", sentence.lower())
        self.assertIn("folder is not there", sentence)


if __name__ == "__main__":
    unittest.main()

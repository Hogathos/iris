"""Round-3 adjacent corrections test (test-first).

Two defects, both named in the round-3 falsification report
(astra-round3-20261224/REPORT.md, "Dev tips and adjacent
observations") and ruled on Dec 24, 2026 as "a separate later
correction", outside the round-4 charge. The keeper commissioned
the bounded correction on Dec 26, 2026.

Defect (a), "Name against station": the dev panel Run detail
showed "Iris has not checked any claims yet" for runs with
completed Verify rows, because the detail read saved claims alone.
The consumer detail reconciles completed Verify rows from the
journal into display claims; the dev detail must use the same
reconciled display claims. A run with no completed checks must
still say "not checked yet": the control below pins that.

Defect (b), "Station against blessing" (VERIFY_OK): after a human
Verify without retry, the Run is in VERIFY_OK: checked clean, still
held, waiting for a human to let it go. run_states.pause_button_live
rules the Pause button rests in that state ("Run is checked clean,
waiting for a human to let it go."), and the dev detail already
honors that rule. But the native shell's Pause button and the dev
panel topbar's Pause button both keyed their label on PAUSED alone,
so in VERIFY_OK they showed an enabled "Pause". These tests pin the
shell button and the topbar button to the same rule, with a PAUSED
control (topbar reads "Resume", shell reads "Resume", both live)
and a FLOWING control (shell reads "Pause", live).

Loopback only. Metadata only in journal rows. No bodies, no keys.
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# urllib honors NO_PROXY and would bypass the loopback test proxy;
# drop it so the suite never depends on ambient proxy config.
os.environ.pop("NO_PROXY", None)
os.environ.pop("no_proxy", None)

# Qt headless, set before any Qt import, as in test_appmode_shell.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")

import api as api_module
import db as db_module
import proxy as proxy_module
import run_states as states_module
from appmode import dashboard as dashboard_module
from appmode import shell as shell_module
from devpanel import panel as panel_module

# Trace ids, 16 chars, one per fixture Run.
TID_CHECKED = "r3corrA000000001"  # completed Verify rows, no saved claims
TID_UNCHECKED = "r3corrB000000002"  # one call, no checks at all
TID_VERIFY_OK = "r3corrC000000003"  # Correct, human pause, human Verify, no retry
TID_PAUSED = "r3corrD000000004"  # Correct, then human pause only

VERIFY_OK_WHY = states_module.pause_button_live("VERIFY_OK")[1]


def _log(state, trace_id, *, status, outcome, reason, method="VERIFY"):
    db_module.log_attempt(
        state.conn,
        trace_id=trace_id,
        task_number=1,
        attempt=1,
        status=status,
        outcome=outcome,
        reason=reason,
        method=method,
    )


def _log_checked(state, trace_id):
    """One completed Verify check: the call row, then its result row."""
    _log(state, trace_id, status="unknown", outcome="verified", reason="verify call local")
    _log(state, trace_id, status="success", outcome="verified", reason="verify Correct")


def _seed_journal(state):
    """Write the four fixture histories into one fresh journal."""
    _log_checked(state, TID_CHECKED)

    _log(
        state,
        TID_UNCHECKED,
        status="success",
        outcome="allowed",
        reason="",
        method="GET",
    )

    _log_checked(state, TID_VERIFY_OK)
    _log(state, TID_VERIFY_OK, status="unknown", outcome="paused", reason="human pause")
    _log(state, TID_VERIFY_OK, status="unknown", outcome="", reason="verify ok: observe this local artifact")

    _log_checked(state, TID_PAUSED)
    _log(state, TID_PAUSED, status="unknown", outcome="paused", reason="human pause")
    state.conn.commit()


def _rows(db_path, trace_id):
    import sqlite3

    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute("SELECT * FROM attempts WHERE trace_id = ? ORDER BY id", (trace_id,))]
    finally:
        conn.close()


def _detail_page(trace_id):
    resp = panel_module.run_detail(trace_id, tier="", request=None)
    return resp if isinstance(resp, str) else resp.body.decode()


def _topbar_pause_button(page, trace_id):
    """(opening tag, text) of the topbar Pause form's button."""
    marker = f'action="/runs/{trace_id}/pause'
    start = page.index(marker)
    btn = page.index("<button", start)
    tag_end = page.index(">", btn)
    text_end = page.index("</button>", btn)
    return page[btn : tag_end + 1], page[tag_end + 1 : text_end]


class _JournalFixture(unittest.TestCase):
    """A fresh ProxyState journal plus the four fixture histories."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state, self.db_path = self._fresh_state()
        self.addCleanup(self.state.conn.close)
        old_db = api_module.DB_PATH
        self.addCleanup(setattr, api_module, "DB_PATH", old_db)
        api_module.DB_PATH = self.db_path
        _seed_journal(self.state)

    def _fresh_state(self):
        db_path = os.path.join(self.tmp.name, "attempts.db")
        return proxy_module.ProxyState(db_path), db_path


class DevDetailReconciledClaimsTest(_JournalFixture):
    """Defect (a): the dev detail uses reconciled display claims."""

    def test_fixture_states(self):
        self.assertEqual(states_module.run_state(_rows(self.db_path, TID_CHECKED)), "FLOWING")
        self.assertEqual(states_module.run_state(_rows(self.db_path, TID_VERIFY_OK)), "VERIFY_OK")
        self.assertEqual(states_module.run_state(_rows(self.db_path, TID_PAUSED)), "PAUSED")

    def test_completed_checks_are_not_reported_as_unchecked(self):
        page = _detail_page(TID_CHECKED)
        self.assertNotIn("Iris has not checked any claims yet.", page)
        self.assertIn("Verify check (local)", page)

    def test_genuinely_unchecked_run_still_says_not_checked(self):
        page = _detail_page(TID_UNCHECKED)
        self.assertIn("Iris has not checked any claims yet.", page)


class DevTopbarVerifyOkButtonTest(_JournalFixture):
    """Defect (b), dev face: the topbar Pause button rests in VERIFY_OK."""

    def test_topbar_pause_button_rests_in_verify_ok(self):
        page = _detail_page(TID_VERIFY_OK)
        tag, text = _topbar_pause_button(page, TID_VERIFY_OK)
        self.assertEqual(text, "Pause")
        self.assertIn("disabled", tag)
        self.assertIn(VERIFY_OK_WHY, tag)

    def test_topbar_pause_button_in_paused_run_reads_resume_live(self):
        page = _detail_page(TID_PAUSED)
        tag, text = _topbar_pause_button(page, TID_PAUSED)
        self.assertEqual(text, "Resume")
        self.assertNotIn("disabled", tag)


def _app():
    """The one QApplication for this module, offscreen, reused."""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


def _delete_window(window):
    """Destroy a window now, on the rule that works for this OS.

    Same teardown as test_appmode_shell: shiboken delete on
    Windows, deleteLater plus posted events elsewhere.
    """
    window.close()
    if sys.platform == "win32":
        from shiboken6 import delete as _delete_qobject

        _delete_qobject(window)
    else:
        from PySide6.QtWidgets import QApplication

        window.deleteLater()
        QApplication.sendPostedEvents()


def tearDownModule():
    """Destroy all Qt state so none leaks into the next module."""
    import gc

    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is not None:
        for widget in app.topLevelWidgets():
            widget.close()
        if sys.platform == "win32":
            from shiboken6 import delete as _delete_qobject

            _delete_qobject(app)
        else:
            app.deleteLater()
            QApplication.sendPostedEvents()
        del app
    gc.collect()


class _StubController:
    """A controller that starts nothing, for window-only tests."""

    def __init__(self):
        self.stopped = 0
        self.proxy_state = None

    def panel_url(self, tier="simple"):
        return f"http://127.0.0.1:8000/?tier={tier}"

    def start(self):
        return True

    def stop(self):
        self.stopped += 1


class _Seams:
    """Recording stand-ins for the human-only seams."""

    def __init__(self):
        self.paused = []
        self.verified = []
        self.stopped = 0

    def pause(self, trace_id):
        self.paused.append(trace_id)
        return True

    def verify(self, trace_id, read_back):
        self.verified.append((trace_id, read_back))
        return True

    def red_button(self):
        self.stopped += 1


class ShellVerifyOkButtonTest(_JournalFixture):
    """Defect (b), native face: the shell Pause button rests in VERIFY_OK."""

    def setUp(self):
        super().setUp()
        self.app = _app()
        self.controller = _StubController()
        self.seams = _Seams()
        self.window = shell_module.IrisWindow(self.controller, seams=self.seams)
        self.addCleanup(_delete_window, self.window)

    def _refresh_on(self, trace_id):
        from PySide6.QtCore import QUrl

        self.window.view.setUrl(QUrl("http://127.0.0.1:8000/runs/" + trace_id))
        self.window._refresh_buttons()
        return self.window.pause_button

    def test_pause_button_rests_in_verify_ok(self):
        button = self._refresh_on(TID_VERIFY_OK)
        self.assertEqual(button.text(), "Pause")
        self.assertFalse(button.isEnabled())
        self.assertEqual(button.toolTip(), VERIFY_OK_WHY)

    def test_pause_button_in_paused_run_reads_resume_live(self):
        button = self._refresh_on(TID_PAUSED)
        self.assertEqual(button.text(), "Resume")
        self.assertTrue(button.isEnabled())

    def test_pause_button_in_flowing_run_reads_pause_live(self):
        button = self._refresh_on(TID_CHECKED)
        self.assertEqual(button.text(), "Pause")
        self.assertTrue(button.isEnabled())
        self.assertEqual(button.toolTip(), dashboard_module.PAUSE_TOOLTIP)


if __name__ == "__main__":
    unittest.main()

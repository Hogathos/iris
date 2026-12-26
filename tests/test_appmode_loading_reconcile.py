"""App mode loading page: the poll reconciles what the signal missed.

Problem in one sentence: the loading page ends when the shell
hears the load's outcome, but the outcome reaches the shell as a
single signal delivered inside a visibility guard — one delivery
that lands before the loading page is up, or never lands, leaves
the window on "Starting Iris…" forever, because nothing ever
re-reads the view's own account of its load.

The instrumented desktop runs (Dec 26, 2026) established what the
backend actually does: loadingChanged IS emitted, Started then
Succeeded, for the first navigation and for later ones. They also
established the seam: the shell's only completion path was
catching that one event in that one window. The contract these
tests pin is the net under the signal:

  - While the loading page is up, the poll re-reads the view's
    load state (its loading and loadProgress properties and its
    current url).
  - A finished load at the awaited url opens the dashboard even
    when no loadingChanged was ever delivered to the handler —
    after the finished state has been seen on two polls running,
    so a retry's stale finished state cannot open it early.
  - A view still loading, or finished short of the awaited url
    or short of full progress, changes nothing.
  - A recorded failure stands against a finished view: only Try
    again clears it.
  - A load that has neither succeeded nor failed by the deadline
    is named a failure in the same plain words a failed load
    gets, with Try again — the wait is bounded even when the
    view says nothing at all.
  - Try again restarts the deadline clock along with the load.
  - Once the dashboard is up, the reconciler is inert.

Qt notes, as in test_appmode_loading: offscreen before any Qt
import, one QApplication per module, windows never shown and the
event loop never pumped. A real WebView2 load does not resolve
in this environment (the session-0 limit the probe record
names), so the view is replaced, after construction, with a stub
that serves exactly the three facts the reconciler reads, with
values the test scripts. The handler's own contract stays pinned
in test_appmode_loading; this file pins the net under it.
"""

import os
import sys
import time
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

from appmode import dashboard as dashboard_module
from appmode import shell as shell_module


def _app():
    """The one QApplication for this module, offscreen, reused."""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


def _delete_window(window):
    """Destroy a window now, on the rule that works for this OS."""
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


class _StubController:
    """A controller that starts nothing, for window-only tests.

    No db_path, so the window takes the returning-user path:
    _choose_initial_page shows the loading page.
    """

    def __init__(self):
        self.stopped = 0
        self.proxy_state = None

    def panel_url(self, tier="simple"):
        return f"http://127.0.0.1:8000/?tier={tier}"

    def start(self):
        return True

    def stop(self):
        self.stopped += 1


class _StubView:
    """The view's load state as a script the test sets.

    Serves the three facts the reconciler reads — the loading
    and loadProgress properties and the current url — and
    records the navigations a retry asks for. A new navigation
    reads as a load in flight from zero, like the real view.
    """

    def __init__(self, url="http://127.0.0.1:8000/?tier=simple"):
        self.loading = True
        self.progress = 0
        self._url = url
        self.navigations = []

    def property(self, name):
        if name == "loading":
            return self.loading
        if name == "loadProgress":
            return self.progress
        return None

    def url(self):
        from PySide6.QtCore import QUrl

        return QUrl(self._url)

    def setUrl(self, url):
        self.navigations.append(url.toString())
        self._url = url.toString()
        self.loading = True
        self.progress = 0

    def finish(self, url=None):
        """The scripted load ends: not loading, full progress."""
        if url is not None:
            self._url = url
        self.loading = False
        self.progress = 100


class _FakeLoadingInfo:
    """A QWebViewLoadingInfo stand-in: status, error, url."""

    def __init__(self, status, error=""):
        self._status = status
        self._error = error

    def status(self):
        return self._status

    def errorString(self):
        return self._error

    def url(self):
        from PySide6.QtCore import QUrl

        return QUrl("http://127.0.0.1:8000/?tier=simple")


def _failed(error="the load failed"):
    from PySide6.QtWebView import QWebViewLoadingInfo

    return _FakeLoadingInfo(QWebViewLoadingInfo.LoadStatus.Failed, error)


class LoadingReconcileTest(unittest.TestCase):
    """The loading page ends from the view's state, not only its signal."""

    def setUp(self):
        self.app = _app()
        self.controller = _StubController()
        self.window = None
        self._real_view = None

    def tearDown(self):
        if self.window is not None:
            # The window's own teardown destroys its view as a Qt
            # object; hand the real view back before closing, or
            # closeEvent meets the stub and cannot delete it.
            self.window.view = self._real_view
            _delete_window(self.window)
            self.window = None

    def _window(self):
        """A returning-user window whose view is the scripted stub."""
        self.window = shell_module.IrisWindow(self.controller, seams=_Seams())
        self._real_view = self.window.view
        self.window.view = _StubView()
        return self.window

    def _loading_current(self, window):
        return window._loading_page.isVisibleTo(window)

    def _dashboard_current(self, window):
        return window.view_host.isVisibleTo(window)

    def test_missed_success_is_caught_by_the_poll(self):
        """A finished load the handler never heard opens the dashboard.

        No call to _on_loading_changed happens in this test: the
        signal's delivery is what was missed. The finished state
        must be seen on two polls running before it is believed.
        """
        win = self._window()
        win.view.finish()
        win._reconcile_loading()
        self.assertTrue(self._loading_current(win))
        self.assertFalse(self._dashboard_current(win))
        win._reconcile_loading()
        self.assertTrue(self._dashboard_current(win))
        self.assertFalse(self._loading_current(win))

    def test_poll_entry_point_reaches_the_reconciler(self):
        """The 500 ms poll's own entry point carries the net."""
        win = self._window()
        win.view.finish()
        win._refresh_all()
        win._refresh_all()
        self.assertTrue(self._dashboard_current(win))
        self.assertFalse(self._loading_current(win))

    def test_still_loading_is_left_alone(self):
        """A load in flight earns neither dashboard nor failure."""
        win = self._window()
        win.view.loading = True
        win.view.progress = 40
        for _ in range(3):
            win._reconcile_loading()
        self.assertTrue(self._loading_current(win))
        self.assertFalse(self._dashboard_current(win))
        self.assertEqual(win._loading_page._label.text(), dashboard_module.LOADING_STARTING)
        self.assertEqual(win._load_error, "")

    def test_unfinished_state_is_not_a_success(self):
        """Not loading but short of full progress is not finished."""
        win = self._window()
        win.view.loading = False
        win.view.progress = 40
        for _ in range(3):
            win._reconcile_loading()
        self.assertTrue(self._loading_current(win))
        self.assertFalse(self._dashboard_current(win))
        self.assertEqual(win._load_error, "")

    def test_finished_at_the_wrong_url_is_not_a_success(self):
        """A finished load of some other page opens nothing."""
        win = self._window()
        win.view.finish(url="http://127.0.0.1:8000/?tier=advanced")
        for _ in range(3):
            win._reconcile_loading()
        self.assertTrue(self._loading_current(win))
        self.assertFalse(self._dashboard_current(win))
        self.assertEqual(win._load_error, "")

    def test_deadline_names_the_failure(self):
        """Past the deadline, a silent load is called failed."""
        win = self._window()
        win.view.loading = True
        win.view.progress = 10
        win._loading_since = time.monotonic() - (shell_module.LOADING_DEADLINE_SECONDS + 5)
        win._reconcile_loading()
        self.assertTrue(self._loading_current(win))
        self.assertFalse(self._dashboard_current(win))
        self.assertEqual(win._loading_page._label.text(), dashboard_module.LOADING_FAILED)
        self.assertFalse(win._loading_page._retry.isHidden())
        self.assertNotEqual(win._load_error, "")

    def test_no_failure_before_the_deadline(self):
        """A slow load inside the deadline is still just slow."""
        win = self._window()
        win.view.loading = True
        win.view.progress = 10
        win._loading_since = time.monotonic() - (shell_module.LOADING_DEADLINE_SECONDS - 5)
        win._reconcile_loading()
        self.assertTrue(self._loading_current(win))
        self.assertEqual(win._loading_page._label.text(), dashboard_module.LOADING_STARTING)
        self.assertEqual(win._load_error, "")

    def test_recorded_failure_stands_against_a_finished_view(self):
        """The signal's failure is not undone by a finished state."""
        win = self._window()
        win._on_loading_changed(_failed("WebView2 environment failed"))
        win.view.finish()
        for _ in range(3):
            win._reconcile_loading()
        self.assertTrue(self._loading_current(win))
        self.assertFalse(self._dashboard_current(win))
        self.assertEqual(win._loading_page._label.text(), dashboard_module.LOADING_FAILED)

    def test_retry_restarts_the_deadline_clock(self):
        """Try again buys a full new wait, and the count restarts."""
        win = self._window()
        win.view.loading = True
        win._loading_since = time.monotonic() - (shell_module.LOADING_DEADLINE_SECONDS + 5)
        win._reconcile_loading()
        self.assertEqual(win._loading_page._label.text(), dashboard_module.LOADING_FAILED)
        win._on_retry_load()
        self.assertEqual(win._load_error, "")
        self.assertEqual(win._loading_page._label.text(), dashboard_module.LOADING_STARTING)
        self.assertGreater(win._loading_since, time.monotonic() - 2)
        self.assertEqual(win.view.navigations, ["http://127.0.0.1:8000/?tier=simple"])
        win.view.finish()
        win._reconcile_loading()
        self.assertTrue(self._loading_current(win))
        win._reconcile_loading()
        self.assertTrue(self._dashboard_current(win))

    def test_reconciler_is_inert_once_the_dashboard_is_up(self):
        """With the dashboard current, the net touches nothing."""
        win = self._window()
        win._show_dashboard()
        win.view.finish()
        for _ in range(3):
            win._reconcile_loading()
        self.assertTrue(self._dashboard_current(win))
        self.assertFalse(self._loading_current(win))
        self.assertEqual(win._load_error, "")


if __name__ == "__main__":
    unittest.main()

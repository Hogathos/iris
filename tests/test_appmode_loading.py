"""App mode loading page: the wait ends when the load does.

Problem in one sentence: a returning user (journal and first-run
flag already on disk) gets the loading page, and nothing in the
shell ever hears how the panel load ended, so a load that finished
or failed leaves the window on "Starting Iris…" until the slow
note replaces it with "Iris is taking longer than usual." and a
Try again button that reloads a view nobody watches.

The contract these tests pin:
  - The window starts a returning user on the loading page.
  - The view's loadingChanged is connected to the window.
  - A succeeded load while the loading page is up opens the
    dashboard.
  - A failed load while the loading page is up names the failure
    in the shell's plain words (dashboard.LOADING_FAILED) and
    offers Try again, at once, not after a timeout.
  - The slow note never overwrites a failure that already landed.
  - Try again restarts the load and its slow clock; a success
    after it opens the dashboard.
  - Load outcomes that arrive after the dashboard is up change
    nothing: the loading page stays away.

Qt notes, as in test_appmode_shell: offscreen before any Qt
import, one QApplication per module, windows never shown and the
event loop never pumped (pumping crashes the offscreen WebView2
backend on Windows). Load outcomes are delivered by calling the
window's handler with a stand-in loading info, and by checking
the signal connection itself; page currency is read with
isVisibleTo, which answers for an unshown window.
"""

import os
import sys
import tempfile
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
    """Destroy a window now, on the rule that works for this OS.

    Same rule as test_appmode_shell: shiboken delete on Windows,
    deleteLater plus posted events elsewhere.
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


def _succeeded():
    from PySide6.QtWebView import QWebViewLoadingInfo

    return _FakeLoadingInfo(QWebViewLoadingInfo.LoadStatus.Succeeded)


def _failed(error="the load failed"):
    from PySide6.QtWebView import QWebViewLoadingInfo

    return _FakeLoadingInfo(QWebViewLoadingInfo.LoadStatus.Failed, error)


class LoadingPageTest(unittest.TestCase):
    """The loading page ends on the load's outcome, not on a timer."""

    def setUp(self):
        self.app = _app()
        self.controller = _StubController()
        self.window = None

    def tearDown(self):
        if self.window is not None:
            _delete_window(self.window)
            self.window = None

    def _window(self):
        self.window = shell_module.IrisWindow(self.controller, seams=_Seams())
        return self.window

    def _loading_current(self, window):
        return window._loading_page.isVisibleTo(window)

    def _dashboard_current(self, window):
        return window.view_host.isVisibleTo(window)

    def test_returning_user_starts_on_the_loading_page(self):
        """Construction leaves a returning user on the loading page."""
        win = self._window()
        self.assertTrue(self._loading_current(win))
        self.assertFalse(self._dashboard_current(win))
        self.assertEqual(win._loading_page._label.text(), dashboard_module.LOADING_STARTING)
        self.assertTrue(win._loading_page._retry.isHidden())

    def test_loading_changed_is_connected(self):
        """The view's load-outcome signal reaches the window."""
        win = self._window()
        meta = win.view.metaObject()
        index = meta.indexOfSignal("loadingChanged(QWebViewLoadingInfo)")
        self.assertGreaterEqual(index, 0)
        self.assertTrue(win.view.isSignalConnected(meta.method(index)))

    def test_load_succeeded_opens_the_dashboard(self):
        """A finished load, while loading shows, opens the dashboard."""
        win = self._window()
        win._on_loading_changed(_succeeded())
        self.assertTrue(self._dashboard_current(win))
        self.assertFalse(self._loading_current(win))

    def test_load_failed_names_the_failure_and_offers_try_again(self):
        """A failed load says so in plain words, with Try again."""
        win = self._window()
        win._on_loading_changed(_failed("WebView2 environment failed"))
        self.assertTrue(self._loading_current(win))
        self.assertFalse(self._dashboard_current(win))
        self.assertEqual(win._loading_page._label.text(), dashboard_module.LOADING_FAILED)
        self.assertFalse(win._loading_page._retry.isHidden())

    def test_slow_note_does_not_cover_a_failure(self):
        """The 10-second note must not relabel a load that already failed."""
        win = self._window()
        win._on_loading_changed(_failed("WebView2 environment failed"))
        win._on_loading_slow()
        self.assertEqual(win._loading_page._label.text(), dashboard_module.LOADING_FAILED)

    def test_slow_note_still_comes_for_a_load_still_running(self):
        """A load that has not ended still earns the slow note."""
        win = self._window()
        win._on_loading_slow()
        self.assertEqual(win._loading_page._label.text(), dashboard_module.LOADING_SLOW)
        self.assertFalse(win._loading_page._retry.isHidden())

    def test_try_again_restarts_and_success_opens_the_dashboard(self):
        """Try again resets the page; the retried load can succeed."""
        win = self._window()
        win._on_loading_changed(_failed("WebView2 environment failed"))
        win._loading_page._retry.click()
        self.assertEqual(win._loading_page._label.text(), dashboard_module.LOADING_STARTING)
        self.assertTrue(win._loading_page._retry.isHidden())
        self.assertTrue(self._loading_current(win))
        win._on_loading_changed(_succeeded())
        self.assertTrue(self._dashboard_current(win))
        self.assertFalse(self._loading_current(win))

    def test_outcomes_after_the_dashboard_is_up_change_nothing(self):
        """Loads ending after the dashboard is up leave it up."""
        win = self._window()
        win._show_dashboard()
        win._on_loading_changed(_failed("a later navigation failed"))
        self.assertTrue(self._dashboard_current(win))
        self.assertFalse(self._loading_current(win))
        win._on_loading_changed(_succeeded())
        self.assertTrue(self._dashboard_current(win))
        self.assertFalse(self._loading_current(win))


if __name__ == "__main__":
    unittest.main()

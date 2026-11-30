"""Drive the native window with mock Qt network replies and a real Qt timer.

The draft expects BridgeWindow(network_manager=...) and named Qt children
refresh_button, status_value, seen_count_value, log_tail, and poll_timer.
"""

import json
from io import BytesIO

import pytest
from PySide6.QtCore import QEvent, QIODevice, QTimer
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QApplication, QLabel, QPlainTextEdit, QPushButton

STATUS_URL = "http://100.81.3.18:8000/"
FIRST_STATUS = {
    "status": "ok",
    "log_tail": [f"watcher log {number}" for number in range(1, 11)],
    "seen_count": 83,
}
NEXT_STATUS = {"status": "waiting", "log_tail": ["new log line"], "seen_count": 84}


class StatusReply(QNetworkReply):
    def __init__(self, parent, operation, request):
        super().__init__(parent)
        self.setOperation(operation)
        self.setRequest(request)
        self.setUrl(request.url())
        self.open(QIODevice.OpenModeFlag.ReadOnly)
        self.body = BytesIO()

    def bytesAvailable(self):
        return len(self.body.getbuffer()) - self.body.tell() + super().bytesAvailable()

    def readData(self, max_size):
        return self.body.read(max_size)

    def succeed(self, status):
        self.body = BytesIO(json.dumps(status).encode("utf-8"))
        self.setAttribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute, 200)
        self.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json")
        self.setFinished(True)
        self.readyRead.emit()
        self.finished.emit()

    def time_out(self):
        error = QNetworkReply.NetworkError.TimeoutError
        self.setError(error, "Request timed out")
        self.setFinished(True)
        self.errorOccurred.emit(error)
        self.finished.emit()


class MockStatusNetwork(QNetworkAccessManager):
    def __init__(self):
        super().__init__()
        self.requests = []
        self.replies = []

    def createRequest(self, operation, request, outgoing_data=None):
        self.requests.append((operation, request.url().toString()))
        reply = StatusReply(self, operation, request)
        self.replies.append(reply)
        return reply


@pytest.fixture
def window(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from bridge_app.main import BridgeWindow

    app = QApplication.instance() or QApplication([])
    network = MockStatusNetwork()
    widget = BridgeWindow(network_manager=network)
    try:
        widget.show()
        app.processEvents()
        yield widget, network
    finally:
        widget.close()
        widget.deleteLater()
        app.sendPostedEvents(widget, QEvent.Type.DeferredDelete)


def assert_polls(network, count):
    assert network.requests == [(QNetworkAccessManager.Operation.GetOperation, STATUS_URL)] * count


def assert_display(widget, status):
    assert widget.findChild(QLabel, "status_value").text() == status["status"]
    assert widget.findChild(QLabel, "seen_count_value").text() == str(status["seen_count"])
    log_view = widget.findChild(QPlainTextEdit, "log_tail")
    assert log_view.isReadOnly()
    assert log_view.toPlainText().splitlines() == status["log_tail"]


def test_startup_displays_status_log_and_seen_count(window):
    widget, network = window

    assert_polls(network, 1)
    network.replies[0].succeed(FIRST_STATUS)

    assert_display(widget, FIRST_STATUS)


def test_poll_repeats_every_ten_seconds_and_updates_display(window):
    widget, network = window
    network.replies[0].succeed(FIRST_STATUS)
    timer = widget.findChild(QTimer, "poll_timer")

    assert timer.isActive()
    assert not timer.isSingleShot()
    assert timer.interval() == 10_000
    assert_polls(network, 1)
    timer.timeout.emit()

    assert_polls(network, 2)
    network.replies[1].succeed(NEXT_STATUS)
    assert_display(widget, NEXT_STATUS)


def test_refresh_starts_a_poll_immediately(window):
    widget, network = window
    network.replies[0].succeed(FIRST_STATUS)
    refresh = widget.findChild(QPushButton, "refresh_button")

    assert refresh.text() == "Refresh"
    assert_polls(network, 1)
    refresh.click()

    assert_polls(network, 2)
    network.replies[1].succeed(NEXT_STATUS)
    assert_display(widget, NEXT_STATUS)


def test_next_poll_recovers_after_a_timeout(window):
    widget, network = window
    network.replies[0].succeed(FIRST_STATUS)
    timer = widget.findChild(QTimer, "poll_timer")
    timer.timeout.emit()

    assert_polls(network, 2)
    network.replies[1].time_out()
    assert_display(widget, FIRST_STATUS)
    assert widget.isVisible()
    assert timer.isActive()
    timer.timeout.emit()

    assert_polls(network, 3)
    network.replies[2].succeed(NEXT_STATUS)
    assert_display(widget, NEXT_STATUS)

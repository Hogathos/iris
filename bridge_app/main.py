"""Slice 1 window: read-only view of the bridge live status."""

import json
import sys

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QApplication,
    QFormLayout,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

STATUS_URL = "http://100.81.3.18:8000/"
POLL_INTERVAL_MS = 10_000


class BridgeWindow(QWidget):
    """Show the watcher status, seen count, and log tail from the bridge."""

    def __init__(self, network_manager=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Bridge status")
        self._network = network_manager or QNetworkAccessManager(self)

        self.refresh_button = QPushButton("Refresh", self)
        self.refresh_button.setObjectName("refresh_button")
        self.refresh_button.clicked.connect(self.refresh_now)

        self.status_value = self._value_label("status_value")
        self.seen_count_value = self._value_label("seen_count_value")

        self.log_tail = QPlainTextEdit(self)
        self.log_tail.setObjectName("log_tail")
        self.log_tail.setReadOnly(True)

        form = QFormLayout()
        form.addRow("Status:", self.status_value)
        form.addRow("Seen:", self.seen_count_value)
        form.addRow("Log:", self.log_tail)

        layout = QVBoxLayout(self)
        layout.addWidget(self.refresh_button)
        layout.addLayout(form)

        self.poll_timer = QTimer(self)
        self.poll_timer.setObjectName("poll_timer")
        self.poll_timer.setInterval(POLL_INTERVAL_MS)
        self.poll_timer.setSingleShot(False)
        self.poll_timer.timeout.connect(self.refresh_now)
        self.poll_timer.start()

        self.refresh_now()

    def _value_label(self, name):
        from PySide6.QtWidgets import QLabel

        label = QLabel("", self)
        label.setObjectName(name)
        return label

    def refresh_now(self):
        """Start one status poll without blocking the window."""
        request = QNetworkRequest(QUrl(STATUS_URL))
        reply = self._network.get(request)
        reply.finished.connect(lambda: self._on_poll_finished(reply))

    def _on_poll_finished(self, reply):
        try:
            if reply.error() != QNetworkReply.NetworkError.NoError:
                return
            payload = json.loads(bytes(reply.readAll()))
            self.status_value.setText(str(payload["status"]))
            self.seen_count_value.setText(str(payload["seen_count"]))
            self.log_tail.setPlainText("\n".join(payload["log_tail"]))
        finally:
            reply.deleteLater()


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    window = BridgeWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

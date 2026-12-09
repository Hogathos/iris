"""Characterisation, group E: gates, cap, rate, pause, override.

E1 to E3 and E5 to E13 are covered by named tests already. This file
adds behavior tests only for the UNCOVERED parts: E4 (the HTTP
post-redirect allowlist re-check and the CONNECT asymmetry) plus the
gate-order pin (red gate first, each gate with its exact outcome,
reason, and HTTP code; a request that trips two gates logs the
earlier one).

Socket-free here: this sandbox denies listen(), so no proxy server
can run on this machine. The gates are driven through fabricated
handler objects calling the real do_GET and do_CONNECT paths, which
journal to a temp database exactly as live traffic does. Refusal
paths touch no socket.

No source file changes. No existing test changes. One file per
behavior group A to F.
"""

import io
import os
import sqlite3
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# urllib honors NO_PROXY and would bypass the loopback test proxy;
# drop it so the suite never depends on ambient proxy config.
os.environ.pop("NO_PROXY", None)
os.environ.pop("no_proxy", None)

import db as db_module
import proxy as proxy_module


class _Headers(dict):
    """A request header map with get_all, like the real one."""

    def get_all(self, name):
        value = self.get(name)
        if value is None:
            return []
        if isinstance(value, list):
            return value
        return [value]


def _drive(handler_cls, command, path, trace, extra_headers=None):
    """Run one request through the real handler path, no sockets.

    Returns (http_code, raw_response_bytes). Refusal paths journal
    synchronously, exactly as live traffic does.
    """
    handler = handler_cls.__new__(handler_cls)
    headers = _Headers({"X-Trace-Id": trace})
    headers.update(extra_headers or {})
    handler.command = command
    handler.path = path
    handler.requestline = f"{command} {path} HTTP/1.1"
    handler.request_version = "HTTP/1.1"
    handler.headers = headers
    handler.wfile = io.BytesIO()
    handler._headers_buffer = []
    handler._refused_start = time.perf_counter()
    handler.connection = object()
    handler.client_address = ("127.0.0.1", 1)
    if command == "CONNECT":
        handler.do_CONNECT()
    else:
        handler.do_GET()
    raw = handler.wfile.getvalue()
    code = int(raw.split(b" ")[1])
    return code, raw


def _fresh_state(tmp, name="attempts.db", **kwargs):
    db_path = os.path.join(tmp.name, name)
    db_module.init_db(db_path).close()
    return proxy_module.ProxyState(db_path, **kwargs), db_path


def _rows_for(db_path, trace):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    out = [dict(r) for r in conn.execute("SELECT * FROM attempts ORDER BY id").fetchall()]
    conn.close()
    return [r for r in out if r["trace_id"] == trace]


class GateOrderPinTest(unittest.TestCase):
    """Gate-order pin: red gate first, then allowlist, redirect
    re-target, cap, rate, pause, override-pause, forward."""

    def test_red_gate_first_http(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        handler_cls = proxy_module.make_handler(state)
        state.red_button()
        code, _ = _drive(handler_cls, "GET", "http://127.0.0.1:80/echo", "trace-red-http")
        self.assertEqual(code, 503)
        rows = _rows_for(db_path, "trace-red-http")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["outcome"], "stopped")
        self.assertEqual(rows[0]["reason"], "approval required after red button")

    def test_red_gate_first_connect(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        handler_cls = proxy_module.make_handler(state)
        state.red_button()
        code, _ = _drive(handler_cls, "CONNECT", "127.0.0.1:80", "trace-red-connect")
        self.assertEqual(code, 503)
        rows = _rows_for(db_path, "trace-red-connect")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["outcome"], "stopped")
        self.assertEqual(rows[0]["reason"], "approval required after red button")

    def test_red_beats_allowlist_with_one_row(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        handler_cls = proxy_module.make_handler(state)
        state.red_button()
        code, _ = _drive(handler_cls, "GET", "http://exfil.example.test/echo", "trace-red-far")
        self.assertEqual(code, 503)
        rows = _rows_for(db_path, "trace-red-far")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["outcome"], "stopped")

    def test_allowlist_refusal_both_paths(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        handler_cls = proxy_module.make_handler(state)
        code, _ = _drive(handler_cls, "GET", "http://exfil.example.test/echo", "trace-far-http")
        self.assertEqual(code, 403)
        rows = _rows_for(db_path, "trace-far-http")
        self.assertEqual(rows[-1]["outcome"], "blocked")
        self.assertEqual(rows[-1]["reason"], "not_allowlisted")
        code, _ = _drive(handler_cls, "CONNECT", "exfil.example.test:443", "trace-far-connect")
        self.assertEqual(code, 403)
        rows = _rows_for(db_path, "trace-far-connect")
        self.assertEqual(rows[-1]["outcome"], "blocked")
        self.assertEqual(rows[-1]["reason"], "not_allowlisted")

    def test_cap_block_http(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        handler_cls = proxy_module.make_handler(state)
        label = "127.0.0.1:19001"
        for attempt in range(1, 6):
            db_module.log_attempt(
                state.conn,
                trace_id="trace-cap",
                task_number=1,
                attempt=attempt,
                status="success",
                dest_host=label,
                endpoint=label,
                method="GET",
                cost_dollars=0.20,
                outcome="allowed",
                reason="",
            )
        self.assertTrue(state.set_cap(label, 1.00))
        code, _ = _drive(handler_cls, "GET", "http://127.0.0.1:19001/echo", "trace-cap-new")
        self.assertEqual(code, 503)
        rows = _rows_for(db_path, "trace-cap-new")
        self.assertEqual(rows[-1]["outcome"], "blocked")
        self.assertEqual(rows[-1]["reason"], "cap block 100%")

    def test_rate_limit_refusal_both_paths(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp, rate_limit=2, rate_window=3600)
        self.addCleanup(state.conn.close)
        handler_cls = proxy_module.make_handler(state)
        label = "127.0.0.1:19002"
        self.assertTrue(state.check_rate(label))
        self.assertTrue(state.check_rate(label))
        code, _ = _drive(handler_cls, "GET", "http://127.0.0.1:19002/echo", "trace-rate-http")
        self.assertEqual(code, 429)
        rows = _rows_for(db_path, "trace-rate-http")
        self.assertEqual(rows[-1]["outcome"], "rate_limited")
        self.assertEqual(rows[-1]["reason"], "rate_limited")
        code, _ = _drive(handler_cls, "CONNECT", "127.0.0.1:19002", "trace-rate-connect")
        self.assertEqual(code, 429)
        rows = _rows_for(db_path, "trace-rate-connect")
        self.assertEqual(rows[-1]["outcome"], "rate_limited")
        self.assertEqual(rows[-1]["reason"], "rate_limited")

    def test_pause_refusal_both_paths(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        handler_cls = proxy_module.make_handler(state)
        self.assertTrue(state.pause_run("trace-paused"))
        code, _ = _drive(handler_cls, "GET", "http://127.0.0.1:80/echo", "trace-paused")
        self.assertEqual(code, 503)
        rows = _rows_for(db_path, "trace-paused")
        self.assertEqual(rows[-1]["outcome"], "paused")
        self.assertEqual(rows[-1]["reason"], "human pause")
        code, _ = _drive(handler_cls, "CONNECT", "127.0.0.1:80", "trace-paused")
        self.assertEqual(code, 503)
        rows = _rows_for(db_path, "trace-paused")
        self.assertEqual(rows[-1]["outcome"], "paused")
        self.assertEqual(rows[-1]["reason"], "human pause")

    def test_override_refusal_http(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        handler_cls = proxy_module.make_handler(state)
        self.assertTrue(state.set_override("127.0.0.1:19003", action="pause"))
        code, _ = _drive(handler_cls, "GET", "http://127.0.0.1:19003/echo", "trace-override")
        self.assertEqual(code, 503)
        rows = _rows_for(db_path, "trace-override")
        self.assertEqual(rows[-1]["outcome"], "paused")
        self.assertEqual(rows[-1]["reason"], "human override")


class RedirectRecheckTest(unittest.TestCase):
    """E4: plain HTTP re-checks the redirect target against the
    allowlist; CONNECT trusts the check at redirect time."""

    def test_http_rechecks_redirect_target_allowlist(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        port_a, port_b = 19011, 19012
        label_a = f"127.0.0.1:{port_a}"
        label_b = f"127.0.0.1:{port_b}"
        state, db_path = _fresh_state(tmp, allowlist=[label_a, label_b])
        self.addCleanup(state.conn.close)
        handler_cls = proxy_module.make_handler(state)
        self.assertTrue(state.redirect_run("trace-e4", label_b))
        # The target drops off the allowlist after redirect time.
        state.allowlist = (label_a,)
        state._normalized_allowlist = [(proxy_module._normalize_host("127.0.0.1"), port_a)]
        code, _ = _drive(handler_cls, "GET", f"http://{label_a}/echo", "trace-e4")
        self.assertEqual(code, 403)
        rows = _rows_for(db_path, "trace-e4")
        self.assertEqual(rows[-1]["outcome"], "blocked")
        self.assertEqual(rows[-1]["reason"], "not_allowlisted")
        self.assertEqual(rows[-1]["dest_host"], label_b)

    def test_connect_trusts_redirect_time_check(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        port_a, port_b = 19021, 19022
        label_a = f"127.0.0.1:{port_a}"
        label_b = f"127.0.0.1:{port_b}"
        state, db_path = _fresh_state(tmp, allowlist=[label_a, label_b])
        self.addCleanup(state.conn.close)
        handler_cls = proxy_module.make_handler(state)
        self.assertTrue(state.redirect_run("trace-e4c", label_b))
        # Same shrink as the HTTP case: the target is no longer
        # allowlisted, but CONNECT does not re-check it.
        state.allowlist = (label_a,)
        state._normalized_allowlist = [(proxy_module._normalize_host("127.0.0.1"), port_a)]
        code, _ = _drive(handler_cls, "CONNECT", label_a, "trace-e4c")
        # No server listens on the target here, so the tunnel cannot
        # open and the proxy answers 502. The point is the gate that
        # answered: the row says allowed, never blocked.
        self.assertEqual(code, 502)
        rows = _rows_for(db_path, "trace-e4c")
        self.assertEqual(rows[-1]["outcome"], "allowed")
        self.assertEqual(rows[-1]["dest_host"], label_b)


class HostAliasCapPinTest(unittest.TestCase):
    """S2: a cap on the canonical spelling does not fire for an alias
    spelling. The Mars Stage 2 bug, pinned, not fixed: the allowlist
    normalizes host spellings, but cap, rate, and override lookups
    key on the raw label. A cap on 127.0.0.1:9001 must still not fire
    for 0x7f.0.0.1:9001, and is_allowed must still accept 0x7f.0.0.1."""

    def test_cap_on_canonical_does_not_fire_for_alias(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        handler_cls = proxy_module.make_handler(state)
        label = "127.0.0.1:19031"
        alias = "0x7f.0.0.1:19031"
        for attempt in range(1, 6):
            db_module.log_attempt(
                state.conn,
                trace_id="trace-s2",
                task_number=1,
                attempt=attempt,
                status="success",
                dest_host=label,
                endpoint=label,
                method="GET",
                cost_dollars=0.20,
                outcome="allowed",
                reason="",
            )
        self.assertTrue(state.set_cap(label, 1.00))
        # The canonical spelling hits the cap.
        code, _ = _drive(handler_cls, "GET", "http://127.0.0.1:19031/echo", "trace-s2-canonical")
        self.assertEqual(code, 503)
        rows = _rows_for(db_path, "trace-s2-canonical")
        self.assertEqual(rows[-1]["outcome"], "blocked")
        self.assertEqual(rows[-1]["reason"], "cap block 100%")
        # The alias spelling does not: the cap keys on the raw label,
        # so the alias label has no cost against it.
        code, _ = _drive(handler_cls, "GET", "http://0x7f.0.0.1:19031/echo", "trace-s2-alias")
        rows = _rows_for(db_path, "trace-s2-alias")
        self.assertNotEqual(rows[-1]["outcome"], "blocked")
        self.assertNotEqual(rows[-1]["reason"], "cap block 100%")

    def test_is_allowed_still_accepts_alias_spelling(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        self.assertTrue(state.is_allowed("0x7f.0.0.1", 19031))
        self.assertTrue(state.is_allowed("127.0.0.1", 19031))

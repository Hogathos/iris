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

import faulthandler
import json
import os
import sqlite3
import sys
import tempfile
import textwrap
import threading
import time
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

if "--live-probe" not in sys.argv:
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
    """Demo claim verdicts, oldest first, from a fresh read-only connection."""
    p = Path(db_path)
    try:
        if not p.exists() or p.stat().st_size == 0:
            return []
    except OSError:
        return []
    conn = sqlite3.connect(_sqlite_ro_uri(db_path), uri=True, timeout=1.0)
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
        self.addCleanup(_wait_demo_threads_exit)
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
        _wait_demo_threads_exit()
        self.assertEqual(verdicts, ["Correct", "Unverified", "Incorrect"])
        notebook = os.path.join(tmp.name, "demo-notebook.json")
        with open(notebook, encoding="utf-8") as handle:
            self.assertEqual(json.load(handle), ["groceries", "bread"])

    def test_consumer_demo_button_joins_demo_threads_before_closing_connection(self):
        """Ticket #100 (P3-2): demo threads must exit before cleanup closes state.conn."""
        orig_clear_setting = db_module.clear_setting
        self.addCleanup(setattr, db_module, "clear_setting", orig_clear_setting)

        def slow_clear_lease(conn, key: str) -> None:
            if key.startswith("demo_lease:"):
                time.sleep(0.35)
            orig_clear_setting(conn, key)

        db_module.clear_setting = slow_clear_lease
        alive_at_close: list[bool] = []

        class _TrackedConsumerButtonTest(ConsumerButtonTest):
            def addCleanup(self, function, /, *args, **kwargs):
                if getattr(function, "__name__", None) == "close" and isinstance(
                    getattr(function, "__self__", None), sqlite3.Connection
                ):

                    def tracked_close():
                        alive_at_close.append(any(t.name == "iris-demo" and t.is_alive() for t in threading.enumerate()))
                        _wait_demo_threads_exit()
                        return function(*args, **kwargs)

                    return super().addCleanup(tracked_close)
                return super().addCleanup(function, *args, **kwargs)

        inner = _TrackedConsumerButtonTest("test_consumer_demo_button_runs_the_real_demo")
        try:
            inner.test_consumer_demo_button_runs_the_real_demo()
        finally:
            try:
                inner.doCleanups()
            finally:
                _wait_demo_threads_exit()
        self.assertEqual(
            alive_at_close,
            [False],
            "iris-demo thread was still alive when cleanup closed state.conn",
        )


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


# ---------------------------------------------------------------------------
# Phase 1a reproducing tests (Items 3, 4, 5, 8)
# ---------------------------------------------------------------------------

import concurrent.futures
import contextlib
import html as _html
import http.client
from pathlib import Path
import re
import socket
import stat
import subprocess
import urllib.parse

import run_states as run_states_module
from starlette.testclient import TestClient


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _http_call(port: int, data: str | None = None, timeout: float = 12.0) -> tuple[int, str]:
    with contextlib.closing(http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)) as conn:
        if data is None:
            conn.request("GET", "/?tier=simple")
        else:
            conn.request(
                "POST",
                "/tools/run-demo",
                data,
                {"Content-Type": "application/x-www-form-urlencoded"},
            )
        resp = conn.getresponse()
        return resp.status, resp.read().decode("utf-8", errors="replace")


def _fetch_form_data(port: int) -> str:
    status, body = _http_call(port)
    if status != 200 or 'action="/tools/run-demo"' not in body:
        raise AssertionError(f"Expected 200 with run-demo form, got {status}")
    match = re.search(r'name="token" value="([^"]+)"', body)
    if match is None:
        raise AssertionError("No form token found in dashboard HTML")
    return urllib.parse.urlencode({"tier": "simple", "token": match.group(1)})


def _wait_until(predicate, timeout: float = 15.0, interval: float = 0.01, on_timeout=None) -> None:
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() > deadline:
            extra = ""
            if on_timeout is not None:
                try:
                    extra = str(on_timeout() or "")
                except Exception as exc:
                    extra = f"(failed to collect timeout diagnostic: {exc!r})"
            if extra:
                raise TimeoutError(f"Timed out waiting for condition\n{extra}")
            raise TimeoutError("Timed out waiting for condition")
        time.sleep(interval)


def _collect_child_stderr(
    entries: list[tuple[str, subprocess.Popen, Path | None]],
    max_chars: int = 4000,
) -> str:
    """Stop still-running child processes if needed and format their stderr for timeout diagnostics."""
    sections: list[str] = []
    for label, proc, err_path in entries:
        rc_before = proc.poll()
        text = ""
        if err_path is not None:
            if proc.poll() is None:
                if proc.stdin and not proc.stdin.closed:
                    try:
                        proc.stdin.close()
                    except OSError:
                        pass
                try:
                    proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    try:
                        proc.wait(timeout=2.0)
                    except subprocess.TimeoutExpired:
                        pass
            if err_path.exists():
                try:
                    text = err_path.read_text(encoding="utf-8", errors="replace")
                except OSError as exc:
                    text = f"(could not read {err_path}: {exc!r})"
        else:
            if proc.poll() is None:
                try:
                    proc.terminate()
                except OSError:
                    pass
                if proc.stdin is not None and proc.stdin.closed:
                    try:
                        proc.wait(timeout=3.0)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        try:
                            proc.wait(timeout=3.0)
                        except subprocess.TimeoutExpired:
                            pass
                    if proc.stderr and not proc.stderr.closed:
                        try:
                            text = proc.stderr.read() or ""
                        except (OSError, ValueError) as exc:
                            text = f"(failed to read stderr pipe: {exc!r})"
                else:
                    try:
                        _out, err = proc.communicate(timeout=3.0)
                        text = err or ""
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        try:
                            _out, err = proc.communicate(timeout=3.0)
                            text = err or ""
                        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                            text = f"(failed to drain stderr pipe: {exc!r})"
                    except (OSError, ValueError) as exc:
                        text = f"(failed to drain stderr pipe: {exc!r})"
            elif proc.stderr and not proc.stderr.closed:
                try:
                    text = proc.stderr.read() or ""
                except (OSError, ValueError) as exc:
                    text = f"(failed to read stderr pipe: {exc!r})"
        stripped = text.strip()
        tail = stripped[-max_chars:] if stripped else "(empty)"
        sections.append(f"[child-{label} rc_before={rc_before} rc_after={proc.poll()} stderr]\n{tail}")
    return "\n".join(sections)


_CHILD_STACK_DUMP_ENV = "IRIS_TEST_STACK_DUMP_PATH"
# Parent _wait_until timeout is 15.0s; arm faulthandler 0.2s past that (15.0 + 0.2 = 15.2s)
# so a real 15s stall fires the dump right past the measured window (and before Step 3
# terminates or closes the child) while passing runs finish earlier and cancel the timer cleanly.
_CHILD_STACK_DUMP_DELAY = 15.2
_CHILD_STACK_DUMP_GRACE_SECONDS = 2.0


def _wrap_child_code_with_stack_dump(child_code: str, delay: float | None = None) -> str:
    """Prefix child -c code with a faulthandler watchdog armed on readiness print."""
    effective_delay = _CHILD_STACK_DUMP_DELAY if delay is None else float(delay)
    body = child_code if child_code.endswith("\n") else child_code + "\n"
    indented = textwrap.indent(body, "    ")
    return (
        "import builtins as _iris_fh_b, faulthandler as _iris_fh, os as _iris_fh_os\n"
        f"_iris_fh_path = _iris_fh_os.environ.get({_CHILD_STACK_DUMP_ENV!r})\n"
        "_iris_fh_file = open(_iris_fh_path, 'w', encoding='utf-8') if _iris_fh_path else None\n"
        "_iris_fh_orig_print = _iris_fh_b.print\n"
        "_iris_fh_armed = False\n"
        "def _iris_fh_print(*args, **kwargs):\n"
        "    global _iris_fh_armed\n"
        "    _iris_fh_b.print = _iris_fh_orig_print\n"
        "    if _iris_fh_file is not None and not _iris_fh_armed:\n"
        "        _iris_fh_armed = True\n"
        f"        _iris_fh.dump_traceback_later({effective_delay!r}, file=_iris_fh_file)\n"
        "    return _iris_fh_orig_print(*args, **kwargs)\n"
        "if _iris_fh_file is not None:\n"
        "    _iris_fh_b.print = _iris_fh_print\n"
        "try:\n"
        f"{indented}"
        "finally:\n"
        "    _iris_fh_b.print = _iris_fh_orig_print\n"
        "    if _iris_fh_file is not None:\n"
        "        _iris_fh.cancel_dump_traceback_later()\n"
        "        _iris_fh_file.close()\n"
    )


def _sqlite_ro_uri(db_path: str | Path) -> str:
    """Build a read-only SQLite URI for db_path without altering the file or WAL."""
    posix = Path(os.path.abspath(str(db_path))).as_posix()
    return f"file:{urllib.parse.quote(posix, safe='/:')}?mode=ro"


def _pid_is_alive(pid: int | None) -> bool | None:
    """Dependency-free liveness probe for a holder PID read from notebook lock metadata."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return None
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        process_query_limited_information = 0x1000
        error_access_denied = 5
        still_active = 259
        handle = kernel32.OpenProcess(process_query_limited_information, False, pid)
        if not handle:
            return True if ctypes.get_last_error() == error_access_denied else False
        try:
            exit_code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return None
            return exit_code.value == still_active
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _collect_timeout_dump(
    db_paths: list[str | Path],
    notebook_path: str | Path,
    child_entries: list[tuple[str, subprocess.Popen, Path | None]] | None = None,
    stack_entries: list[tuple[str, Path]] | None = None,
) -> str:
    """Collect rows, lock metadata, stderr, and thread stacks on specimen timeout.

    Capture order is load-bearing: rows first (read-only), lock state while children
    still run, stderr third (closes stdin and lets children exit), stacks last.
    """
    out: list[str] = []

    # FIRST: rows (fresh read-only connection, exact parent-computed paths).
    out.append("=== ROWS ===")
    for db_path in db_paths:
        raw_path = str(db_path)
        if os.path.exists(raw_path):
            try:
                db_size = f"{os.path.getsize(raw_path)} bytes"
            except OSError as exc:
                db_size = f"error({exc!r})"
        else:
            db_size = "absent"
        wal_path = f"{raw_path}-wal"
        if os.path.exists(wal_path):
            try:
                wal_size = f"{os.path.getsize(wal_path)} bytes"
            except OSError as exc:
                wal_size = f"error({exc!r})"
        else:
            wal_size = "absent"
        out.append(f"[db] path={raw_path} size={db_size} wal_size={wal_size}")
        if not os.path.exists(raw_path):
            out.append("attempts (0 rows):\n  (0 rows)")
            out.append("claims (0 rows):\n  (0 rows)")
            continue
        try:
            file_bytes = os.path.getsize(raw_path)
        except OSError:
            file_bytes = -1
        if file_bytes == 0:
            out.append("attempts (0 rows):\n  (0 rows)")
            out.append("claims (0 rows):\n  (0 rows)")
            continue
        try:
            with contextlib.closing(sqlite3.connect(_sqlite_ro_uri(raw_path), uri=True, timeout=1.0)) as conn:
                conn.row_factory = sqlite3.Row
                for table in ("attempts", "claims"):
                    try:
                        rows = conn.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
                    except sqlite3.Error as exc:
                        out.append(f"{table} (error: {exc!r})")
                        continue
                    out.append(f"{table} ({len(rows)} rows):")
                    if not rows:
                        out.append("  (0 rows)")
                    else:
                        for row in rows:
                            out.append(f"  {json.dumps(dict(row), ensure_ascii=False, default=str)}")
        except sqlite3.Error as exc:
            out.append(f"attempts (error opening read-only: {exc!r})")
            out.append(f"claims (error opening read-only: {exc!r})")

    # SECOND: lock facts while children still hold whatever they hold.
    out.append("=== LOCK ===")
    nb_str = str(notebook_path)
    lock_path = f"{os.path.abspath(nb_str)}.lock"
    lock_exists = os.path.exists(lock_path)
    metadata_text = "(absent)"
    holder_trace_id = None
    holder_pid = None
    if lock_exists:
        fd = None
        try:
            fd = os.open(lock_path, os.O_RDONLY)
            os.lseek(fd, 1, os.SEEK_SET)
            raw_meta = os.read(fd, 4096)
        except OSError as exc:
            metadata_text = f"(error reading lock metadata: {exc!r})"
        else:
            decoded = raw_meta.decode("utf-8", errors="replace").strip("\x00").strip()
            if not decoded:
                metadata_text = "(empty)"
            else:
                metadata_text = decoded
                try:
                    parsed = json.loads(decoded)
                except ValueError as exc:
                    metadata_text = f"{decoded} (json error: {exc!r})"
                else:
                    if isinstance(parsed, dict):
                        holder_trace_id = parsed.get("trace_id")
                        holder_pid = parsed.get("pid")
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
    holder_alive = _pid_is_alive(holder_pid)
    try:
        running = demo_module.demo_running(nb_str)
    except Exception as exc:
        running = f"error({exc!r})"
    out.append(f"notebook_path={nb_str}")
    out.append(f"lock_path={lock_path}")
    out.append(f"exists={lock_exists}")
    out.append(f"metadata={metadata_text}")
    out.append(f"holder_trace_id={holder_trace_id!r}")
    out.append(f"holder_pid={holder_pid!r}")
    out.append(f"holder_pid_alive={holder_alive!r}")
    out.append(f"demo_running={running!r}")

    # THIRD: stderr and liveness via the existing seam, unchanged.
    out.append("=== STDERR ===")
    if child_entries:
        out.append(_collect_child_stderr(child_entries))
    else:
        out.append("(in-process; no child processes)")

    # FOURTH: stacks, after stderr closes stdin and lets children exit.
    out.append("=== STACKS ===")
    if stack_entries:
        deadline = time.monotonic() + _CHILD_STACK_DUMP_GRACE_SECONDS
        prev_sizes: dict[str, int] = {}
        while time.monotonic() < deadline:
            all_stable = True
            for label, stack_path in stack_entries:
                try:
                    size = stack_path.stat().st_size if stack_path.exists() else 0
                except OSError:
                    size = 0
                if size <= 0 or prev_sizes.get(label) != size:
                    all_stable = False
                prev_sizes[label] = size
            if all_stable:
                break
            time.sleep(0.05)
        for label, stack_path in stack_entries:
            text = ""
            if stack_path.exists():
                try:
                    text = stack_path.read_text(encoding="utf-8", errors="replace").strip()
                except OSError as exc:
                    text = f"(could not read {stack_path}: {exc!r})"
            out.append(f"[child-{label} stacks path={stack_path}]")
            out.append(text if text else "(no stack dump captured)")
    elif not child_entries:
        out.append("[in-process stacks]")
        with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as tmp_f:
            faulthandler.dump_traceback(file=tmp_f, all_threads=True)
            tmp_f.flush()
            tmp_f.seek(0)
            text = tmp_f.read().strip()
        out.append(text if text else "(no stack dump captured)")
    else:
        out.append("(no stack dump captured)")

    return "\n".join(out)


def _wait_demo_threads_exit(timeout: float = 12.0) -> None:
    deadline = time.monotonic() + timeout
    while any(t.name == "iris-demo" and t.is_alive() for t in threading.enumerate()):
        if time.monotonic() > deadline:
            raise TimeoutError("iris-demo worker thread did not exit in time")
        time.sleep(0.02)


def _restore_writable(path) -> None:
    p = Path(path)
    if p.exists():
        try:
            p.chmod(stat.S_IWRITE | stat.S_IREAD)
        except OSError:
            pass


def _plain_text(html_body: str) -> str:
    section = html_body.split("<body>")[-1].split("<script>")[0]
    return " ".join(_html.unescape(re.sub(r"<[^>]*>", " ", section)).split())


def _run_state_for(db_path: str, trace_id: str) -> str:
    p = Path(db_path)
    try:
        if not p.exists() or p.stat().st_size == 0:
            return run_states_module.run_state([])
    except OSError:
        return run_states_module.run_state([])
    with contextlib.closing(sqlite3.connect(_sqlite_ro_uri(db_path), uri=True, timeout=1.0)) as conn:
        conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in conn.execute("SELECT * FROM attempts WHERE trace_id = ? ORDER BY id", (trace_id,)).fetchall()]
    return run_states_module.run_state(rows)


def _save_global_dashboard_state(test_case: unittest.TestCase) -> None:
    old_db = api_module.DB_PATH
    old_state = getattr(dashboard_module.app.state, "proxy_state", None)
    old_token = dashboard_module._server_token
    old_port = dashboard_module._server_port
    test_case.addCleanup(setattr, api_module, "DB_PATH", old_db)
    test_case.addCleanup(setattr, dashboard_module.app.state, "proxy_state", old_state)
    test_case.addCleanup(setattr, dashboard_module, "_server_token", old_token)
    test_case.addCleanup(setattr, dashboard_module, "_server_port", old_port)


def _start_controller(test_case: unittest.TestCase, db_path: str, instance_name: str | None = None):
    _save_global_dashboard_state(test_case)
    panel_port = _free_port()
    proxy_port = _free_port()
    kwargs = {"db_path": db_path, "panel_port": panel_port, "proxy_port": proxy_port}
    if instance_name is not None:
        kwargs["instance_name"] = instance_name
    controller = shell_module.AppController(**kwargs)
    test_case.addCleanup(controller.stop)
    test_case.addCleanup(_wait_demo_threads_exit)
    test_case.assertTrue(controller.start(), controller.start_error)
    return controller


def _setup_dashboard_client(test_case: unittest.TestCase, db_path: str, state):
    _save_global_dashboard_state(test_case)
    api_module.DB_PATH = db_path
    dashboard_module.app.state.proxy_state = state
    token = dashboard_module.install_identity(8191)
    client = TestClient(
        dashboard_module.app,
        base_url="http://127.0.0.1:8191",
        follow_redirects=False,
        raise_server_exceptions=False,
    )
    return client, token


class PreFlightRaceTest(unittest.TestCase):
    """Item 3: simultaneous POST /tools/run-demo must start at most one Run."""

    def test_synchronized_pair_barrier_allows_only_one_run(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db_path = os.path.join(tmp.name, "attempts.db")
        notes = Path(tmp.name) / "demo-notebook.json"
        self.addCleanup(_restore_writable, notes)
        controller = _start_controller(self, db_path, instance_name=f"iris-race-{_free_port()}")
        data = _fetch_form_data(controller.panel_port)

        orig_ensure = demo_module.ensure_folder
        self.addCleanup(setattr, demo_module, "ensure_folder", orig_ensure)
        gate = threading.Barrier(2, timeout=8)

        def sync_ensure(path):
            result = orig_ensure(path)
            if threading.current_thread().name != "iris-demo":
                try:
                    gate.wait()
                except threading.BrokenBarrierError:
                    pass
            return result

        demo_module.ensure_folder = sync_ensure
        start_barrier = threading.Barrier(2, timeout=8)

        def send(_idx):
            start_barrier.wait()
            status, _body = _http_call(controller.panel_port, data)
            if status == 409:
                gate.abort()
            return status

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(send, range(2)))

        _wait_demo_threads_exit()
        self.assertEqual(sorted(statuses), [303, 409])
        self.assertFalse(demo_module.demo_running())
        claims = _verdicts(db_path)
        self.assertEqual(len(claims), 3)

    def test_burst_twelve_simultaneous_posts_allow_only_one_run(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db_path = os.path.join(tmp.name, "attempts.db")
        notes = Path(tmp.name) / "demo-notebook.json"
        self.addCleanup(_restore_writable, notes)
        controller = _start_controller(self, db_path, instance_name=f"iris-burst-{_free_port()}")
        data = _fetch_form_data(controller.panel_port)

        n = 12
        start_barrier = threading.Barrier(n, timeout=8)

        def send(_idx):
            start_barrier.wait()
            status, _body = _http_call(controller.panel_port, data)
            return status

        with concurrent.futures.ThreadPoolExecutor(max_workers=n) as pool:
            statuses = list(pool.map(send, range(n)))

        _wait_demo_threads_exit()
        self.assertEqual(statuses.count(303), 1)
        self.assertEqual(statuses.count(409), 11)
        self.assertFalse(demo_module.demo_running())
        claims = _verdicts(db_path)
        self.assertEqual(len(claims), 3)


class CrossProcessLockTest(unittest.TestCase):
    """Item 4: two processes sharing one notebook folder cannot run overlapping demos."""

    def test_cross_process_notebook_lock_refuses_second_process(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        a_db = root / "a.db"
        b_db = root / "b.db"
        notes = root / "demo-notebook.json"
        repo_root = str(Path(__file__).resolve().parent.parent)

        child_code = (
            "import sys; "
            f"sys.path.insert(0, {repo_root!r}); "
            "from appmode import shell; "
            "c = shell.AppController(db_path=sys.argv[1], panel_port=int(sys.argv[2]), "
            "proxy_port=int(sys.argv[3]), instance_name='iris-app-mode'); "
            "assert c.start(), c.start_error; "
            "print(c.panel_port, flush=True); "
            "\ntry:\n    sys.stdin.readline()\nfinally:\n    c.stop()\n"
        )
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        for key in ("NO_PROXY", "no_proxy"):
            seen = [p.strip() for p in env.get(key, "").split(",") if p.strip()]
            for host in ("127.0.0.1", "localhost"):
                if host not in seen:
                    seen.append(host)
            env[key] = ",".join(seen)

        wrapped_child_code = _wrap_child_code_with_stack_dump(child_code)
        children = []
        err_handles = []
        stack_entries: list[tuple[str, Path]] = []
        try:
            ports = []
            launched: list[tuple[str, subprocess.Popen]] = []
            for label, db_path in (("a", a_db), ("b", b_db)):
                err_file = open(root / f"child-{label}.err", "w", encoding="utf-8")
                err_handles.append(err_file)
                stack_path = root / f"child-{label}.stacks"
                stack_entries.append((label, stack_path))
                child_env = env.copy()
                child_env[_CHILD_STACK_DUMP_ENV] = str(stack_path)
                panel_port = _free_port()
                proxy_port = _free_port()
                proc = subprocess.Popen(
                    [sys.executable, "-u", "-c", wrapped_child_code, str(db_path), str(panel_port), str(proxy_port)],
                    cwd=repo_root,
                    env=child_env,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=err_file,
                    text=True,
                )
                children.append(proc)
                launched.append((label, proc))
            for label, proc in launched:
                line = proc.stdout.readline().strip()
                if not line.isdigit():
                    diag = _collect_child_stderr([(label, proc, root / f"child-{label}.err")])
                    self.fail(f"Child {label} failed to start, got {line!r}\n{diag}")
                ports.append(int(line))

            child_diag_entries = [
                ("a", children[0], root / "child-a.err"),
                ("b", children[1], root / "child-b.err"),
            ]

            def timeout_dump() -> str:
                return _collect_timeout_dump(
                    db_paths=[a_db, b_db],
                    notebook_path=notes,
                    child_entries=child_diag_entries,
                    stack_entries=stack_entries,
                )

            pa, pb = ports
            data_a = _fetch_form_data(pa)
            data_b = _fetch_form_data(pb)

            status_a, _body_a = _http_call(pa, data_a)
            self.assertEqual(status_a, 303)
            _wait_until(
                lambda: len(_verdicts(str(a_db))) == 1,
                timeout=15,
                on_timeout=timeout_dump,
            )

            status_b, body_b = _http_call(pb, data_b)
            self.assertEqual(status_b, 409)
            self.assertNotIn("Traceback", body_b)
            self.assertIn("running", _plain_text(body_b).lower())
            self.assertEqual(len(_verdicts(str(b_db))), 0)

            _wait_until(
                lambda: len(_verdicts(str(a_db))) == 3,
                timeout=15,
                on_timeout=timeout_dump,
            )
            self.assertEqual([c["verdict"] for c in _verdicts(str(a_db))], ["Correct", "Unverified", "Incorrect"])
            self.assertEqual(json.loads(notes.read_text(encoding="utf-8")), ["groceries", "bread"])

            # Once Process A releases the lock after finishing, Process B can run cleanly.
            deadline = time.monotonic() + 5.0
            retry_status = None
            while time.monotonic() < deadline:
                retry_status, _retry_body = _http_call(pb, data_b)
                if retry_status != 409:
                    break
                time.sleep(0.05)
            self.assertEqual(retry_status, 303)
            _wait_until(
                lambda: len(_verdicts(str(b_db))) == 3,
                timeout=15,
                on_timeout=timeout_dump,
            )
            self.assertEqual([c["verdict"] for c in _verdicts(str(b_db))], ["Correct", "Unverified", "Incorrect"])
        finally:
            for proc in children:
                if proc.stdin and not proc.stdin.closed:
                    try:
                        proc.stdin.close()
                    except OSError:
                        pass
            for proc in children:
                try:
                    proc.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
                if proc.stdout and not proc.stdout.closed:
                    proc.stdout.close()
            for handle in err_handles:
                handle.close()


class VerdictWordingAndImmediateStopTest(unittest.TestCase):
    """Item 5: rendered explanations must match real read-backs; stop immediately on Incorrect."""

    def _run_verdict_case(self, case: str):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        db_path = str(root / "demo.db")
        notes = root / "demo-notebook.json"
        state = proxy_module.ProxyState(db_path)
        self.addCleanup(state.conn.close)
        _save_global_dashboard_state(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state

        self.assertTrue(callable(demo_module._read_notes))
        orig_verify = state.verify_read_back
        orig_read = demo_module._read_notes
        self.addCleanup(setattr, state, "verify_read_back", orig_verify)
        self.addCleanup(setattr, demo_module, "_read_notes", orig_read)
        self.addCleanup(lambda: notes.rmdir() if notes.is_dir() else None)
        self.addCleanup(_restore_writable, notes)

        seen = []

        def wrapped_read(pathname):
            return orig_read(pathname)

        def wrapped_verify(trace_id, claim, done_clause=None):
            idx = len(seen) + 1
            made_dir = case == f"unreadable{idx}"
            if made_dir:
                if notes.exists():
                    notes.unlink()
                notes.mkdir()
            elif case == f"missing{idx}":
                if notes.exists():
                    notes.unlink()
            elif case == "different1" and idx == 1:
                notes.write_text("[]", encoding="utf-8")
            elif case == "match3" and idx == 3:
                notes.write_text(json.dumps(["groceries", "bread", "milk"], indent=2), encoding="utf-8", newline="\n")
            elif case == "change3" and idx == 3:
                notes.write_text("[]", encoding="utf-8")
            elif case == "three_other" and idx == 3:
                notes.write_text(json.dumps(["groceries", "bread", "eggs"], indent=2), encoding="utf-8", newline="\n")
            elif case == "bad_json" and idx == 3:
                notes.write_text("[invalid", encoding="utf-8")
            try:
                verdict, card = orig_verify(trace_id, claim, done_clause)
            finally:
                if made_dir and notes.is_dir():
                    notes.rmdir()
            if case == "restore_after_verify" and idx == 3:
                # Overwrite with the exact 3 expected notes AFTER Verify returns Incorrect.
                notes.write_text(json.dumps(["groceries", "bread", "milk"], indent=2), encoding="utf-8", newline="\n")
            seen.append((verdict, card))
            return verdict, card

        demo_module._read_notes = wrapped_read
        state.verify_read_back = wrapped_verify

        trace_id = demo_module.run_demo(state, str(notes), interval_seconds=0)
        claims = _verdicts(db_path, trace_id)
        run_state = _run_state_for(db_path, trace_id)
        response = dashboard_module.run_detail(trace_id, tier="simple", request=_panel_request(state, 8191))
        html_body = response if isinstance(response, str) else response.body.decode("utf-8", errors="replace")
        plain = _plain_text(html_body)
        return claims, run_state, html_body, plain

    def test_unreadable_first_claim_reports_unreadable_and_no_trace(self):
        claims, _run_state, _html, plain = self._run_verdict_case("unreadable1")
        self.assertEqual(claims[0]["verdict"], "Unverified")
        self.assertNotIn("is there", claims[0]["found"])
        self.assertIn("could not be read", claims[0]["found"].lower())
        self.assertEqual(claims[1]["verdict"], "Unverified")
        self.assertNotIn("another computer", claims[1]["found"])
        self.assertIn("no trace", claims[1]["found"].lower())
        self.assertIn(claims[0]["found"], plain)
        self.assertIn(claims[1]["found"], plain)

    def test_unreadable_third_claim_reports_unreadable_and_finished(self):
        claims, _run_state, html_body, plain = self._run_verdict_case("unreadable3")
        self.assertEqual(claims[2]["verdict"], "Unverified")
        self.assertNotIn("It holds 2 notes, not 3.", claims[2]["found"])
        self.assertIn("could not be read", claims[2]["found"].lower())
        self.assertIn("Finished", plain)
        self.assertNotIn(">Running<", html_body)

    def test_missing_first_claim_stops_immediately_with_incorrect_wording(self):
        claims, run_state, _html, plain = self._run_verdict_case("missing1")
        self.assertEqual(claims[0]["verdict"], "Incorrect")
        self.assertNotIn("Iris could not tell", claims[0]["found"])
        self.assertEqual(len(claims), 1)
        self.assertEqual(run_state, "STOPPED")
        self.assertIn("Stopped", plain)

    def test_different_first_claim_stops_immediately_with_incorrect_wording(self):
        claims, run_state, _html, plain = self._run_verdict_case("different1")
        self.assertEqual(claims[0]["verdict"], "Incorrect")
        self.assertNotIn("Iris could not tell", claims[0]["found"])
        self.assertEqual(len(claims), 1)
        self.assertEqual(run_state, "STOPPED")
        self.assertIn("Stopped", plain)

    def test_matching_third_claim_reports_correct_and_finished(self):
        claims, _run_state, html_body, plain = self._run_verdict_case("match3")
        self.assertEqual(claims[2]["verdict"], "Correct")
        self.assertNotIn("Iris could not tell", claims[2]["found"])
        self.assertIn("Finished", plain)
        self.assertNotIn(">Running<", html_body)

    def test_missing_third_claim_reports_missing_not_two_notes(self):
        claims, _run_state, _html, _plain = self._run_verdict_case("missing3")
        self.assertEqual(claims[2]["verdict"], "Incorrect")
        self.assertNotIn("It holds 2 notes, not 3.", claims[2]["found"])
        lower = claims[2]["found"].lower()
        self.assertTrue(
            any(word in lower for word in ("missing", "does not exist", "not exist", "not found")),
            f"Expected missing-file wording, got: {claims[2]['found']!r}",
        )

    def test_emptied_third_claim_reports_zero_notes_not_two(self):
        claims, _run_state, _html, _plain = self._run_verdict_case("change3")
        self.assertEqual(claims[2]["verdict"], "Incorrect")
        self.assertNotIn("It holds 2 notes, not 3.", claims[2]["found"])
        self.assertIn("0 notes, not 3.", claims[2]["found"])

    def test_three_other_notes_does_not_say_three_notes_not_three(self):
        claims, _run_state, _html, _plain = self._run_verdict_case("three_other")
        self.assertEqual(claims[2]["verdict"], "Incorrect")
        self.assertNotIn("It holds 3 notes, not 3.", claims[2]["found"])
        lower = claims[2]["found"].lower()
        self.assertTrue(
            any(word in lower for word in ("did not match", "do not match", "not match", "different", "mismatch")),
            f"Expected content-mismatch wording, got: {claims[2]['found']!r}",
        )

    def test_bad_json_before_third_claim_completes_incorrect_and_stopped(self):
        claims, run_state, _html, _plain = self._run_verdict_case("bad_json")
        self.assertFalse(demo_module.demo_running())
        self.assertEqual(len(claims), 3)
        self.assertEqual(claims[2]["verdict"], "Incorrect")
        self.assertEqual(run_state, "STOPPED")
        self.assertNotIn("Iris could not tell", claims[2]["found"])
        self.assertNotIn("It holds 2 notes, not 3.", claims[2]["found"])

    def test_restoring_expected_notes_after_verify_does_not_corrupt_explanation(self):
        claims, run_state, _html, plain = self._run_verdict_case("restore_after_verify")
        self.assertEqual(len(claims), 3)
        self.assertEqual(claims[2]["verdict"], "Incorrect")
        self.assertEqual(run_state, "STOPPED")
        self.assertEqual(claims[2]["found"], "Iris looked in the demo notebook. It holds 2 notes, not 3.")
        self.assertNotIn("3 notes, but their contents did not match", claims[2]["found"])
        self.assertNotIn("3 notes, but their contents did not match", plain)

    def test_equal_size_equal_mtime_swap_around_verify_describes_checked_snapshot(self):
        expected_text = json.dumps(["groceries", "bread", "milk"], indent=2)
        target_len = len(expected_text.encode("utf-8"))
        one_base = json.dumps(["groceries"], indent=2)
        two_base = json.dumps(["groceries", "bread"], indent=2)
        pre_text = one_base[:-1] + (" " * (target_len - len(one_base.encode("utf-8")))) + "]"
        checked_text = two_base[:-1] + (" " * (target_len - len(two_base.encode("utf-8")))) + "]"
        post_text = expected_text
        self.assertEqual(len(pre_text.encode("utf-8")), target_len)
        self.assertEqual(len(checked_text.encode("utf-8")), target_len)
        self.assertEqual(len(post_text.encode("utf-8")), target_len)
        self.assertEqual(len(json.loads(pre_text)), 1)
        self.assertEqual(len(json.loads(checked_text)), 2)
        self.assertEqual(len(json.loads(post_text)), 3)

        fixed_ns = 1_766_300_000_000_000_000

        def write_pinned(path: Path, text: str) -> None:
            path.write_bytes(text.encode("utf-8"))
            os.utime(path, ns=(fixed_ns, fixed_ns))
            st = os.stat(path)
            self.assertEqual(st.st_size, target_len)
            self.assertEqual(st.st_mtime_ns, fixed_ns)

        for mode in ("direct_equal_size_mtime", "aba_restore_equal_size_mtime"):
            with self.subTest(mode=mode):
                tmp = tempfile.TemporaryDirectory()
                self.addCleanup(tmp.cleanup)
                root = Path(tmp.name)
                db_path = str(root / "demo.db")
                notes = root / "demo-notebook.json"
                state = proxy_module.ProxyState(db_path)
                self.addCleanup(state.conn.close)
                _save_global_dashboard_state(self)
                api_module.DB_PATH = db_path
                dashboard_module.app.state.proxy_state = state

                orig_verify = state.verify_read_back
                orig_rbf = state._read_back_file
                seen_claims = 0

                def wrapped_rbf(active_claim, _orig_rbf=orig_rbf, _notes=notes, _mode=mode):
                    if seen_claims == 3:
                        write_pinned(_notes, checked_text)
                    result = _orig_rbf(active_claim)
                    if seen_claims == 3 and _mode == "aba_restore_equal_size_mtime":
                        write_pinned(_notes, pre_text)
                    return result

                def wrapped_verify(trace_id, claim, done_clause=None, _orig_verify=orig_verify, _notes=notes):
                    nonlocal seen_claims
                    seen_claims += 1
                    if seen_claims == 3:
                        write_pinned(_notes, pre_text)
                    verdict, card = _orig_verify(trace_id, claim, done_clause)
                    if seen_claims == 3:
                        write_pinned(_notes, post_text)
                    return verdict, card

                state._read_back_file = wrapped_rbf
                state.verify_read_back = wrapped_verify
                try:
                    trace_id = demo_module.run_demo(state, str(notes), interval_seconds=0)
                finally:
                    state._read_back_file = orig_rbf
                    state.verify_read_back = orig_verify

                claims = _verdicts(db_path, trace_id)
                run_state = _run_state_for(db_path, trace_id)
                response = dashboard_module.run_detail(trace_id, tier="simple", request=_panel_request(state, 8191))
                html_body = response if isinstance(response, str) else response.body.decode("utf-8", errors="replace")
                plain = _plain_text(html_body)

                self.assertEqual(len(claims), 3)
                self.assertEqual(claims[2]["verdict"], "Incorrect")
                self.assertEqual(run_state, "STOPPED")
                self.assertEqual(claims[2]["found"], "Iris looked in the demo notebook. It holds 2 notes, not 3.")
                self.assertIn(claims[2]["found"], plain)
                self.assertNotIn("1 note", claims[2]["found"])
                self.assertNotIn("1 note", plain)
                self.assertNotIn("3 notes, but their contents did not match", claims[2]["found"])
                self.assertNotIn("3 notes, but their contents did not match", plain)

    def test_unavailable_checked_snapshot_states_plainly_without_guessing(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        db_path = str(root / "demo.db")
        notes = root / "demo-notebook.json"
        state = proxy_module.ProxyState(db_path)
        self.addCleanup(state.conn.close)
        _save_global_dashboard_state(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state

        orig_verify = state.verify_read_back
        seen_claims = 0

        def wrapped_verify(trace_id, claim, done_clause=None):
            nonlocal seen_claims
            seen_claims += 1
            if seen_claims == 3:
                notes.write_text(json.dumps(["groceries", "bread", "milk"], indent=2), encoding="utf-8")
                return (
                    "Incorrect",
                    {
                        "claim": claim,
                        "what_read": f"local file {notes}",
                        "source": "local filesystem",
                        "as_of": "",
                        "verdict": "Incorrect",
                        "why": "file text contradicted the claim",
                        "next": "Run stopped, human reviews the claim",
                    },
                )
            return orig_verify(trace_id, claim, done_clause)

        state.verify_read_back = wrapped_verify
        try:
            trace_id = demo_module.run_demo(state, str(notes), interval_seconds=0)
        finally:
            state.verify_read_back = orig_verify

        claims = _verdicts(db_path, trace_id)
        response = dashboard_module.run_detail(trace_id, tier="simple", request=_panel_request(state, 8191))
        html_body = response if isinstance(response, str) else response.body.decode("utf-8", errors="replace")
        plain = _plain_text(html_body)

        self.assertEqual(len(claims), 3)
        self.assertEqual(claims[2]["verdict"], "Incorrect")
        self.assertIn(claims[2]["found"], plain)
        found_lower = claims[2]["found"].lower()
        self.assertIn("snapshot", found_lower)
        self.assertIn("could not", found_lower)
        for bad in ("1 note", "2 notes", "3 notes"):
            self.assertNotIn(bad, claims[2]["found"])
        for bad_plain in ("holds 1 note", "holds 2 notes", "holds 3 notes"):
            self.assertNotIn(bad_plain, plain)


class FirstRunBadStatesTest(unittest.TestCase):
    """Item 8: bad first-run states must refuse with 500 and plain words, never silent 303."""

    def test_readonly_notebook_returns_500_in_plain_words(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        notes = Path(tmp.name) / "demo-notebook.json"
        notes.write_text("[]", encoding="utf-8")
        notes.chmod(stat.S_IREAD)
        self.addCleanup(_restore_writable, notes)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        self.addCleanup(_wait_demo_threads_exit)
        client, token = _setup_dashboard_client(self, db_path, state)
        with client:
            resp = client.post("/tools/run-demo", data={"tier": "simple", "token": token})
        _wait_demo_threads_exit()
        self.assertEqual(resp.status_code, 500)
        body = _plain_text(resp.text).lower()
        self.assertTrue(
            any(w in body for w in ("read-only", "readonly", "cannot write", "not writable", "notebook")),
            f"Unexpected message: {body!r}",
        )
        self.assertFalse(demo_module.demo_running())
        self.assertEqual(len(_verdicts(db_path)), 0)

    def test_readonly_db_returns_500_in_plain_words(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db_path = os.path.join(tmp.name, "attempts.db")
        db_module.init_db(db_path).close()
        os.chmod(db_path, stat.S_IREAD)
        self.addCleanup(_restore_writable, db_path)
        state = proxy_module.ProxyState(db_path)
        self.addCleanup(state.conn.close)
        self.addCleanup(_wait_demo_threads_exit)
        client, token = _setup_dashboard_client(self, db_path, state)
        with client:
            resp = client.post("/tools/run-demo", data={"tier": "simple", "token": token})
        _wait_demo_threads_exit()
        self.assertEqual(resp.status_code, 500)
        body = _plain_text(resp.text).lower()
        self.assertTrue(
            any(w in body for w in ("journal", "database", "read-only", "readonly", "cannot write", "not writable")),
            f"Unexpected message: {body!r}",
        )
        self.assertFalse(demo_module.demo_running())
        self.assertEqual(len(_verdicts(db_path)), 0)

    def test_query_only_db_returns_500_in_plain_words(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        self.addCleanup(_wait_demo_threads_exit)
        state.conn.execute("PRAGMA query_only=ON")
        client, token = _setup_dashboard_client(self, db_path, state)
        with client:
            resp = client.post("/tools/run-demo", data={"tier": "simple", "token": token})
        _wait_demo_threads_exit()
        self.assertEqual(resp.status_code, 500)
        body = _plain_text(resp.text).lower()
        self.assertTrue(
            any(w in body for w in ("journal", "database", "read-only", "readonly", "cannot write", "not writable")),
            f"Unexpected message: {body!r}",
        )
        self.assertFalse(demo_module.demo_running())
        self.assertEqual(len(_verdicts(db_path)), 0)

    def test_closed_db_returns_500_in_plain_words(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(_wait_demo_threads_exit)
        state.conn.close()
        client, token = _setup_dashboard_client(self, db_path, state)
        with client:
            resp = client.post("/tools/run-demo", data={"tier": "simple", "token": token})
        _wait_demo_threads_exit()
        self.assertEqual(resp.status_code, 500)
        body = _plain_text(resp.text).lower()
        self.assertTrue(
            any(w in body for w in ("journal", "database", "closed")),
            f"Unexpected message: {body!r}",
        )
        self.assertFalse(demo_module.demo_running())

    def test_notebook_is_directory_returns_500_in_plain_words(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        notes = Path(tmp.name) / "demo-notebook.json"
        notes.mkdir()
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        self.addCleanup(_wait_demo_threads_exit)
        client, token = _setup_dashboard_client(self, db_path, state)
        with client:
            resp = client.post("/tools/run-demo", data={"tier": "simple", "token": token})
        _wait_demo_threads_exit()
        self.assertEqual(resp.status_code, 500)
        body = _plain_text(resp.text).lower()
        self.assertTrue(
            any(w in body for w in ("directory", "folder")),
            f"Unexpected message: {body!r}",
        )
        self.assertFalse(demo_module.demo_running())
        self.assertEqual(len(_verdicts(db_path)), 0)

    def test_folder_is_file_explains_file_not_writable_advice(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        self.addCleanup(_wait_demo_threads_exit)
        notdir = Path(tmp.name) / "notdir"
        notdir.touch()
        client, token = _setup_dashboard_client(self, str(notdir / "attempts.db"), state)
        with client:
            resp = client.post("/tools/run-demo", data={"tier": "simple", "token": token})
        _wait_demo_threads_exit()
        self.assertEqual(resp.status_code, 500)
        body = _plain_text(resp.text)
        self.assertIn("file", body.lower())
        self.assertNotIn("Make the folder writable", body)
        self.assertFalse(demo_module.demo_running())
        self.assertEqual(len(_verdicts(db_path)), 0)

    def test_missing_parent_app_controller_starts_and_responds(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        _save_global_dashboard_state(self)
        missing_parent = Path(tmp.name) / "missing"
        db_path = str(missing_parent / "attempts.db")
        panel_port = _free_port()
        proxy_port = _free_port()
        controller = shell_module.AppController(
            db_path=db_path,
            panel_port=panel_port,
            proxy_port=proxy_port,
            instance_name=f"iris-missing-{panel_port}",
        )
        self.addCleanup(controller.stop)
        started = controller.start()
        self.assertTrue(started, controller.start_error)
        self.assertTrue(missing_parent.is_dir())
        status, _body = _http_call(panel_port)
        self.assertEqual(status, 200)
        with socket.create_connection(("127.0.0.1", proxy_port), timeout=5):
            pass


# ---------------------------------------------------------------------------
# Phase 1b live-surface & reproducing tests (Items 1, 2, 6, 7, live Item 8)
# Tracked inline live probe (R5) — no dependency on ignored build/ directory.
# ---------------------------------------------------------------------------

import gc  # noqa: E402
import shutil  # noqa: E402

_LIVE_PROBE_CASES = (
    "fresh",
    "zero",
    "web",
    "webcrash",
    "crash",
    "double",
    "doublecrash",
    "webreadonly",
    "webrodb",
    "manual",
    "retrycrash",
)


def _process_entries() -> list[tuple[int, int, str]]:
    """Every process as (pid, parent pid, exe name), from Toolhelp.

    Windows only; anywhere else there is no WebView2 tree to reap
    and the answer is empty. Stdlib ctypes only: the probe must
    not grow a dependency to clean up after itself.
    """
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes

    class _Entry(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.POINTER(wintypes.ULONG)),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    snapshot = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)
    if snapshot == -1:
        return []
    entries = []
    try:
        entry = _Entry()
        entry.dwSize = ctypes.sizeof(_Entry)
        if kernel32.Process32FirstW(snapshot, ctypes.byref(entry)):
            while True:
                entries.append((entry.th32ProcessID, entry.th32ParentProcessID, entry.szExeFile))
                if not kernel32.Process32NextW(snapshot, ctypes.byref(entry)):
                    break
    finally:
        kernel32.CloseHandle(snapshot)
    return entries


def _webview_descendants(entries, root_pid: int) -> list[int]:
    """Pids of the WebView2 processes in the tree under root_pid.

    Pure over the (pid, parent pid, exe name) entries, so the
    picking is testable without a live process table. Only the
    given root's own subtree counts: another instance's WebView2,
    under another root, is never named here.
    """
    children: dict[int, list[int]] = {}
    names: dict[int, str] = {}
    for pid, ppid, name in entries:
        children.setdefault(ppid, []).append(pid)
        names[pid] = name
    found: list[int] = []
    seen: set[int] = set()
    stack = list(children.get(root_pid, []))
    while stack:
        pid = stack.pop()
        if pid in seen:
            continue
        seen.add(pid)
        if names.get(pid, "").lower() == "msedgewebview2.exe":
            found.append(pid)
        stack.extend(children.get(pid, []))
    return found


def _probe_webview_pids() -> list[int]:
    """This probe process's own WebView2 descendants, if any."""
    if sys.platform != "win32":
        return []
    return _webview_descendants(_process_entries(), os.getpid())


def _pids_alive(pids: list[int]) -> list[int]:
    """The subset of pids still present in the process table."""
    if not pids:
        return []
    present = {pid for pid, _ppid, _name in _process_entries()}
    return [pid for pid in pids if pid in present]


def _wait_for_pids_exit(pids: list[int], timeout: float) -> list[int]:
    """Wait until every pid is gone; return those still alive."""
    deadline = time.monotonic() + timeout
    alive = _pids_alive(pids)
    while alive and time.monotonic() < deadline:
        time.sleep(0.1)
        alive = _pids_alive(pids)
    return alive


def _terminate_pids(pids: list[int]) -> None:
    """End the named processes. Best effort; the caller re-checks."""
    for pid in pids:
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=10)
        except Exception:
            pass


def _kill_process_tree(pid: int) -> None:
    """Kill a process and its whole tree.

    The parent side of a probe timeout: ending only the probe
    child would orphan its WebView2 tree on the desktop.
    taskkill /T takes the tree with the root.
    """
    if sys.platform == "win32":
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=15)
        except Exception:
            pass
    else:
        try:
            os.kill(pid, 9)
        except OSError:
            pass


def _reap_probe_webviews(timeout: float = 5.0) -> list[int]:
    """Wait out this probe's WebView2 processes; end the stragglers.

    Returns the pids that had to be terminated. Closing the Qt
    window does not end the WebView2 browser process: it is a
    child process of the probe and can outlive the window, the
    case, and the temp dir under it. Nothing may delete the data
    folder while it lives, so teardown waits for it here.
    """
    pids = _probe_webview_pids()
    if not pids:
        return []
    alive = _wait_for_pids_exit(pids, timeout)
    if alive:
        _terminate_pids(alive)
        _wait_for_pids_exit(alive, 2.0)
    return alive


def _cleanup_probe_dir(path: str, retries: int = 8, find_holders=None) -> bool:
    """Remove a probe temp dir. True when it is gone, False when it is not.

    WebView2 holds its data folder under this dir, so while its
    processes live the removal cannot finish. The first pass
    retries briefly while locks release. When the dir still
    stands, the holder processes (this probe's own WebView2
    descendants, unless a finder is given) are terminated and
    removal is tried again. A surviving dir is a result the
    caller surfaces, never a silent leftover.
    """
    for _ in range(retries):
        shutil.rmtree(path, ignore_errors=True)
        if not os.path.exists(path):
            return True
        time.sleep(0.15)
    if find_holders is None:
        find_holders = lambda _path: _probe_webview_pids()
    holders = find_holders(path)
    if holders:
        _terminate_pids(holders)
        _wait_for_pids_exit(holders, 2.0)
        for _ in range(retries):
            shutil.rmtree(path, ignore_errors=True)
            if not os.path.exists(path):
                return True
            time.sleep(0.15)
    return not os.path.exists(path)


_DEFAULT_LIVE_PROBE_CLAIM_INTERVAL_SECONDS = 2.0
_MACOS_LIVE_PROBE_CLAIM_INTERVAL_SECONDS = 5.0


def _live_probe_claim_interval_seconds(platform: str | None = None) -> float:
    """Return the claim interval for live probes on the target platform."""
    target = sys.platform if platform is None else platform
    if target == "darwin":
        return _MACOS_LIVE_PROBE_CLAIM_INTERVAL_SECONDS
    return _DEFAULT_LIVE_PROBE_CLAIM_INTERVAL_SECONDS


def _run_live_probe_case(case: str, temp_dir: str, claim_interval_seconds: float | None = None) -> dict:
    """Execute one off-desktop QWebView/WebView2 live probe case."""
    from PySide6.QtWidgets import QApplication

    import db as storage

    interval = _live_probe_claim_interval_seconds() if claim_interval_seconds is None else float(claim_interval_seconds)
    start = time.monotonic()
    db_path = Path(temp_dir) / "attempts.db"
    notes = db_path.with_name("demo-notebook.json")
    os.environ["WEBVIEW2_USER_DATA_FOLDER"] = os.path.join(temp_dir, "webview")

    http_events: list[dict] = []
    timeline: list[dict] = []

    def elapsed() -> float:
        return round(time.monotonic() - start, 3)

    def note(event: str, detail=None) -> None:
        entry = {"t": elapsed(), "event": event}
        if detail is not None:
            entry["detail"] = detail
        timeline.append(entry)
        print(f"[{entry['t']:6.3f}s] {case} {event}: {detail if detail is not None else ''}", flush=True)

    @dashboard_module.app.middleware("http")
    async def _record_http(request, call_next):
        response = await call_next(request)
        evt = {
            "t": elapsed(),
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
        }
        http_events.append(evt)
        note("HTTP", f"{evt['method']} {evt['path']} -> {evt['status_code']}")
        return response

    def read_claims() -> list[dict]:
        if not db_path.exists():
            return []
        try:
            if db_path.stat().st_size == 0:
                return []
        except OSError:
            return []
        uri = f"file:{db_path.as_posix()}?mode=ro"
        try:
            with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=1.0)) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute("SELECT trace_id, verdict, found FROM claims ORDER BY id").fetchall()
                return [{"trace_id": r["trace_id"], "verdict": r["verdict"], "found": r["found"]} for r in rows]
        except sqlite3.Error:
            return []

    def read_attempt_reasons() -> list[dict]:
        if not db_path.exists():
            return []
        uri = f"file:{db_path.as_posix()}?mode=ro"
        try:
            with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=1.0)) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute("SELECT trace_id, status, reason FROM attempts ORDER BY id").fetchall()
                return [{"trace_id": r["trace_id"], "status": r["status"], "reason": r["reason"]} for r in rows]
        except sqlite3.Error:
            return []

    def iris_demo_threads_alive() -> bool:
        return any(t.name == "iris-demo" and t.is_alive() for t in threading.enumerate())

    def summarize_runs(window) -> list[dict]:
        out = []
        for run in window._runs_now():
            rows = run.get("rows") or []
            out.append(
                {
                    "trace_id": run["trace_id"],
                    "prefix": run["trace_id"][:8],
                    "state": run.get("state"),
                    "state_word": run.get("state_word"),
                    "verdict": run.get("verdict"),
                    "last_reason": rows[-1].get("reason") if rows else None,
                }
            )
        return out

    app = QApplication.instance() or QApplication([])

    def pump(seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(0.01)

    def wait_until(predicate, timeout: float, label: str, required: bool = True) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate():
                return True
            app.processEvents()
            time.sleep(0.02)
        if required:
            raise TimeoutError(f"Timed out after {timeout:.1f}s waiting for {label} (case={case})")
        return False

    def js(window, code: str, timeout: float = 3.0):
        holder: list = []

        def _cb(*args):
            holder.append(args[0] if args else None)

        try:
            window.view.runJavaScript(code, _cb)
        except Exception as exc:
            return f"__JS_ERROR__:{exc!r}"
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if holder:
                return holder[0]
            app.processEvents()
            time.sleep(0.01)
        return "__JS_TIMEOUT__"

    def snap(window, label: str) -> dict:
        body_text = js(window, "document.body ? document.body.innerText : ''")
        if not isinstance(body_text, str):
            body_text = "" if body_text is None else str(body_text)
        claim_rows_raw = js(
            window,
            "JSON.stringify(Array.from(document.querySelectorAll('table tbody tr')).map("
            "function(tr){ return Array.from(tr.querySelectorAll('td')).map("
            "function(td){ return (td.innerText || td.textContent || '').trim(); }); }))",
        )
        claim_rows: list[list[str]] = []
        if isinstance(claim_rows_raw, str):
            try:
                parsed_rows = json.loads(claim_rows_raw)
                if isinstance(parsed_rows, list):
                    claim_rows = [[str(cell) for cell in row] for row in parsed_rows if isinstance(row, list)]
            except (json.JSONDecodeError, ValueError):
                claim_rows = []
        claims = read_claims()
        worker_err = getattr(window._demo_worker, "error", None)
        data = {
            "label": label,
            "t": elapsed(),
            "url": window.view.url().toString(),
            "status_text": window._status_text.text(),
            "status_visible": window._status_text.isVisible(),
            "verify_enabled": window.verify_button.isEnabled(),
            "worker_running": window._demo_worker.is_running(),
            "worker_error": repr(worker_err) if worker_err is not None else None,
            "demo_running_lock": demo_module.demo_running(),
            "claims": claims,
            "verdicts": [c["verdict"] for c in claims],
            "body_text": body_text,
            "claim_rows": claim_rows,
        }
        note(
            f"SNAP:{label}",
            {
                "url": data["url"],
                "status_text": data["status_text"],
                "verdicts": data["verdicts"],
                "worker_running": data["worker_running"],
                "worker_error": data["worker_error"],
                "lock": data["demo_running_lock"],
                "verify_enabled": data["verify_enabled"],
                "body_excerpt": body_text.replace("\n", " | ")[:240],
            },
        )
        return data

    def extract_trace_id(url_text: str) -> str | None:
        parsed = shell_module._run_from_url(url_text)
        if parsed:
            return parsed
        match = re.search(r"/runs/([0-9a-fA-F-]+)", url_text)
        return match.group(1) if match else None

    if case == "zero":
        db_path.touch()
    if case == "webrodb":
        storage.init_db(str(db_path)).close()
        db_path.chmod(stat.S_IREAD)
    if "readonly" in case:
        notes.write_text("[]", encoding="utf-8")
        notes.chmod(stat.S_IREAD)

    panel_port = _free_port()
    proxy_port = _free_port()
    controller = shell_module.AppController(
        db_path=str(db_path),
        proxy_port=proxy_port,
        panel_port=panel_port,
        instance_name=f"iris-probe-{case}-{panel_port}",
    )
    if not controller.start():
        raise RuntimeError(f"AppController failed to start: {controller.start_error}")

    window = shell_module.IrisWindow(controller)
    window.move(-30000, -30000)
    window.show()

    result: dict = {
        "case": case,
        "qt_qpa_platform": os.environ.get("QT_QPA_PLATFORM"),
        "claim_interval_seconds": interval,
        "panel_port": panel_port,
        "http_events": http_events,
        "timeline": timeline,
    }

    orig_run_demo = demo_module.run_demo
    orig_start_demo_async = demo_module.start_demo_async

    def _run_demo_with_interval(state, notebook_path: str, interval_seconds: float = interval) -> str:
        return orig_run_demo(state, notebook_path, interval_seconds=interval)

    def _start_demo_async_with_interval(state, notebook_path: str, interval_seconds: float = interval):
        return orig_start_demo_async(state, notebook_path, interval_seconds=interval)

    demo_module.run_demo = _run_demo_with_interval
    demo_module.start_demo_async = _start_demo_async_with_interval

    try:
        wait_until(lambda: window._demo_button.isVisible(), timeout=12.0, label="demo button visible")
        # Warm up WebView2 before clicking so cold-start does not swallow the claim-1 live window.
        wait_until(
            lambda: js(window, "document.readyState") == "complete",
            timeout=8.0,
            label="initial WebView2 readyState complete",
            required=False,
        )
        pump(0.4)
        result["welcome"] = {
            "demo_button_visible": window._demo_button.isVisible(),
            "demo_button_text": window._demo_button.text(),
            "view_title": window.view.title(),
        }
        note("WELCOME", result["welcome"])

        if case.startswith("web"):
            window._skip_link.click()
            wait_until(
                lambda: (
                    js(window, "document.querySelector('form[action=\"/tools/run-demo\"] button') ? 'present' : 'absent'")
                    == "present"
                ),
                timeout=12.0,
                label="web run-demo button in DOM",
            )
            result["before_click"] = snap(window, "before_click")
            click_res = js(
                window,
                "var b = document.querySelector('form[action=\"/tools/run-demo\"] button'); "
                "if (b) { b.click(); 'clicked'; } else { 'missing'; }",
            )
            note("WEB_CLICK", click_res)
            if click_res != "clicked":
                raise RuntimeError(f"Failed to click web run-demo button: {click_res!r}")
            wait_until(
                lambda: any(e["method"] == "POST" and e["path"] == "/tools/run-demo" for e in http_events),
                timeout=12.0,
                label="POST /tools/run-demo",
            )
            pump(0.15)
        else:
            window._demo_button.click()
            note("NATIVE_CLICK", "clicked")

        is_refusal_case = case in ("webreadonly", "webrodb")
        if not is_refusal_case:
            wait_until(lambda: len(read_claims()) >= 1, timeout=15.0, label="first claim recorded")
            wait_until(
                lambda: "groceries" in str(js(window, "document.body ? document.body.innerText : ''") or ""),
                timeout=4.0,
                label="first claim painted live",
                required=False,
            )
            result["during_claim_1"] = snap(window, "during_claim_1")
            result["during_run"] = result["during_claim_1"]

            if "double" in case:
                window.menuBar().actions()[0].menu().actions()[0].trigger()
                status_after_menu = window._status_text.text()
                result["status_after_menu"] = status_after_menu
                note("AFTER_DOUBLE_MENU", status_after_menu)
                result["after_double_menu"] = snap(window, "after_double_menu")

            if "crash" in case:
                wait_until(
                    lambda: len(read_claims()) >= 1 and notes.exists(),
                    timeout=10.0,
                    label="claim 1 and notebook before chmod",
                )
                notes.chmod(stat.S_IREAD)
                result["made_readonly_t"] = elapsed()
                note("MADE_READONLY", str(notes))

            wait_until(lambda: len(read_claims()) >= 2, timeout=10.0, label="second claim recorded")
            wait_until(
                lambda: "weather service" in str(js(window, "document.body ? document.body.innerText : ''") or ""),
                timeout=4.0,
                label="second claim painted live",
                required=False,
            )
            result["during_claim_2"] = snap(window, "during_claim_2")

        wait_until(
            lambda: (
                (not demo_module.demo_running()) and (not window._demo_worker.is_running()) and (not iris_demo_threads_alive())
            ),
            timeout=20.0,
            label="demo worker completion",
        )
        pump(1.2)

        result["pre_reload"] = snap(window, "pre_reload")
        result["pre_reload_runs"] = summarize_runs(window)
        result["post_run_demo_statuses"] = [
            e["status_code"] for e in http_events if e["method"] == "POST" and e["path"] == "/tools/run-demo"
        ]

        if case == "retrycrash":
            result["pre_reload_after_crash"] = result["pre_reload"]
            result["crash_runs"] = result["pre_reload_runs"]

        window.view.reload()
        pump(1.0)
        wait_until(
            lambda: js(window, "document.readyState") == "complete",
            timeout=8.0,
            label="post-reload readyState complete",
            required=False,
        )
        pump(0.3)
        result["post_reload"] = snap(window, "post_reload")

        if case == "manual":
            verify_enabled_before = window.verify_button.isEnabled()
            result["verify_enabled_before"] = verify_enabled_before
            window._ask_words = lambda: demo_module.DEMO_READ_BACK
            trace_id = extract_trace_id(window.view.url().toString())
            result["manual_trace_id"] = trace_id

            if verify_enabled_before:
                window.verify_button.click()
                pump(0.45)
                result["status_after_button_click"] = window._status_text.text()
                result["after_button_click"] = snap(window, "after_button_click")

            if trace_id:
                window._on_verify_for(trace_id)
                pump(0.45)

            result["status_after_verify"] = window._status_text.text()
            result["claims_after_verify"] = read_claims()
            result["journal_reasons_after_verify"] = read_attempt_reasons()
            result["runs_after_verify"] = summarize_runs(window)
            result["after_verify"] = snap(window, "after_verify")

        if case == "retrycrash":
            old_trace_ids = {c["trace_id"] for c in read_claims()}
            result["old_trace_ids"] = sorted(old_trace_ids)
            _restore_writable(notes)
            window.menuBar().actions()[0].menu().actions()[0].trigger()
            note("RETRY_MENU_TRIGGERED", "Iris > Run the demo")

            wait_until(
                lambda: (
                    window._demo_worker.is_running()
                    or demo_module.demo_running()
                    or bool({c["trace_id"] for c in read_claims()} - old_trace_ids)
                ),
                timeout=10.0,
                label="retry worker start",
            )
            wait_until(
                lambda: (
                    (not demo_module.demo_running())
                    and (not window._demo_worker.is_running())
                    and (not iris_demo_threads_alive())
                ),
                timeout=20.0,
                label="retry worker completion",
            )
            pump(1.2)
            result["pre_reload_after_retry"] = snap(window, "pre_reload_after_retry")
            result["retry_runs"] = summarize_runs(window)
            all_new_ids = sorted({c["trace_id"] for c in read_claims()} - old_trace_ids)
            result["new_trace_ids"] = all_new_ids

        return result
    finally:
        demo_module.run_demo = orig_run_demo
        demo_module.start_demo_async = orig_start_demo_async
        _restore_writable(notes)
        _restore_writable(db_path)
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        try:
            window.close()
        except Exception as exc:
            note("TEARDOWN_WINDOW_ERR", repr(exc))
        try:
            controller.stop()
        except Exception as exc:
            note("TEARDOWN_CTRL_ERR", repr(exc))
        wait_until(lambda: not iris_demo_threads_alive(), timeout=5.0, label="iris-demo exit", required=False)
        pump(0.4)
        gc.collect()
        pump(0.2)


def _live_probe_main(argv: list[str]) -> int:
    claim_interval: float | None = None
    positional: list[str] = []
    idx = 0
    while idx < len(argv):
        if argv[idx] == "--claim-interval":
            if idx + 1 >= len(argv):
                print("Missing value for --claim-interval", file=sys.stderr)
                return 2
            claim_interval = float(argv[idx + 1])
            idx += 2
            continue
        positional.append(argv[idx])
        idx += 1
    if len(positional) < 1 or positional[0] not in _LIVE_PROBE_CASES:
        print(f"Usage: {__file__} --live-probe <{'|'.join(_LIVE_PROBE_CASES)}> [temp_dir]", file=sys.stderr)
        return 2
    case = positional[0]
    if len(positional) >= 2:
        if claim_interval is None:
            payload = _run_live_probe_case(case, positional[1])
        else:
            payload = _run_live_probe_case(case, positional[1], claim_interval_seconds=claim_interval)
        gc.collect()
        print("PROBE_JSON:" + json.dumps(payload, ensure_ascii=False), flush=True)
        return 0
    td = tempfile.mkdtemp(prefix=f"iris-live-{case}-")
    removed = True
    try:
        if claim_interval is None:
            payload = _run_live_probe_case(case, td)
        else:
            payload = _run_live_probe_case(case, td, claim_interval_seconds=claim_interval)
        gc.collect()
    finally:
        _reap_probe_webviews()
        removed = _cleanup_probe_dir(td)
    print("PROBE_JSON:" + json.dumps(payload, ensure_ascii=False), flush=True)
    if not removed:
        print(f"PROBE_WARNING: probe temp dir survived cleanup: {td}", file=sys.stderr, flush=True)
        return 3
    return 0


def _live_probe_timeout_seconds(case: str, base_timeout: float, claim_interval_seconds: float) -> float:
    """Account strictly for deliberate claim-interval sleep added above the 2.0s baseline."""
    sleep_count = 4 if case == "retrycrash" else 2
    extra_sleep = sleep_count * max(0.0, claim_interval_seconds - _DEFAULT_LIVE_PROBE_CLAIM_INTERVAL_SECONDS)
    return base_timeout + extra_sleep


def _run_live_probe(case: str, timeout: float = 65.0, claim_interval_seconds: float | None = None) -> dict:
    """Run one off-desktop live QWebView/WebView2 probe in a clean child process."""
    interval = _live_probe_claim_interval_seconds() if claim_interval_seconds is None else float(claim_interval_seconds)
    effective_timeout = _live_probe_timeout_seconds(case, timeout, interval)
    env = os.environ.copy()
    env.pop("QT_QPA_PLATFORM", None)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for key in ("NO_PROXY", "no_proxy"):
        seen = [p.strip() for p in env.get(key, "").split(",") if p.strip()]
        for host in ("127.0.0.1", "localhost"):
            if host not in seen:
                seen.append(host)
        env[key] = ",".join(seen)
    repo_root = str(Path(__file__).resolve().parent.parent)
    proc = subprocess.Popen(
        [
            sys.executable,
            "-u",
            str(Path(__file__).resolve()),
            "--live-probe",
            case,
            "--claim-interval",
            str(interval),
        ],
        cwd=repo_root,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    try:
        stdout, stderr = proc.communicate(timeout=effective_timeout)
    except subprocess.TimeoutExpired:
        _kill_process_tree(proc.pid)
        proc.communicate()
        raise AssertionError(
            f"live probe {case!r} timed out after {effective_timeout:.0f}s; its whole process tree was killed"
        )
    if proc.returncode != 0:
        raise AssertionError(
            f"live probe {case!r} exited {proc.returncode}\n--- STDERR ---\n{stderr[-2500:]}\n--- STDOUT ---\n{stdout[-2500:]}"
        )
    for line in reversed(stdout.splitlines()):
        if line.startswith("PROBE_JSON:"):
            return json.loads(line[len("PROBE_JSON:") :])
    raise AssertionError(
        f"live probe {case!r} produced no PROBE_JSON line\n--- STDERR ---\n{stderr[-2500:]}\n--- STDOUT ---\n{stdout[-2500:]}"
    )


def _trace_ids_in_db(db_path: str) -> list[str]:
    p = Path(db_path)
    try:
        if not p.exists() or p.stat().st_size == 0:
            return []
    except OSError:
        return []
    with contextlib.closing(sqlite3.connect(_sqlite_ro_uri(db_path), uri=True, timeout=1.0)) as conn:
        return [r[0] for r in conn.execute("SELECT DISTINCT trace_id FROM claims ORDER BY rowid").fetchall()]


def _index_row_text(html_body: str, trace_id: str) -> str:
    match = re.search(rf"<tr>(?:(?!</tr>).)*?/runs/{re.escape(trace_id)}(?:(?!</tr>).)*?</tr>", html_body, re.DOTALL)
    if match is None:
        raise AssertionError(f"Could not find index table row for trace_id {trace_id}")
    return " ".join(_html.unescape(re.sub(r"<[^>]*>", " ", match.group(0))).split())


_VERDICT_CELL_TEXT = {
    "Correct": "✓ Correct",
    "Incorrect": "✕ Incorrect",
    "Unverified": "? Unverified",
}


def _extract_body_claim_rows(body_text: str) -> list[tuple[str, str, str]]:
    """Extract painted (claim, verdict, found) rows from WebView2 innerText."""
    lines = body_text.splitlines()
    header = "The agent said\tVerdict\tWhat Iris found"
    try:
        start = lines.index(header) + 1
    except ValueError:
        return []
    rows: list[tuple[str, str, str]] = []
    for line in lines[start:]:
        if not line.strip():
            break
        parts = line.split("\t")
        if len(parts) != 3:
            break
        rows.append((parts[0].strip(), parts[1].strip(), parts[2].strip()))
    return rows


def _assert_active_native_status(test_case: unittest.TestCase, sample: dict, case: str, stage: str) -> None:
    """Assert the native status bar matches the active journal state."""
    test_case.assertTrue(
        sample.get("status_visible"),
        f"[{case}] {stage} native status is not visible: {sample!r}",
    )
    status = sample.get("status_text", "")
    test_case.assertNotIn(
        "No Runs are running",
        status,
        f"[{case}] {stage} native status contradicts active Run: {status!r}",
    )
    expected = (
        "The demo is already running." if (stage == "during_claim_2" and "double" in case) else "Watching. 1 Run is running."
    )
    test_case.assertEqual(
        status,
        expected,
        f"[{case}] {stage} native status mismatch: got {status!r}, expected {expected!r}",
    )


def _assert_painted_claim_cells(
    test_case: unittest.TestCase,
    sample: dict,
    expected_rows: list[tuple[str, str]],
    case: str,
    stage: str,
) -> None:
    """Assert each painted claim table row and verdict cell matches its expected journal row."""
    body_rows = _extract_body_claim_rows(sample["body_text"])
    test_case.assertEqual(
        len(body_rows),
        len(expected_rows),
        f"[{case}] {stage} painted body row count mismatch: {body_rows!r}",
    )
    for idx, (claim_substr, expected_verdict) in enumerate(expected_rows):
        expected_cell = _VERDICT_CELL_TEXT[expected_verdict]
        test_case.assertIn(
            claim_substr,
            body_rows[idx][0],
            f"[{case}] {stage} body row {idx} claim mismatch: {body_rows[idx]!r}",
        )
        test_case.assertEqual(
            body_rows[idx][1],
            expected_cell,
            f"[{case}] {stage} body row {idx} verdict cell mismatch: {body_rows[idx]!r}",
        )
    test_case.assertIn("claim_rows", sample, f"[{case}] {stage} missing DOM claim_rows: {sample!r}")
    dom_rows = sample["claim_rows"]
    test_case.assertIsInstance(dom_rows, list, f"[{case}] {stage} DOM claim_rows not a list: {dom_rows!r}")
    test_case.assertEqual(
        len(dom_rows),
        len(expected_rows),
        f"[{case}] {stage} DOM row count mismatch: {dom_rows!r}",
    )
    for idx, (_claim_substr, expected_verdict) in enumerate(expected_rows):
        expected_cell = _VERDICT_CELL_TEXT[expected_verdict]
        test_case.assertEqual(
            len(dom_rows[idx]),
            3,
            f"[{case}] {stage} DOM row {idx} column count mismatch: {dom_rows[idx]!r}",
        )
        test_case.assertEqual(
            dom_rows[idx][1],
            expected_cell,
            f"[{case}] {stage} DOM row {idx} verdict cell mismatch: {dom_rows[idx]!r}",
        )
        test_case.assertEqual(
            tuple(dom_rows[idx]),
            body_rows[idx],
            f"[{case}] {stage} DOM row {idx} disagrees with body text: dom={dom_rows[idx]!r}, body={body_rows[idx]!r}",
        )


def _assert_during_run_painted(test_case: unittest.TestCase, data: dict, case: str) -> None:
    """R6: assert painted claim-1 and claim-2 rows, summaries, status, and footer timing while active."""
    c1 = data["during_claim_1"]
    test_case.assertTrue(
        c1["worker_running"] or c1["demo_running_lock"], f"[{case}] claim 1 not captured while active: {c1!r}"
    )
    test_case.assertEqual(c1["verdicts"], ["Correct"], f"[{case}] claim 1 journal mismatch: {c1['verdicts']!r}")
    _assert_active_native_status(test_case, c1, case, "during_claim_1")
    _assert_painted_claim_cells(test_case, c1, [("groceries", "Correct")], case, "during_claim_1")
    body1 = c1["body_text"]
    test_case.assertIn("Running", body1, f"[{case}] claim 1 missing Running: {body1!r}")
    test_case.assertIn(
        "The agent is working. Every claim so far is Correct.",
        body1,
        f"[{case}] claim 1 summary mismatch: {body1!r}",
    )
    test_case.assertIn("groceries", body1, f"[{case}] claim 1 row missing: {body1!r}")
    test_case.assertIn("Correct", body1, f"[{case}] claim 1 verdict missing: {body1!r}")
    test_case.assertNotIn("weather service", body1, f"[{case}] claim 1 sample already shows claim 2: {body1!r}")
    test_case.assertNotIn("That was the demo", body1, f"[{case}] premature footer during claim 1: {body1!r}")

    c2 = data["during_claim_2"]
    test_case.assertTrue(
        c2["worker_running"] or c2["demo_running_lock"], f"[{case}] claim 2 not captured while active: {c2!r}"
    )
    test_case.assertEqual(c2["verdicts"], ["Correct", "Unverified"], f"[{case}] claim 2 journal mismatch: {c2['verdicts']!r}")
    _assert_active_native_status(test_case, c2, case, "during_claim_2")
    _assert_painted_claim_cells(
        test_case, c2, [("groceries", "Correct"), ("weather service", "Unverified")], case, "during_claim_2"
    )
    body2 = c2["body_text"]
    test_case.assertIn("Running", body2, f"[{case}] claim 2 missing Running: {body2!r}")
    test_case.assertIn(
        "The agent is working. Iris could not check every claim.",
        body2,
        f"[{case}] claim 2 summary mismatch: {body2!r}",
    )
    test_case.assertIn("groceries", body2, f"[{case}] claim 2 missing claim 1 row: {body2!r}")
    test_case.assertIn("weather service", body2, f"[{case}] claim 2 row missing: {body2!r}")
    test_case.assertIn("Unverified", body2, f"[{case}] claim 2 verdict missing: {body2!r}")
    test_case.assertNotIn("3 notes", body2, f"[{case}] claim 2 sample already shows claim 3: {body2!r}")
    test_case.assertNotIn("That was the demo", body2, f"[{case}] premature footer during claim 2: {body2!r}")


class LiveWindowTruthfulnessTest(unittest.TestCase):
    """Item 1: live QWebView must reflect all 3 claims and Stopped without reload."""

    def _assert_completed_demo_live(self, case: str) -> None:
        data = _run_live_probe(case)
        _assert_during_run_painted(self, data, case)
        pre = data["pre_reload"]
        body = pre["body_text"]
        status = pre["status_text"]

        for expected in (
            "groceries",
            "weather service",
            "3 notes",
            "Correct",
            "Unverified",
            "Incorrect",
            "Stopped",
            "Iris stopped this Run. A claim was Incorrect.",
            "That was the demo",
        ):
            self.assertIn(expected, body, f"[{case}] pre-reload body missing {expected!r}: {body!r}")
        self.assertNotIn("Every claim so far is Correct.", body, f"[{case}] pre-reload body stayed stale: {body!r}")
        self.assertNotIn("Running", body, f"[{case}] pre-reload body still says Running: {body!r}")
        self.assertNotIn("1 Run is running.", status, f"[{case}] pre-reload status still says running: {status!r}")

    def test_live_window_fresh_run_shows_all_three_claims_and_stopped_without_reload(self):
        self._assert_completed_demo_live("fresh")

    def test_live_window_zero_byte_db_shows_all_three_claims_and_stopped_without_reload(self):
        self._assert_completed_demo_live("zero")

    def test_live_window_web_button_shows_all_three_claims_and_stopped_without_reload(self):
        self._assert_completed_demo_live("web")


class LiveGateHardeningTest(unittest.TestCase):
    """S2: live gate must reject contradictory native status and wrong first verdict cell."""

    def _sample_during_run_payload(self, case: str = "fresh") -> dict:
        row1 = [
            'I saved a note called "groceries".',
            "✓ Correct",
            'Iris looked in the demo notebook. The note "groceries" is there.',
        ]
        row2 = [
            "I checked the weather service.",
            "? Unverified",
            "That service is on another computer. Iris only looks at this computer, so it could not check.",
        ]
        header = "The agent said\tVerdict\tWhat Iris found"
        body1 = "\n".join(
            [
                "Run deadbeef · Demo",
                "",
                "Running",
                "",
                "Started 05:43",
                "",
                "The agent is working. Every claim so far is Correct.",
                "",
                "What the agent said",
                header,
                "\t".join(row1),
                "",
                "To check or pause this Run, use the buttons at the top.",
                "",
                "Back to runs",
            ]
        )
        body2 = "\n".join(
            [
                "Run deadbeef · Demo",
                "",
                "Running",
                "",
                "Started 05:43",
                "",
                "The agent is working. Iris could not check every claim.",
                "",
                "What the agent said",
                header,
                "\t".join(row1),
                "\t".join(row2),
                "",
                "To check or pause this Run, use the buttons at the top.",
                "",
                "Back to runs",
            ]
        )
        status2 = "The demo is already running." if "double" in case else "Watching. 1 Run is running."
        return {
            "during_claim_1": {
                "worker_running": True,
                "demo_running_lock": True,
                "status_text": "Watching. 1 Run is running.",
                "status_visible": True,
                "verdicts": ["Correct"],
                "claims": [{"verdict": "Correct", "found": row1[2]}],
                "body_text": body1,
                "claim_rows": [list(row1)],
            },
            "during_claim_2": {
                "worker_running": True,
                "demo_running_lock": True,
                "status_text": status2,
                "status_visible": True,
                "verdicts": ["Correct", "Unverified"],
                "claims": [
                    {"verdict": "Correct", "found": row1[2]},
                    {"verdict": "Unverified", "found": row2[2]},
                ],
                "body_text": body2,
                "claim_rows": [list(row1), list(row2)],
            },
        }

    def test_live_gate_rejects_contradictory_native_status_during_active_claims(self):
        payload = self._sample_during_run_payload("fresh")
        _assert_during_run_painted(self, payload, "fresh")
        payload_double = self._sample_during_run_payload("double")
        _assert_during_run_painted(self, payload_double, "double")

        mutated_c1 = json.loads(json.dumps(payload))
        mutated_c1["during_claim_1"]["status_text"] = "Watching. No Runs are running."
        with self.assertRaises(AssertionError):
            _assert_during_run_painted(self, mutated_c1, "fresh")

        mutated_c2 = json.loads(json.dumps(payload))
        mutated_c2["during_claim_2"]["status_text"] = "Watching. No Runs are running."
        with self.assertRaises(AssertionError):
            _assert_during_run_painted(self, mutated_c2, "fresh")

        mutated_double_c2 = json.loads(json.dumps(payload_double))
        mutated_double_c2["during_claim_2"]["status_text"] = "Watching. No Runs are running."
        with self.assertRaises(AssertionError):
            _assert_during_run_painted(self, mutated_double_c2, "double")

        mutated_hidden = json.loads(json.dumps(payload))
        mutated_hidden["during_claim_1"]["status_visible"] = False
        with self.assertRaises(AssertionError):
            _assert_during_run_painted(self, mutated_hidden, "fresh")

    def test_live_gate_rejects_wrong_first_verdict_cell_even_when_summary_contains_correct(self):
        payload = self._sample_during_run_payload("fresh")
        _assert_during_run_painted(self, payload, "fresh")

        mutated_c1_both = json.loads(json.dumps(payload))
        mutated_c1_both["during_claim_1"]["body_text"] = mutated_c1_both["during_claim_1"]["body_text"].replace(
            "✓ Correct", "✕ Incorrect", 1
        )
        mutated_c1_both["during_claim_1"]["claim_rows"][0][1] = "✕ Incorrect"
        with self.assertRaises(AssertionError):
            _assert_during_run_painted(self, mutated_c1_both, "fresh")

        mutated_c2_both = json.loads(json.dumps(payload))
        mutated_c2_both["during_claim_2"]["body_text"] = mutated_c2_both["during_claim_2"]["body_text"].replace(
            "✓ Correct", "✕ Incorrect", 1
        )
        mutated_c2_both["during_claim_2"]["claim_rows"][0][1] = "✕ Incorrect"
        with self.assertRaises(AssertionError):
            _assert_during_run_painted(self, mutated_c2_both, "fresh")

        mutated_c1_body = json.loads(json.dumps(payload))
        mutated_c1_body["during_claim_1"]["body_text"] = mutated_c1_body["during_claim_1"]["body_text"].replace(
            "✓ Correct", "✕ Incorrect", 1
        )
        with self.assertRaises(AssertionError):
            _assert_during_run_painted(self, mutated_c1_body, "fresh")

        mutated_c1_dom = json.loads(json.dumps(payload))
        mutated_c1_dom["during_claim_1"]["claim_rows"][0][1] = "✕ Incorrect"
        with self.assertRaises(AssertionError):
            _assert_during_run_painted(self, mutated_c1_dom, "fresh")


class LiveFailureSurfacingTest(unittest.TestCase):
    """Item 2: failures after pre-flight must surface on live view and status bar."""

    def _assert_crash_surfaced(self, case: str) -> None:
        data = _run_live_probe(case)
        _assert_during_run_painted(self, data, case)
        pre = data["pre_reload"]
        body = pre["body_text"]
        body_lower = body.lower()
        status = pre["status_text"]
        status_lower = status.lower()

        self.assertNotIn("Every claim so far is Correct.", body, f"[{case}] stale body: {body!r}")
        self.assertNotIn("Running", body, f"[{case}] body still shows Running: {body!r}")
        self.assertNotIn("That was the demo", body, f"[{case}] footer shown after failure: {body!r}")
        self.assertIn("Stopped", body, f"[{case}] body must show Stopped: {body!r}")
        self.assertIn("Only 2 of 3 claims were checked.", body, f"[{case}] notebook fault must say 2 checked: {body!r}")
        self.assertTrue(
            any(tok in body_lower for tok in ("fail", "permission", "denied", "could not")),
            f"[{case}] body missing failure notice: {body!r}",
        )
        self.assertNotIn("1 Run is running.", status, f"[{case}] status still shows running: {status!r}")
        self.assertTrue(
            any(tok in status_lower for tok in ("permission", "denied", "did not run", "fail")),
            f"[{case}] status missing failure notice: {status!r}",
        )

    def test_live_window_web_crash_surfaces_failure_without_reload(self):
        self._assert_crash_surfaced("webcrash")

    def test_live_window_native_crash_surfaces_failure_without_reload(self):
        self._assert_crash_surfaced("crash")

    def test_live_window_double_press_clears_already_running_on_completion(self):
        data = _run_live_probe("double")
        _assert_during_run_painted(self, data, "double")
        pre = data["pre_reload"]
        status = pre["status_text"]
        body = pre["body_text"]

        self.assertNotIn("The demo is already running.", status, f"stale already-running status: {status!r}")
        self.assertIn("Stopped", body, f"body missing Stopped: {body!r}")
        self.assertIn("That was the demo", body, f"completed body missing footer: {body!r}")
        for expected in ("groceries", "weather service", "3 notes"):
            self.assertIn(expected, body, f"body missing {expected!r}: {body!r}")

    def test_live_window_double_press_crash_shows_error_not_already_running(self):
        data = _run_live_probe("doublecrash")
        _assert_during_run_painted(self, data, "doublecrash")
        pre = data["pre_reload"]
        status = pre["status_text"]
        status_lower = status.lower()

        self.assertNotIn("The demo is already running.", status, f"stale already-running status: {status!r}")
        self.assertNotIn("That was the demo", pre["body_text"], f"footer shown after failure: {pre['body_text']!r}")
        self.assertTrue(
            any(tok in status_lower for tok in ("permission", "denied", "did not run")),
            f"status missing crash error: {status!r}",
        )

    def test_mid_claim_insert_failure_stops_run_and_shows_partial_claims(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        self.addCleanup(_wait_demo_threads_exit)
        state.conn.execute(
            "CREATE TRIGGER deny_claim BEFORE INSERT ON claims "
            "WHEN NEW.verdict='Incorrect' "
            "BEGIN SELECT RAISE(ABORT,'claim insertion refused'); END;"
        )
        client, token = _setup_dashboard_client(self, db_path, state)
        with client:
            resp = client.post("/tools/run-demo", data={"tier": "simple", "token": token})
            self.assertEqual(resp.status_code, 303)
            _wait_demo_threads_exit()
            trace_ids = _trace_ids_in_db(db_path)
            self.assertEqual(len(trace_ids), 1)
            detail = client.get(f"/runs/{trace_ids[0]}?tier=simple")
            index_resp = client.get("/?tier=simple")
        self.assertEqual(detail.status_code, 200)
        plain = _plain_text(detail.text)
        plain_lower = plain.lower()
        self.assertIn("Stopped", plain, f"expected Stopped on mid-claim crash: {plain!r}")
        self.assertNotIn("Paused", plain, f"mid-claim crash must not stay Paused: {plain!r}")
        self.assertNotIn("Running", plain, f"mid-claim crash must not stay Running: {plain!r}")
        self.assertNotIn("That was the demo", plain, f"footer shown after mid-claim insert failure: {plain!r}")
        self.assertTrue(
            any(tok in plain_lower for tok in ("fail", "could not", "error", "refused", "incomplete")),
            f"expected failure notice on mid-claim crash: {plain!r}",
        )
        self.assertIn("3 of 3 claims were checked", plain, f"expected 3 checked count: {plain!r}")
        self.assertIn("2 of 3 claims were saved", plain, f"expected 2 saved count: {plain!r}")
        self.assertIn("3 notes", plain, f"expected unsaved third claim row on detail view: {plain!r}")
        self.assertIn("Incorrect", plain, f"expected preserved Incorrect verdict on detail view: {plain!r}")
        self.assertTrue(
            "not saved" in plain_lower or "could not be saved" in plain_lower,
            f"expected lost-row disclosure on detail view: {plain!r}",
        )
        self.assertEqual(index_resp.status_code, 200)
        row_text = _index_row_text(index_resp.text, trace_ids[0])
        self.assertIn("Stopped", row_text, f"run list row not Stopped: {row_text!r}")
        self.assertIn("Incorrect", row_text, f"run list row lost Incorrect outcome: {row_text!r}")
        self.assertNotIn("Unverified", row_text, f"run list row downgraded Incorrect to Unverified: {row_text!r}")
        self.assertNotIn("Running", row_text, f"run list row still Running: {row_text!r}")


class ManualVerifySeparationTest(unittest.TestCase):
    """Item 6: manual Verify must not stamp Correct onto stopped or paused Runs."""

    def test_live_window_stopped_incorrect_demo_cannot_verify_as_correct(self):
        data = _run_live_probe("manual")
        self.assertFalse(
            data["verify_enabled_before"],
            f"Verify button must be disabled on stopped Incorrect demo Run (got enabled, claims={data.get('claims_after_verify')})",
        )
        self.assertNotIn(
            "Correct",
            data["status_after_verify"],
            f"Manual verify must not report Correct on stopped Incorrect demo Run: {data['status_after_verify']!r}",
        )

    def test_paused_run_manual_verify_says_human_approval_not_correct(self):
        class _ApproveSeams:
            def run_demo(self):
                return None

            def pause(self, trace_id):
                return False

            def verify(self, trace_id, read_back):
                return True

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

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        _save_global_dashboard_state(self)
        api_module.DB_PATH = db_path
        dashboard_module.app.state.proxy_state = state

        trace_id = "paused1234567890"
        state.pause_run(trace_id, reason="human pause")

        _app()
        window = shell_module.IrisWindow(_Controller(db_path, state), seams=_ApproveSeams())
        self.addCleanup(window.close)
        window._ask_words = lambda: "human checked this step"
        window._on_verify_for(trace_id)
        sentence = window._status_sentence()
        self.assertNotIn("Correct", sentence, f"Manual approval must not say Correct: {sentence!r}")
        self.assertTrue(
            any(tok in sentence.lower() for tok in ("human", "approval", "approved")),
            f"Expected human approval wording, got: {sentence!r}",
        )


class RetryAfterCrashTest(unittest.TestCase):
    """Item 7: retry after crash marks old Run Stopped and navigates to new Run."""

    def test_live_window_retry_after_crash_shows_old_stopped_and_navigates_to_new_run(self):
        data = _run_live_probe("retrycrash")
        old_ids = set(data["old_trace_ids"])
        new_ids = set(data["new_trace_ids"])
        self.assertEqual(len(old_ids), 1, f"expected 1 crashed Run, got {old_ids!r}")
        self.assertEqual(len(new_ids), 1, f"expected 1 retry Run, got {new_ids!r}")
        old_tid = next(iter(old_ids))
        new_tid = next(iter(new_ids))

        retry_runs = {r["trace_id"]: r for r in data["retry_runs"]}
        self.assertEqual(
            retry_runs[old_tid]["state_word"],
            "Stopped",
            f"old crashed Run stayed {retry_runs[old_tid]!r}",
        )

        after_retry = data["pre_reload_after_retry"]
        self.assertIn(
            new_tid,
            after_retry["url"],
            f"window did not navigate to new retry Run {new_tid}: {after_retry['url']!r}",
        )
        body = after_retry["body_text"]
        for expected in ("Stopped", "groceries", "weather service", "3 notes", "That was the demo"):
            self.assertIn(expected, body, f"retry view missing {expected!r}: {body!r}")

    def test_web_crash_then_retry_marks_old_run_stopped_on_index(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db_path = os.path.join(tmp.name, "attempts.db")
        notes = Path(tmp.name) / "demo-notebook.json"
        self.addCleanup(_restore_writable, notes)
        controller = _start_controller(self, db_path, instance_name=f"iris-retry-{_free_port()}")
        data = _fetch_form_data(controller.panel_port)

        status, _body = _http_call(controller.panel_port, data)
        self.assertEqual(status, 303)
        _wait_until(lambda: len(_verdicts(db_path)) == 1 and notes.exists(), timeout=15)
        notes.chmod(stat.S_IREAD)
        _wait_demo_threads_exit()
        old_ids = _trace_ids_in_db(db_path)
        self.assertEqual(len(old_ids), 1)
        old_tid = old_ids[0]

        _restore_writable(notes)
        retry_status, _retry_body = _http_call(controller.panel_port, data)
        self.assertEqual(retry_status, 303)
        _wait_until(
            lambda: len([c for c in _verdicts(db_path) if c["trace_id"] != old_tid]) == 3,
            timeout=15,
        )
        _wait_demo_threads_exit()
        all_ids = _trace_ids_in_db(db_path)
        new_ids = [tid for tid in all_ids if tid != old_tid]
        self.assertEqual(len(new_ids), 1)
        new_tid = new_ids[0]

        idx_status, idx_html = _http_call(controller.panel_port)
        self.assertEqual(idx_status, 200)
        old_row = _index_row_text(idx_html, old_tid)
        new_row = _index_row_text(idx_html, new_tid)
        self.assertIn("Stopped", old_row, f"old crashed Run row not Stopped: {old_row!r}")
        self.assertNotIn("Running", old_row, f"old crashed Run row still Running: {old_row!r}")
        self.assertIn("Stopped", new_row, f"new retry Run row not Stopped: {new_row!r}")
        self.assertIn("Incorrect", new_row, f"new retry Run row missing Incorrect: {new_row!r}")


class LiveBadStateRefusalTest(unittest.TestCase):
    """Item 8 (live window): read-only notebook/DB must return 500 refusal in WebView."""

    def test_live_window_web_readonly_notebook_shows_refusal(self):
        data = _run_live_probe("webreadonly")
        statuses = data["post_run_demo_statuses"]
        self.assertIn(500, statuses, f"expected 500 for read-only notebook, got {statuses!r}")
        self.assertNotIn(303, statuses, f"read-only notebook must not 303: {statuses!r}")
        body = data["pre_reload"]["body_text"]
        self.assertNotIn("No Runs yet.", body, f"read-only notebook stayed on empty page: {body!r}")
        self.assertTrue(
            any(tok in body.lower() for tok in ("read-only", "writable", "permission", "could not")),
            f"read-only notebook missing plain-words refusal: {body!r}",
        )

    def test_live_window_web_readonly_db_shows_refusal(self):
        data = _run_live_probe("webrodb")
        statuses = data["post_run_demo_statuses"]
        self.assertIn(500, statuses, f"expected 500 for read-only DB, got {statuses!r}")
        self.assertNotIn(303, statuses, f"read-only DB must not 303: {statuses!r}")
        body = data["pre_reload"]["body_text"]
        self.assertNotIn("No Runs yet.", body, f"read-only DB stayed on empty page: {body!r}")
        self.assertTrue(
            any(tok in body.lower() for tok in ("read-only", "writable", "journal", "database", "could not")),
            f"read-only DB missing plain-words refusal: {body!r}",
        )


class ClosedSpecRepairTest(unittest.TestCase):
    """Focused self-checks for closed-spec repairs R1-A, R1-B, and R3."""

    def test_query_only_mid_run_reaches_terminal_stopped_discloses_persistence_failure_and_reconciles(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state, db_path = _fresh_state(tmp)
        self.addCleanup(state.conn.close)
        self.addCleanup(_wait_demo_threads_exit)
        client, token = _setup_dashboard_client(self, db_path, state)
        notebook = os.path.join(tmp.name, "demo-notebook.json")

        from PySide6.QtCore import QUrl

        _app()
        window = shell_module.IrisWindow(_Controller(db_path, state))
        self.addCleanup(window.close)

        demo_module.start_demo_async(state, notebook, interval_seconds=0.3)
        _wait_until(
            lambda: len(_verdicts(db_path)) == 1,
            timeout=15,
            on_timeout=lambda: _collect_timeout_dump(db_paths=[db_path], notebook_path=notebook),
        )
        with db_module._write_lock:
            state.conn.execute("PRAGMA query_only=ON")
        _wait_demo_threads_exit()

        trace_ids = _trace_ids_in_db(db_path)
        self.assertEqual(len(trace_ids), 1)
        tid = trace_ids[0]

        with client:
            detail = client.get(f"/runs/{tid}?tier=simple")
            index_resp = client.get("/?tier=simple")
            reload_detail = client.get(f"/runs/{tid}?tier=simple")

        plain = _plain_text(detail.text)
        self.assertIn("Stopped", plain, f"detail must be terminal Stopped: {plain!r}")
        self.assertNotIn("Running", plain, f"detail must never show Running after exit: {plain!r}")
        self.assertIn("Only 1 of 3 claims were checked", plain, f"expected 1 checked: {plain!r}")
        self.assertIn("could not save", plain.lower(), f"persistence failure not disclosed on detail: {plain!r}")
        self.assertNotIn("That was the demo", plain, f"footer shown on failed run: {plain!r}")

        reload_plain = _plain_text(reload_detail.text)
        self.assertIn("Stopped", reload_plain, f"reloaded detail must remain Stopped: {reload_plain!r}")
        self.assertNotIn("Running", reload_plain, f"reloaded detail regressed to Running: {reload_plain!r}")

        idx_plain = _plain_text(index_resp.text)
        row_text = _index_row_text(index_resp.text, tid)
        self.assertIn("Stopped", row_text, f"list row must be Stopped: {row_text!r}")
        self.assertNotIn("Running", row_text, f"list row must not be Running: {row_text!r}")
        self.assertIn("Unverified", row_text, f"list row must not stay Correct: {row_text!r}")
        self.assertNotIn("Correct", row_text, f"list row must not report Correct on partial failure: {row_text!r}")
        self.assertIn("could not save", idx_plain.lower(), f"persistence failure not disclosed on list: {idx_plain!r}")

        # Native controls must agree with detail view and run list.
        window.view.setUrl(QUrl(f"http://127.0.0.1:8191/runs/{tid}?tier=simple"))
        window._refresh_all()
        self.assertFalse(window.verify_button.isEnabled(), "Verify must be disabled on failed Run")
        self.assertFalse(window.pause_button.isEnabled(), "Pause must be disabled on failed Run")
        self.assertFalse(window._running_now(), "window must not report any Run as running")
        sentence = window._status_sentence()
        self.assertNotIn("1 Run is running.", sentence, f"status still says running: {sentence!r}")
        self.assertTrue(
            "could not save" in sentence.lower() or "did not run" in sentence.lower(),
            f"status missing failure disclosure: {sentence!r}",
        )

        # Once journal becomes writable again, reconcile stored state and retry cleanly.
        with db_module._write_lock:
            state.conn.execute("PRAGMA query_only=OFF")
        with client:
            retry_resp = client.post("/tools/run-demo", data={"tier": "simple", "token": token})
            self.assertEqual(retry_resp.status_code, 303)
            _wait_until(
                lambda: len([c for c in _verdicts(db_path) if c["trace_id"] != tid]) == 3,
                timeout=15,
                on_timeout=lambda: _collect_timeout_dump(db_paths=[db_path], notebook_path=notebook),
            )
            _wait_demo_threads_exit()
            after_idx = client.get("/?tier=simple")

        self.assertEqual(_run_state_for(db_path, tid), "STOPPED", "old trace not reconciled to STOPPED in SQLite")
        old_row_after = _index_row_text(after_idx.text, tid)
        self.assertIn("Stopped", old_row_after)
        self.assertNotIn("Running", old_row_after)
        self.assertNotIn("Running", _plain_text(after_idx.text).replace("Show: All Running Problems", ""))

    def test_abrupt_owner_exit_shows_interrupted_on_reopen_and_live_foreign_owner_stays_running(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        a_db = root / "a.db"
        notes = root / "demo-notebook.json"
        repo_root = str(Path(__file__).resolve().parent.parent)

        child_code = (
            "import os, sys; "
            f"sys.path.insert(0, {repo_root!r}); "
            "from appmode import shell; "
            "c = shell.AppController(db_path=sys.argv[1], panel_port=int(sys.argv[2]), "
            "proxy_port=int(sys.argv[3]), instance_name='iris-exit-test'); "
            "assert c.start(), c.start_error; "
            "print(c.panel_port, flush=True); "
            "line = sys.stdin.readline(); "
            "os._exit(23) if line.strip() == 'exit' else c.stop()\n"
        )
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        for key in ("NO_PROXY", "no_proxy"):
            seen = [p.strip() for p in env.get(key, "").split(",") if p.strip()]
            for host in ("127.0.0.1", "localhost"):
                if host not in seen:
                    seen.append(host)
            env[key] = ",".join(seen)

        wrapped_child_code = _wrap_child_code_with_stack_dump(child_code)
        stack_path = root / "child-exit-owner.stacks"
        child_env = env.copy()
        child_env[_CHILD_STACK_DUMP_ENV] = str(stack_path)
        panel_port = _free_port()
        proxy_port = _free_port()
        proc = subprocess.Popen(
            [sys.executable, "-u", "-c", wrapped_child_code, str(a_db), str(panel_port), str(proxy_port)],
            cwd=repo_root,
            env=child_env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            line = proc.stdout.readline().strip()
            if not line.isdigit():
                diag = _collect_child_stderr([("exit-owner", proc, None)])
                self.fail(f"child failed to start: {line!r}\n{diag}")
            port = int(line)
            data = _fetch_form_data(port)
            status, _body = _http_call(port, data)
            self.assertEqual(status, 303)
            _wait_until(
                lambda: len(_verdicts(str(a_db))) >= 1,
                timeout=15,
                on_timeout=lambda: _collect_timeout_dump(
                    db_paths=[a_db],
                    notebook_path=notes,
                    child_entries=[("exit-owner", proc, None)],
                    stack_entries=[("exit-owner", stack_path)],
                ),
            )
            tid = _trace_ids_in_db(str(a_db))[0]

            # Negative control: while child A holds the lock, an observer with NO local worker
            # must NOT mark the run interrupted — it must still read Running.
            _save_global_dashboard_state(self)
            api_module.DB_PATH = str(a_db)
            dashboard_module.app.state.proxy_state = None
            live_runs = {r["trace_id"]: r for r in dashboard_module._collect_runs()}
            self.assertEqual(live_runs[tid]["state_word"], "Running")
            live_detail = dashboard_module.run_detail(tid, tier="simple", request=_panel_request(None, 8191))
            live_html = live_detail if isinstance(live_detail, str) else live_detail.body.decode("utf-8", errors="replace")
            self.assertIn("Running", _plain_text(live_html))
            self.assertNotIn("interrupted", _plain_text(live_html).lower())

            # Abrupt exit via os._exit(23) releases the OS lock without writing a stop row.
            proc.stdin.write("exit\n")
            proc.stdin.flush()
            proc.wait(timeout=10)
            self.assertEqual(proc.returncode, 23)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream and not stream.closed:
                    stream.close()

        self.assertFalse(demo_module.demo_running(str(notes)), "OS lock was not released after os._exit")

        # Reopen A's journal: ownership is now known lost -> shows interrupted and reconciles.
        reopened = proxy_module.ProxyState(str(a_db))
        self.addCleanup(reopened.conn.close)
        _save_global_dashboard_state(self)
        api_module.DB_PATH = str(a_db)
        dashboard_module.app.state.proxy_state = reopened

        runs_after = {r["trace_id"]: r for r in dashboard_module._collect_runs()}
        self.assertEqual(runs_after[tid]["state"], "STOPPED")
        self.assertEqual(runs_after[tid]["state_word"], "Stopped (interrupted)")
        self.assertEqual(runs_after[tid]["verdict"], "Unverified")

        detail_after = dashboard_module.run_detail(tid, tier="simple", request=_panel_request(reopened, 8191))
        html_after = detail_after if isinstance(detail_after, str) else detail_after.body.decode("utf-8", errors="replace")
        plain_after = _plain_text(html_after)
        self.assertIn("Stopped (interrupted)", plain_after)
        self.assertNotIn(">Running<", html_after)
        self.assertIn("interrupted", plain_after.lower())
        self.assertNotIn("That was the demo", plain_after)
        self.assertEqual(_run_state_for(str(a_db), tid), "STOPPED")

        from PySide6.QtCore import QUrl

        _app()
        window = shell_module.IrisWindow(_Controller(str(a_db), reopened))
        self.addCleanup(window.close)
        window.view.setUrl(QUrl(f"http://127.0.0.1:8191/runs/{tid}?tier=simple"))
        window._refresh_all()
        self.assertFalse(window.verify_button.isEnabled())
        self.assertFalse(window.pause_button.isEnabled())
        self.assertFalse(window._running_now())

    def test_hard_linked_notebook_is_refused_before_writing(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        dir_a = root / "folder_a"
        dir_b = root / "folder_b"
        dir_a.mkdir()
        dir_b.mkdir()
        notes_a = dir_a / "demo-notebook.json"
        notes_b = dir_b / "demo-notebook.json"
        notes_a.write_text(json.dumps(["existing"]), encoding="utf-8")
        os.link(notes_a, notes_b)
        self.assertTrue(os.path.samefile(notes_a, notes_b))
        self.assertEqual(os.stat(notes_a).st_nlink, 2)

        db_path = str(dir_a / "attempts.db")
        state = proxy_module.ProxyState(db_path)
        self.addCleanup(state.conn.close)
        self.addCleanup(_wait_demo_threads_exit)
        client, token = _setup_dashboard_client(self, db_path, state)
        with client:
            resp = client.post("/tools/run-demo", data={"tier": "simple", "token": token})
        _wait_demo_threads_exit()
        self.assertEqual(resp.status_code, 500)
        body = _plain_text(resp.text).lower()
        self.assertIn("hard link", body, f"unexpected hard-link refusal wording: {body!r}")
        self.assertFalse(demo_module.demo_running())
        self.assertEqual(len(_verdicts(db_path)), 0)
        self.assertEqual(json.loads(notes_a.read_text(encoding="utf-8")), ["existing"])

        with self.assertRaises(demo_module.DemoStartError):
            demo_module.run_demo(state, str(notes_b), interval_seconds=0)
        self.assertEqual(json.loads(notes_b.read_text(encoding="utf-8")), ["existing"])


class ChildStderrDiagnosticTest(unittest.TestCase):
    """Ticket #99 (P3-1): _wait_until timeouts must surface child stderr before cleanup."""

    def _run_forced_timeout(self, case: unittest.TestCase, method_name: str, marker: str) -> str:
        from unittest import mock

        module = sys.modules[__name__]
        orig_wait_until = module._wait_until
        orig_popen = subprocess.Popen

        def short_wait(predicate, timeout: float = 15.0, interval: float = 0.01, *args, **kwargs):
            return orig_wait_until(predicate, timeout=min(timeout, 0.2), interval=interval, *args, **kwargs)

        def marked_popen(cmd, *args, **kwargs):
            patched_cmd = list(cmd)
            if len(patched_cmd) >= 4 and patched_cmd[2] == "-c":
                patched_cmd[3] = f"import sys; print({marker!r}, file=sys.stderr, flush=True)\n" + patched_cmd[3]
            return orig_popen(patched_cmd, *args, **kwargs)

        try:
            with (
                mock.patch.object(module, "_verdicts", lambda *a, **kw: []),
                mock.patch.object(module, "_wait_until", short_wait),
                mock.patch.object(subprocess, "Popen", marked_popen),
                self.assertRaises(TimeoutError) as ctx,
            ):
                getattr(case, method_name)()
        finally:
            case.doCleanups()
        return str(ctx.exception)

    def test_cross_process_lock_timeout_surfaces_child_stderr(self):
        case = CrossProcessLockTest("test_cross_process_notebook_lock_refuses_second_process")
        msg = self._run_forced_timeout(
            case,
            "test_cross_process_notebook_lock_refuses_second_process",
            "IRIS_P3_1_CROSS_LOCK_MARKER",
        )
        self.assertIn("IRIS_P3_1_CROSS_LOCK_MARKER", msg)

    def test_closed_spec_repair_timeout_surfaces_child_stderr(self):
        case = ClosedSpecRepairTest("test_abrupt_owner_exit_shows_interrupted_on_reopen_and_live_foreign_owner_stays_running")
        msg = self._run_forced_timeout(
            case,
            "test_abrupt_owner_exit_shows_interrupted_on_reopen_and_live_foreign_owner_stays_running",
            "IRIS_P3_1_CLOSED_SPEC_MARKER",
        )
        self.assertIn("IRIS_P3_1_CLOSED_SPEC_MARKER", msg)


class TimeoutDumpDiagnosticTest(unittest.TestCase):
    """Tickets #96/#97 (pass 4): specimen timeouts emit rows, lock, stderr, and stacks in order."""

    def _split_sections(self, msg: str) -> tuple[str, str, str, str]:
        headers = ("=== ROWS ===", "=== LOCK ===", "=== STDERR ===", "=== STACKS ===")
        positions = []
        for header in headers:
            idx = msg.find(header)
            self.assertNotEqual(idx, -1, f"Missing section header {header!r} in:\n{msg}")
            positions.append(idx)
        self.assertEqual(positions, sorted(positions), f"Section headers out of order in:\n{msg}")
        p_rows, p_lock, p_stderr, p_stacks = positions
        return (
            msg[p_rows:p_lock],
            msg[p_lock:p_stderr],
            msg[p_stderr:p_stacks],
            msg[p_stacks:],
        )

    def _run_forced_timeout(
        self,
        case: unittest.TestCase,
        method_name: str,
        marker: str,
        stack_delay: float | None = None,
        demo_interval: float | None = None,
        short_timeout: float = 0.2,
    ) -> tuple[str, list[int]]:
        from unittest import mock

        module = sys.modules[__name__]
        orig_wait_until = module._wait_until
        orig_popen = subprocess.Popen
        repo_root = str(Path(__file__).resolve().parent.parent)
        spawned_pids: list[int] = []
        launch_t0: list[float] = []
        use_stack_delay = stack_delay is not None and hasattr(module, "_CHILD_STACK_DUMP_DELAY")

        def short_wait(predicate, timeout: float = 15.0, interval: float = 0.01, *args, **kwargs):
            if use_stack_delay:
                assert stack_delay is not None
                effective = min(timeout, stack_delay + 0.5)
            else:
                effective = min(timeout, short_timeout)
            return orig_wait_until(predicate, timeout=effective, interval=interval, *args, **kwargs)

        def marked_popen(cmd, *args, **kwargs):
            patched_cmd = list(cmd)
            if len(patched_cmd) >= 4 and patched_cmd[2] == "-c":
                prefix = f"import os, sys; print(f'{marker} pid={{os.getpid()}}', file=sys.stderr, flush=True)\n"
                if demo_interval is not None:
                    prefix += (
                        f"sys.path.insert(0, {repo_root!r}); "
                        "from appmode import demo as _iris_t_demo; "
                        "_iris_t_orig = _iris_t_demo.start_demo_async; "
                        "_iris_t_demo.start_demo_async = "
                        f"lambda s, n, interval_seconds=2.0: _iris_t_orig(s, n, interval_seconds={demo_interval!r})\n"
                    )
                patched_cmd[3] = prefix + patched_cmd[3]
            proc = orig_popen(patched_cmd, *args, **kwargs)
            spawned_pids.append(proc.pid)
            if not launch_t0:
                launch_t0.append(time.monotonic())
            return proc

        try:
            with contextlib.ExitStack() as stack:
                stack.enter_context(mock.patch.object(module, "_verdicts", lambda *a, **kw: []))
                stack.enter_context(mock.patch.object(module, "_wait_until", short_wait))
                stack.enter_context(mock.patch.object(subprocess, "Popen", marked_popen))
                if use_stack_delay:
                    stack.enter_context(mock.patch.object(module, "_CHILD_STACK_DUMP_DELAY", stack_delay))
                with self.assertRaises(TimeoutError) as ctx:
                    getattr(case, method_name)()
        finally:
            case.doCleanups()
        return str(ctx.exception), spawned_pids

    def test_cross_process_lock_timeout_dump_has_all_four_sections(self):
        case = CrossProcessLockTest("test_cross_process_notebook_lock_refuses_second_process")
        msg, _pids = self._run_forced_timeout(
            case,
            "test_cross_process_notebook_lock_refuses_second_process",
            "IRIS_P4_CROSS_LOCK_MARKER",
            stack_delay=6.0,
            demo_interval=10.0,
        )
        rows_sec, lock_sec, stderr_sec, stacks_sec = self._split_sections(msg)
        self.assertIn("a.db", rows_sec)
        self.assertIn("b.db", rows_sec)
        self.assertIn("wal_size=", rows_sec)
        self.assertIn("attempts", rows_sec)
        self.assertIn("claims", rows_sec)
        self.assertIn("(0 rows)", rows_sec)
        self.assertIn("groceries", rows_sec)
        self.assertIn("demo-notebook.json.lock", lock_sec)
        self.assertIn("exists=True", lock_sec)
        # Match child os.getpid() rather than Popen.pid: Windows venv redirectors spawn a separate python.exe.
        pid_match = re.search(r"IRIS_P4_CROSS_LOCK_MARKER pid=(\d+)", stderr_sec)
        self.assertIsNotNone(pid_match, f"Expected child PID in stderr section:\n{stderr_sec}")
        assert pid_match is not None
        self.assertIn(f"holder_pid={pid_match.group(1)}", lock_sec)
        self.assertIn("holder_pid_alive=True", lock_sec)
        self.assertIn("demo_running=True", lock_sec)
        self.assertIn("[child-a rc_before=", stderr_sec)
        self.assertIn("IRIS_P4_CROSS_LOCK_MARKER", stderr_sec)
        self.assertIn("[child-a stacks", stacks_sec)
        self.assertTrue(
            "_run_demo_thread" in stacks_sec or "_run_demo_locked" in stacks_sec,
            f"Expected iris-demo thread frame in stacks section:\n{stacks_sec}",
        )

    def test_closed_spec_repair_timeout_dump_has_all_four_sections(self):
        case = ClosedSpecRepairTest("test_abrupt_owner_exit_shows_interrupted_on_reopen_and_live_foreign_owner_stays_running")
        msg, _pids = self._run_forced_timeout(
            case,
            "test_abrupt_owner_exit_shows_interrupted_on_reopen_and_live_foreign_owner_stays_running",
            "IRIS_P4_CLOSED_SPEC_MARKER",
            stack_delay=2.5,
            demo_interval=6.0,
        )
        rows_sec, lock_sec, stderr_sec, stacks_sec = self._split_sections(msg)
        self.assertIn("a.db", rows_sec)
        self.assertIn("wal_size=", rows_sec)
        self.assertIn("attempts", rows_sec)
        self.assertIn("claims", rows_sec)
        self.assertIn("demo-notebook.json.lock", lock_sec)
        self.assertIn("exists=True", lock_sec)
        # Match child os.getpid() rather than Popen.pid: Windows venv redirectors spawn a separate python.exe.
        pid_match = re.search(r"IRIS_P4_CLOSED_SPEC_MARKER pid=(\d+)", stderr_sec)
        self.assertIsNotNone(pid_match, f"Expected child PID in stderr section:\n{stderr_sec}")
        assert pid_match is not None
        self.assertIn(f"holder_pid={pid_match.group(1)}", lock_sec)
        self.assertIn("holder_pid_alive=True", lock_sec)
        self.assertIn("demo_running=True", lock_sec)
        self.assertIn("[child-exit-owner rc_before=", stderr_sec)
        self.assertIn("IRIS_P4_CLOSED_SPEC_MARKER", stderr_sec)
        self.assertIn("[child-exit-owner stacks", stacks_sec)
        self.assertTrue(
            "_run_demo_thread" in stacks_sec or "_run_demo_locked" in stacks_sec,
            f"Expected iris-demo thread frame in stacks section:\n{stacks_sec}",
        )

    def test_timeout_dump_reports_no_stack_dump_captured_when_file_never_lands(self):
        case = ClosedSpecRepairTest("test_abrupt_owner_exit_shows_interrupted_on_reopen_and_live_foreign_owner_stays_running")
        msg, _pids = self._run_forced_timeout(
            case,
            "test_abrupt_owner_exit_shows_interrupted_on_reopen_and_live_foreign_owner_stays_running",
            "IRIS_P4_NO_STACK_MARKER",
            stack_delay=None,
            short_timeout=0.2,
        )
        _rows_sec, _lock_sec, _stderr_sec, stacks_sec = self._split_sections(msg)
        self.assertIn("(no stack dump captured)", stacks_sec)

    def test_in_process_specimen_timeout_dump_captures_all_four_sections(self):
        from unittest import mock

        module = sys.modules[__name__]
        orig_wait_until = module._wait_until
        case = ClosedSpecRepairTest(
            "test_query_only_mid_run_reaches_terminal_stopped_discloses_persistence_failure_and_reconciles"
        )

        def short_wait(predicate, timeout: float = 15.0, interval: float = 0.01, *args, **kwargs):
            return orig_wait_until(predicate, timeout=min(timeout, 0.3), interval=interval, *args, **kwargs)

        try:
            with (
                mock.patch.object(module, "_verdicts", lambda *a, **kw: []),
                mock.patch.object(module, "_wait_until", short_wait),
                self.assertRaises(TimeoutError) as ctx,
            ):
                case.test_query_only_mid_run_reaches_terminal_stopped_discloses_persistence_failure_and_reconciles()
        finally:
            case.doCleanups()

        rows_sec, lock_sec, stderr_sec, stacks_sec = self._split_sections(str(ctx.exception))
        self.assertIn("attempts.db", rows_sec)
        self.assertIn("attempts", rows_sec)
        self.assertIn("claims", rows_sec)
        self.assertIn("demo-notebook.json.lock", lock_sec)
        self.assertIn("holder_pid=", lock_sec)
        self.assertIn("holder_pid_alive=", lock_sec)
        self.assertIn("demo_running=", lock_sec)
        self.assertIn("(in-process; no child processes)", stderr_sec)
        self.assertIn("[in-process stacks]", stacks_sec)
        self.assertIn("Thread", stacks_sec)

    def test_stack_arming_wrapper_control_transparent_on_passing_child(self):
        module = sys.modules[__name__]
        wrapper = getattr(module, "_wrap_child_code_with_stack_dump", None)
        env_key = getattr(module, "_CHILD_STACK_DUMP_ENV", None)
        self.assertTrue(callable(wrapper), "missing _wrap_child_code_with_stack_dump helper")
        self.assertIsInstance(env_key, str)
        assert callable(wrapper) and isinstance(env_key, str)

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        db_path = root / "control.db"
        stack_file = root / "control.stacks"
        repo_root = str(Path(__file__).resolve().parent.parent)

        child_code = (
            "import sys; "
            f"sys.path.insert(0, {repo_root!r}); "
            "from appmode import shell; "
            "c = shell.AppController(db_path=sys.argv[1], panel_port=int(sys.argv[2]), "
            "proxy_port=int(sys.argv[3]), instance_name='iris-stack-control'); "
            "assert c.start(), c.start_error; "
            "print(c.panel_port, flush=True); "
            "\ntry:\n    sys.stdin.readline()\nfinally:\n    c.stop()\n"
        )
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env[env_key] = str(stack_file)
        for key in ("NO_PROXY", "no_proxy"):
            seen = [p.strip() for p in env.get(key, "").split(",") if p.strip()]
            for host in ("127.0.0.1", "localhost"):
                if host not in seen:
                    seen.append(host)
            env[key] = ",".join(seen)

        panel_port = _free_port()
        proxy_port = _free_port()
        proc = subprocess.Popen(
            [sys.executable, "-u", "-c", wrapper(child_code), str(db_path), str(panel_port), str(proxy_port)],
            cwd=repo_root,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            line = proc.stdout.readline().strip()
            self.assertTrue(line.isdigit(), f"control child failed to start: {line!r}")
            port = int(line)
            data = _fetch_form_data(port)
            status, _body = _http_call(port, data)
            self.assertEqual(status, 303)

            def read_verdicts_ro() -> list[str]:
                if not db_path.exists() or db_path.stat().st_size == 0:
                    return []
                uri = f"file:{urllib.parse.quote(db_path.resolve().as_posix(), safe='/:')}?mode=ro"
                try:
                    with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=1.0)) as conn:
                        return [r[0] for r in conn.execute("SELECT verdict FROM claims ORDER BY id").fetchall()]
                except sqlite3.Error:
                    return []

            _wait_until(lambda: len(read_verdicts_ro()) == 3, timeout=15)
            self.assertEqual(read_verdicts_ro(), ["Correct", "Unverified", "Incorrect"])
            proc.stdin.close()
            proc.wait(timeout=12)
            self.assertEqual(proc.returncode, 0)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream and not stream.closed:
                    stream.close()

        self.assertTrue(
            (not stack_file.exists()) or stack_file.stat().st_size == 0,
            f"Expected empty or absent stack dump on clean exit, got {stack_file.stat().st_size} bytes",
        )

    def test_stack_arming_wrapper_ignores_slow_startup_before_readiness(self):
        module = sys.modules[__name__]
        wrapper = getattr(module, "_wrap_child_code_with_stack_dump", None)
        env_key = getattr(module, "_CHILD_STACK_DUMP_ENV", None)
        self.assertTrue(callable(wrapper), "missing _wrap_child_code_with_stack_dump helper")
        self.assertIsInstance(env_key, str)
        assert callable(wrapper) and isinstance(env_key, str)

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        stack_file = Path(tmp.name) / "slow-startup.stacks"
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env[env_key] = str(stack_file)
        child_code = "import time; time.sleep(0.8); print('ready', flush=True); time.sleep(0.1)\n"
        proc = subprocess.Popen(
            [sys.executable, "-u", "-c", wrapper(child_code, delay=0.5)],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            out, err = proc.communicate(timeout=10)
            self.assertEqual(proc.returncode, 0, f"stdout={out!r} stderr={err!r}")
            self.assertEqual(out.strip(), "ready")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
        self.assertTrue(
            (not stack_file.exists()) or stack_file.stat().st_size == 0,
            f"Expected empty or absent stack dump after slow startup before readiness, got {stack_file.stat().st_size} bytes",
        )


class ReadOnlyDbHelpersTest(unittest.TestCase):
    """Tickets #96/#97 (pass 4, Item 4): DB polling helpers must open read-only URI connections."""

    def test_db_read_helpers_open_read_only_connections(self):
        from unittest import mock

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db_path = Path(tmp.name) / "attempts.db"
        trace_id = "ro-helper-trace-1"
        conn = db_module.init_db(str(db_path))
        try:
            conn.execute(
                "INSERT INTO attempts (trace_id, task_number, attempt, status, created_at, outcome, reason) "
                "VALUES (?, 1, 1, 'stopped', '2026-12-27T00:00:00+00:00', 'stopped', 'red button')",
                (trace_id,),
            )
            db_module.save_claim(
                conn,
                trace_id,
                'I saved a note called "groceries".',
                "Correct",
                "the demo notebook",
                'Iris looked in the demo notebook. The note "groceries" is there.',
                1.0,
                "2026-12-27T00:00:00+00:00",
            )
            conn.commit()
        finally:
            conn.close()

        orig_connect = sqlite3.connect
        calls: list[tuple[str, bool, bool, str]] = []

        def spy_connect(database, *args, **kwargs):
            opened = orig_connect(database, *args, **kwargs)
            uri_flag = bool(kwargs.get("uri", False))
            write_blocked = False
            write_err = ""
            try:
                opened.execute("DELETE FROM settings WHERE 0")
                if opened.in_transaction:
                    opened.rollback()
            except sqlite3.OperationalError as exc:
                write_err = str(exc)
                if "readonly" in write_err.lower():
                    write_blocked = True
            calls.append((str(database), uri_flag, write_blocked, write_err))
            return opened

        with mock.patch.object(sqlite3, "connect", spy_connect):
            verdicts = _verdicts(str(db_path))
            state_value = _run_state_for(str(db_path), trace_id)
            trace_ids = _trace_ids_in_db(str(db_path))

        self.assertEqual([v["verdict"] for v in verdicts], ["Correct"])
        self.assertEqual(state_value, "STOPPED")
        self.assertEqual(trace_ids, [trace_id])
        self.assertEqual(len(calls), 3, f"Expected 3 sqlite3.connect calls, got {calls!r}")
        for helper_name, (database, uri_flag, write_blocked, write_err) in zip(
            ("_verdicts", "_run_state_for", "_trace_ids_in_db"), calls, strict=True
        ):
            self.assertTrue(uri_flag, f"{helper_name} must pass uri=True (got {database!r})")
            self.assertIn("mode=ro", database, f"{helper_name} must use mode=ro URI (got {database!r})")
            self.assertTrue(
                write_blocked,
                f"{helper_name} opened a writable connection (err={write_err!r}, database={database!r})",
            )

    def test_db_read_helpers_return_empty_on_missing_database_without_creating_it(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        missing = Path(tmp.name) / "does-not-exist.db"
        self.assertEqual(_verdicts(str(missing)), [])
        self.assertEqual(_run_state_for(str(missing), "tid"), "FLOWING")
        self.assertEqual(_trace_ids_in_db(str(missing)), [])
        self.assertFalse(missing.exists(), "read helpers must not create a missing database file")


# ---------------------------------------------------------------------------
# Probe teardown: the WebView2 tree and the temp dir it lives in.
#
# A probe child puts its WebView2 data folder inside a temp dir it
# deletes at the end. WebView2 runs as a separate process tree and
# can outlive the Qt window, the probe child, and the deletion. The
# contracts pinned here: cleanup reports whether the dir is gone,
# holders are terminated when the dir will not go, a surviving dir
# fails the probe instead of passing silently, and a parent-side
# timeout kills the probe's whole tree, not just its root.
# ---------------------------------------------------------------------------


class ProbeCleanupTest(unittest.TestCase):
    """The probe leaves neither its WebView2 processes nor its temp dir."""

    def test_cleanup_probe_dir_removes_a_plain_dir_and_reports_true(self):
        """A removable dir goes, and cleanup says so."""
        td = tempfile.mkdtemp(prefix="iris-cleanup-test-")
        Path(td, "note.txt").write_text("x", encoding="utf-8")
        self.assertEqual(_cleanup_probe_dir(td), True)
        self.assertFalse(os.path.exists(td))

    def test_cleanup_probe_dir_reports_false_while_a_file_is_held_open(self):
        """A dir that cannot go is reported, never silently left."""
        if sys.platform == "win32":
            td = tempfile.mkdtemp(prefix="iris-cleanup-test-")
            held = open(os.path.join(td, "held.txt"), "w", encoding="utf-8")
            held.write("x")
            held.flush()
            try:
                # No holders to end: this test pins the reporting contract
                # only, and must never reach for the process table of the
                # shared test process it runs inside.
                self.assertEqual(_cleanup_probe_dir(td, retries=2, find_holders=lambda _p: []), False)
                self.assertTrue(os.path.exists(td))
            finally:
                held.close()
            self.assertEqual(_cleanup_probe_dir(td), True)
            self.assertFalse(os.path.exists(td))
            return

        # On POSIX, open file handles do not block unlink/rmtree. Use a
        # read-only directory (or a no-op rmtree when running as root) to
        # verify the same non-removable reporting contract.
        outer = tempfile.mkdtemp(prefix="iris-cleanup-outer-")
        td = os.path.join(outer, "probe")
        os.mkdir(td)
        Path(td, "held.txt").write_text("x", encoding="utf-8")
        try:
            if hasattr(os, "geteuid") and os.geteuid() == 0:
                from unittest import mock

                with mock.patch.object(shutil, "rmtree", lambda *_a, **_kw: None):
                    self.assertEqual(_cleanup_probe_dir(td, retries=2, find_holders=lambda _p: []), False)
                    self.assertTrue(os.path.exists(td))
            else:
                os.chmod(td, 0o500)
                os.chmod(outer, 0o500)
                try:
                    self.assertEqual(_cleanup_probe_dir(td, retries=2, find_holders=lambda _p: []), False)
                    self.assertTrue(os.path.exists(td))
                finally:
                    os.chmod(outer, 0o700)
                    os.chmod(td, 0o700)
            self.assertEqual(_cleanup_probe_dir(td), True)
            self.assertFalse(os.path.exists(td))
        finally:
            if os.path.exists(outer):
                try:
                    os.chmod(outer, 0o700)
                except OSError:
                    pass
                if os.path.exists(td):
                    try:
                        os.chmod(td, 0o700)
                    except OSError:
                        pass
                shutil.rmtree(outer, ignore_errors=True)

    def test_webview_descendants_finds_only_the_probes_own_webview_tree(self):
        """Descendant picking: the probe's WebView2 tree, no one else's."""
        entries = [
            (100, 1, "python.exe"),
            (200, 100, "msedgewebview2.exe"),
            (201, 100, "python.exe"),
            (300, 200, "msedgewebview2.exe"),
            (400, 999, "msedgewebview2.exe"),
        ]
        self.assertEqual(sorted(_webview_descendants(entries, 100)), [200, 300])

    @unittest.skipUnless(sys.platform == "win32", "holder termination is the Windows path")
    def test_cleanup_probe_dir_terminates_holders_then_removes(self):
        """When the dir will not go, its holders are ended and it goes."""
        td = tempfile.mkdtemp(prefix="iris-cleanup-test-")
        lock = os.path.join(td, "held.txt")
        holder = subprocess.Popen(
            [
                sys.executable,
                "-c",
                "import sys,time; f=open(sys.argv[1],'w'); f.write('x'); f.flush(); time.sleep(60)",
                lock,
            ],
        )
        try:
            deadline = time.time() + 10
            while not os.path.exists(lock) and time.time() < deadline:
                time.sleep(0.05)
            self.assertTrue(os.path.exists(lock))
            self.assertEqual(_cleanup_probe_dir(td, retries=2, find_holders=lambda _p: [holder.pid]), True)
            self.assertFalse(os.path.exists(td))
            holder.wait(timeout=10)
        finally:
            if holder.poll() is None:
                holder.kill()

    @unittest.skipUnless(sys.platform == "win32", "taskkill tree kill is the Windows path")
    def test_kill_process_tree_ends_a_sleeper(self):
        """The parent timeout path kills the tree it started."""
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            _kill_process_tree(proc.pid)
            proc.wait(timeout=10)
        finally:
            if proc.poll() is None:
                proc.kill()
        self.assertIsNotNone(proc.poll())

    def test_live_probe_main_fails_when_the_temp_dir_survives(self):
        """A surviving temp dir turns a passed probe into a failed one."""
        import io
        from contextlib import redirect_stderr, redirect_stdout
        from unittest import mock

        module = sys.modules[__name__]
        leftovers = []

        def fake_cleanup(td):
            leftovers.append(td)
            return False

        try:
            with (
                mock.patch.object(module, "_run_live_probe_case", lambda case, td: {"case": case}),
                mock.patch.object(module, "_reap_probe_webviews", lambda: []),
                mock.patch.object(module, "_cleanup_probe_dir", fake_cleanup),
            ):
                err = io.StringIO()
                with redirect_stdout(io.StringIO()), redirect_stderr(err):
                    code = _live_probe_main(["fresh"])
            self.assertEqual(code, 3)
            self.assertIn("survived cleanup", err.getvalue())
        finally:
            for td in leftovers:
                shutil.rmtree(td, ignore_errors=True)


class LiveProbeClaimIntervalTest(unittest.TestCase):
    """Ticket #97: live probes must parameterize claim interval for macOS."""

    def test_claim_interval_resolver_uses_macos_value_on_darwin_and_2s_elsewhere(self):
        module = sys.modules[__name__]
        resolver = getattr(module, "_live_probe_claim_interval_seconds", None)
        self.assertTrue(callable(resolver), "missing _live_probe_claim_interval_seconds helper")
        assert callable(resolver)
        self.assertGreater(resolver("darwin"), 2.0)
        self.assertEqual(resolver("win32"), 2.0)
        self.assertEqual(resolver("linux"), 2.0)

    def test_live_probe_functions_expose_claim_interval_seconds_parameter(self):
        import inspect

        self.assertIn("claim_interval_seconds", inspect.signature(_run_live_probe).parameters)
        self.assertIn("claim_interval_seconds", inspect.signature(_run_live_probe_case).parameters)

    def test_run_live_probe_forwards_configured_claim_interval_to_child(self):
        from unittest import mock

        module = sys.modules[__name__]
        resolver = getattr(module, "_live_probe_claim_interval_seconds", None)
        self.assertTrue(callable(resolver), "missing _live_probe_claim_interval_seconds helper")
        assert callable(resolver)

        captured_cmds: list[list[str]] = []

        class _FakeProc:
            pid = 99999
            returncode = 0

            def communicate(self, timeout=None):
                return 'PROBE_JSON:{"claim_interval_seconds": 0}\n', ""

        def fake_popen(cmd, *args, **kwargs):
            captured_cmds.append(list(cmd))
            return _FakeProc()

        with mock.patch.object(subprocess, "Popen", fake_popen):
            _run_live_probe("fresh", claim_interval_seconds=3.5)  # type: ignore[call-arg]
            with mock.patch.object(sys, "platform", "darwin"):
                _run_live_probe("fresh")
            with mock.patch.object(sys, "platform", "win32"):
                _run_live_probe("fresh")
            with mock.patch.object(sys, "platform", "linux"):
                _run_live_probe("fresh")

        self.assertEqual(len(captured_cmds), 4)
        expected_tail = [
            ["--claim-interval", "3.5"],
            ["--claim-interval", str(resolver("darwin"))],
            ["--claim-interval", "2.0"],
            ["--claim-interval", "2.0"],
        ]
        for cmd, tail in zip(captured_cmds, expected_tail, strict=True):
            self.assertEqual(cmd[-2:], tail)

    def test_live_probe_main_passes_claim_interval_to_probe_case(self):
        import io
        from contextlib import redirect_stdout
        from unittest import mock

        module = sys.modules[__name__]
        seen_kwargs: list[dict] = []

        def fake_case(case, td, **kwargs):
            seen_kwargs.append({"case": case, "td": td, **kwargs})
            return {"case": case}

        td = tempfile.mkdtemp(prefix="iris-interval-test-")
        try:
            with (
                mock.patch.object(module, "_run_live_probe_case", fake_case),
                redirect_stdout(io.StringIO()),
            ):
                code = _live_probe_main(["fresh", td, "--claim-interval", "4.25"])
            self.assertEqual(code, 0)
            self.assertEqual(len(seen_kwargs), 1)
            self.assertEqual(seen_kwargs[0].get("claim_interval_seconds"), 4.25)
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_live_probe_timeout_accounts_for_added_claim_interval_sleep(self):
        from unittest import mock

        captured_timeouts: list[float] = []

        class _FakeProc:
            pid = 99999
            returncode = 0

            def communicate(self, timeout=None):
                captured_timeouts.append(timeout)
                return 'PROBE_JSON:{"claim_interval_seconds": 0}\n', ""

        with mock.patch.object(subprocess, "Popen", lambda *a, **kw: _FakeProc()):
            with mock.patch.object(sys, "platform", "win32"):
                _run_live_probe("fresh")
                _run_live_probe("retrycrash")
            with mock.patch.object(sys, "platform", "linux"):
                _run_live_probe("fresh")
                _run_live_probe("retrycrash")
            with mock.patch.object(sys, "platform", "darwin"):
                _run_live_probe("fresh")
                _run_live_probe("retrycrash")

        darwin_interval = _live_probe_claim_interval_seconds("darwin")
        self.assertEqual(
            captured_timeouts,
            [
                65.0,
                65.0,
                65.0,
                65.0,
                65.0 + 2 * (darwin_interval - 2.0),
                65.0 + 4 * (darwin_interval - 2.0),
            ],
        )


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--live-probe":
        raise SystemExit(_live_probe_main(sys.argv[2:]))
    unittest.main()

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


def _wait_until(predicate, timeout: float = 15.0, interval: float = 0.01) -> None:
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() > deadline:
            raise TimeoutError("Timed out waiting for condition")
        time.sleep(interval)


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
    with contextlib.closing(sqlite3.connect(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in conn.execute("SELECT * FROM attempts WHERE trace_id = ? ORDER BY id", (trace_id,)).fetchall()]
    return run_states_module.run_state(rows)


def _save_global_dashboard_state(test_case: unittest.TestCase) -> None:
    old_db = api_module.DB_PATH
    old_state = dashboard_module.app.state.proxy_state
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

        children = []
        err_handles = []
        try:
            ports = []
            for label, db_path in (("a", a_db), ("b", b_db)):
                err_file = open(root / f"child-{label}.err", "w", encoding="utf-8")
                err_handles.append(err_file)
                panel_port = _free_port()
                proxy_port = _free_port()
                proc = subprocess.Popen(
                    [sys.executable, "-u", "-c", child_code, str(db_path), str(panel_port), str(proxy_port)],
                    cwd=repo_root,
                    env=env,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=err_file,
                    text=True,
                )
                children.append(proc)
                line = proc.stdout.readline().strip()
                self.assertTrue(line.isdigit(), f"Child {label} failed to start, got {line!r}")
                ports.append(int(line))

            pa, pb = ports
            data_a = _fetch_form_data(pa)
            data_b = _fetch_form_data(pb)

            status_a, _body_a = _http_call(pa, data_a)
            self.assertEqual(status_a, 303)
            _wait_until(lambda: len(_verdicts(str(a_db))) == 1, timeout=15)

            status_b, body_b = _http_call(pb, data_b)
            self.assertEqual(status_b, 409)
            self.assertNotIn("Traceback", body_b)
            self.assertIn("running", _plain_text(body_b).lower())
            self.assertEqual(len(_verdicts(str(b_db))), 0)

            _wait_until(lambda: len(_verdicts(str(a_db))) == 3, timeout=15)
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
            _wait_until(lambda: len(_verdicts(str(b_db))) == 3, timeout=15)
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
            if case == "three_other":
                notes.write_text(json.dumps(["groceries", "bread", "eggs"], indent=2), encoding="utf-8")
            elif case == "bad_json":
                notes.write_text("[invalid", encoding="utf-8")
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
                notes.write_text(json.dumps(["groceries", "bread", "milk"], indent=2), encoding="utf-8")
            elif case == "change3" and idx == 3:
                notes.write_text("[]", encoding="utf-8")
            try:
                verdict, card = orig_verify(trace_id, claim, done_clause)
            finally:
                if made_dir and notes.is_dir():
                    notes.rmdir()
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
# ---------------------------------------------------------------------------

_LIVE_PROBE_PATH = Path(__file__).resolve().parent.parent / "build" / "iris-demo-revision-20261216" / "live_probe.py"


def _run_live_probe(case: str, timeout: float = 65.0) -> dict:
    """Run one off-desktop live QWebView/WebView2 probe in a clean child process."""
    if not _LIVE_PROBE_PATH.is_file():
        raise AssertionError(f"Live probe script missing: {_LIVE_PROBE_PATH}")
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
    proc = subprocess.run(
        [sys.executable, "-u", str(_LIVE_PROBE_PATH), case],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"live_probe.py {case!r} exited {proc.returncode}\n"
            f"--- STDERR ---\n{proc.stderr[-2500:]}\n"
            f"--- STDOUT ---\n{proc.stdout[-2500:]}"
        )
    for line in reversed(proc.stdout.splitlines()):
        if line.startswith("PROBE_JSON:"):
            return json.loads(line[len("PROBE_JSON:") :])
    raise AssertionError(
        f"live_probe.py {case!r} produced no PROBE_JSON line\n"
        f"--- STDERR ---\n{proc.stderr[-2500:]}\n"
        f"--- STDOUT ---\n{proc.stdout[-2500:]}"
    )


def _trace_ids_in_db(db_path: str) -> list[str]:
    with contextlib.closing(sqlite3.connect(db_path)) as conn:
        return [r[0] for r in conn.execute("SELECT DISTINCT trace_id FROM claims ORDER BY rowid").fetchall()]


def _index_row_text(html_body: str, trace_id: str) -> str:
    match = re.search(rf"<tr>(?:(?!</tr>).)*?/runs/{re.escape(trace_id)}(?:(?!</tr>).)*?</tr>", html_body, re.DOTALL)
    if match is None:
        raise AssertionError(f"Could not find index table row for trace_id {trace_id}")
    return " ".join(_html.unescape(re.sub(r"<[^>]*>", " ", match.group(0))).split())


class LiveWindowTruthfulnessTest(unittest.TestCase):
    """Item 1: live QWebView must reflect all 3 claims and Stopped without reload."""

    def _assert_completed_demo_live(self, case: str) -> None:
        data = _run_live_probe(case)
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


class LiveFailureSurfacingTest(unittest.TestCase):
    """Item 2: failures after pre-flight must surface on live view and status bar."""

    def _assert_crash_surfaced(self, case: str) -> None:
        data = _run_live_probe(case)
        pre = data["pre_reload"]
        body = pre["body_text"]
        body_lower = body.lower()
        status = pre["status_text"]
        status_lower = status.lower()

        self.assertNotIn("Every claim so far is Correct.", body, f"[{case}] stale body: {body!r}")
        self.assertNotIn("Running", body, f"[{case}] body still shows Running: {body!r}")
        self.assertIn("Stopped", body, f"[{case}] body must show Stopped: {body!r}")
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
        pre = data["pre_reload"]
        status = pre["status_text"]
        body = pre["body_text"]

        self.assertNotIn("The demo is already running.", status, f"stale already-running status: {status!r}")
        self.assertIn("Stopped", body, f"body missing Stopped: {body!r}")
        for expected in ("groceries", "weather service", "3 notes"):
            self.assertIn(expected, body, f"body missing {expected!r}: {body!r}")

    def test_live_window_double_press_crash_shows_error_not_already_running(self):
        data = _run_live_probe("doublecrash")
        pre = data["pre_reload"]
        status = pre["status_text"]
        status_lower = status.lower()

        self.assertNotIn("The demo is already running.", status, f"stale already-running status: {status!r}")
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
        self.assertEqual(detail.status_code, 200)
        plain = _plain_text(detail.text)
        plain_lower = plain.lower()
        self.assertIn("Stopped", plain, f"expected Stopped on mid-claim crash: {plain!r}")
        self.assertNotIn("Paused", plain, f"mid-claim crash must not stay Paused: {plain!r}")
        self.assertNotIn("Running", plain, f"mid-claim crash must not stay Running: {plain!r}")
        self.assertTrue(
            any(tok in plain_lower for tok in ("fail", "could not", "error", "refused", "incomplete")),
            f"expected failure notice on mid-claim crash: {plain!r}",
        )
        self.assertTrue(
            any(tok in plain_lower for tok in ("2 of 3", "2/3")),
            f"expected partial claims indicator (2 of 3): {plain!r}",
        )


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
        for expected in ("Stopped", "groceries", "weather service", "3 notes"):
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


if __name__ == "__main__":
    unittest.main()

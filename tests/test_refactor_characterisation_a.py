"""Characterisation, group A: consumer path with no dev panel loaded.

Behaviors A1, A2, A11, A12 plus the shutdown-window pin. Written
against the old code before the split. All pass on the old code
except A11, which fails by design until the split lands: the shell
imports the dev panel at module top today.

No source file changes. No existing test changes. One file per
behavior group A to F.
"""

import ast
import os
import subprocess
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# urllib honors NO_PROXY and would bypass the loopback test proxy;
# drop it so the suite never depends on ambient proxy config.
os.environ.pop("NO_PROXY", None)
os.environ.pop("no_proxy", None)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# An import hook for the absence proofs: any import of devpanel or a
# devpanel submodule raises ImportError, as if the module were renamed
# away. A find_spec that raises is the supported protocol.
_BLOCKER_PREAMBLE = (
    "import sys, importlib.abc\n"
    "class _Blocker(importlib.abc.MetaPathFinder):\n"
    "    def find_spec(self, name, path=None, target=None):\n"
    '        if name == "devpanel" or name.startswith("devpanel."):\n'
    '            raise ImportError("absence-proof: " + name)\n'
    "        return None\n"
    "sys.meta_path.insert(0, _Blocker())\n"
    "import os\n"
    'os.environ.pop("NO_PROXY", None)\n'
    'os.environ.pop("no_proxy", None)\n'
)


def _run_absence(script, timeout=90):
    """Run script in a fresh interpreter with devpanel blocked."""
    env = dict(os.environ)
    env["QT_QPA_PLATFORM"] = "offscreen"
    env.pop("NO_PROXY", None)
    env.pop("no_proxy", None)
    return subprocess.run(
        [sys.executable, "-c", _BLOCKER_PREAMBLE + script],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )


class AbsenceProofTest(unittest.TestCase):
    """A1, A2: the core works with devpanel blocked from import."""

    def test_a1_proxy_core_runs_with_devpanel_blocked(self):
        """A1: the proxy core runs with no panel code loaded.

        Socket-free here: this sandbox denies listen(), so live
        forwarding cannot run on this machine. It runs in CI through
        every proxy test. This pins the absence itself plus the
        ProxyState paths forwarding rests on: allowlist, pause,
        redirect, spend math, and the red gate.
        """
        script = (
            "import tempfile\n"
            "import proxy as proxy_module\n"
            "import db as db_module\n"
            "tmp = tempfile.TemporaryDirectory()\n"
            'db_path = tmp.name + "/a1.db"\n'
            "db_module.init_db(db_path).close()\n"
            "state = proxy_module.ProxyState(db_path)\n"
            'assert state.is_allowed("127.0.0.1", 80)\n'
            'assert not state.is_allowed("exfil.example.test", 80)\n'
            'assert state.pause_run("trace-a1")\n'
            'assert state.is_paused("trace-a1")\n'
            'assert state.redirect_run("trace-a1", "127.0.0.1:9001")\n'
            'assert state.redirect_target("trace-a1") == "127.0.0.1:9001"\n'
            'assert state.capped_total("127.0.0.1:9001") == 0.0\n'
            'assert state.red_gate("trace-a1")\n'
            'assert "devpanel" not in __import__("sys").modules\n'
            'print("A1-OK")\n'
        )
        done = _run_absence(script)
        self.assertEqual(done.returncode, 0, f"stderr: {done.stderr[-2000:]}")
        self.assertIn("A1-OK", done.stdout)

    def test_a2_api_and_db_work_with_devpanel_blocked(self):
        """A2: api and db work with no panel code loaded."""
        script = (
            "import tempfile\n"
            "import api as api_module\n"
            "import db as db_module\n"
            "import proxy as proxy_module\n"
            "tmp = tempfile.TemporaryDirectory()\n"
            'db_path = tmp.name + "/a2.db"\n'
            "conn = db_module.init_db(db_path)\n"
            "state = proxy_module.ProxyState(db_path)\n"
            'assert state.is_allowed("127.0.0.1", 80)\n'
            'assert not state.is_allowed("exfil.example.test", 80)\n'
            'assert "127.0.0.1" in api_module.PRICE_PER_REQUEST\n'
            'assert api_module.attempt_cost({"outcome": "blocked",\n'
            '    "dest_host": "127.0.0.1",\n'
            '    "cost_dollars": 3.25, "status": "success"}) == 0.0\n'
            'assert "devpanel" not in __import__("sys").modules\n'
            'print("A2-OK")\n'
        )
        done = _run_absence(script)
        self.assertEqual(done.returncode, 0, f"stderr: {done.stderr[-2000:]}")
        self.assertIn("A2-OK", done.stdout)

    def test_a11_shell_starts_with_devpanel_absent(self):
        """A11: the shell imports with devpanel absent.

        EXPECTED FAILURE on the old code by design: the shell
        imports the dev panel at module top today, plus tooltip
        constants read at import time. The split is what fixes it.
        """
        script = 'import appmode.shell as shell_module\nprint("A11-OK")\n'
        done = _run_absence(script)
        self.assertEqual(done.returncode, 0, f"stderr: {done.stderr[-2000:]}")
        self.assertIn("A11-OK", done.stdout)


class StatesSeamTest(unittest.TestCase):
    """A12: the state machine moves with the seam safely."""

    def test_a12_states_module_is_stdlib_pure(self):
        """A12: the machine module imports stdlib only, directly or
        through its shim, so the move carries no hidden dependency."""
        import devpanel.states as states_module

        def _imports_of(path):
            with open(path, encoding="utf-8") as handle:
                tree = ast.parse(handle.read())
            out = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    out.update(a.name.split(".")[0] for a in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    out.add(node.module.split(".")[0])
            return out

        seen = set()
        queue = [states_module.__file__]
        stdlib = sys.stdlib_module_names
        while queue:
            path = queue.pop()
            if path in seen:
                continue
            seen.add(path)
            if path.endswith(".pyc"):
                continue
            for name in _imports_of(path):
                if name in stdlib or name == "__future__":
                    continue
                target = os.path.join(REPO_ROOT, name + ".py")
                package_target = os.path.join(REPO_ROOT, name, "__init__.py")
                if os.path.isfile(target):
                    queue.append(target)
                elif os.path.isfile(package_target):
                    queue.append(package_target)
                else:
                    self.fail(f"states seam needs non-stdlib module: {name}")

    def test_a12_library_model_is_the_real_machine(self):
        """A12: the Verify library holds live references to the real
        machine, never a copy, so moving the module moves the seam."""
        import verify_library as library_module
        import devpanel.states as states_module

        self.assertIs(library_module.STATES, states_module.STATES)
        self.assertIs(library_module.TRANSITIONS, states_module.TRANSITIONS)


class ShutdownWindowTest(unittest.TestCase):
    """Shutdown pin: the consumer build serves no dev content, with
    identity installed and with identity cleared (shutdown state)."""

    def test_consumer_build_serves_no_dev_content_during_shutdown(self):
        try:
            import appmode.dashboard as consumer_app  # post-split world
        except ImportError:
            consumer_app = None
        if consumer_app is not None:
            paths = {getattr(route, "path", "") for route in consumer_app.app.routes}
            self.assertNotIn("/map", paths)
            self.assertNotIn("/tools", paths)
            return
        # Pre-split world: the flag is the boundary. Dev routes must
        # answer 404 in the consumer build even after clear_identity,
        # the state stop() leaves behind during shutdown.
        from devpanel import panel as panel_module

        request = types.SimpleNamespace(
            app=types.SimpleNamespace(state=types.SimpleNamespace(proxy_state=None, panel_token=None, panel_port=None)),
            headers={},
        )
        panel_module.set_consumer_build(True)
        panel_module.clear_identity()
        try:
            gone_map = panel_module.swarm_map(request, tier="")
            self.assertEqual(gone_map.status_code, 404)
            developer = panel_module.index(request, tier="developer")
            self.assertEqual(developer.status_code, 404)
            settings = panel_module.relay_timeout_button(request, seconds="30")
            self.assertEqual(settings.status_code, 404)
        finally:
            panel_module.set_consumer_build(False)


def _route_paths(routes):
    """All route paths in a route list, expanding included routers.

    FastAPI >= 0.166 wraps an included router in an _IncludedRouter
    (with .original_router); older versions flatten the routes in.
    Both shapes give the same paths here."""
    paths = set()
    for route in routes:
        path = getattr(route, "path", None)
        if isinstance(path, str) and path:
            paths.add(path)
        inner = getattr(route, "original_router", None)
        if inner is not None:
            paths.update(_route_paths(getattr(inner, "routes", [])))
    return paths


class ConsumerRouteTableTest(unittest.TestCase):
    """A4: the consumer route table is exactly the 10 consumer routes,
    and no dev path is in it. A new dev route accidentally registered
    in the consumer app would pass the old shutdown test (which checks
    only /map and /tools absent) but fail this one.

    /tools/run-demo joined the consumer table in the 2026-12-16 demo
    fix: the consumer empty state renders that button, and a rendered
    button with no route behind it is a dead button (specs/demo). The
    dev panel keeps its own handler, registered first in that app."""

    CONSUMER_PATHS = {
        "/runs/{trace_id}/pause",
        "/runs/{trace_id}/verify",
        "/runs/{trace_id}/redirect",
        "/settings/allow-place",
        "/settings/unallow-place",
        "/runs/send",
        "/",
        "/runs/{trace_id}",
        "/tools/watching",
        "/tools/run-demo",
    }

    DEV_PATHS = {
        "/limits",
        "/tools",
        "/settings/spend-cap",
        "/settings/block-network",
        "/settings/relay-timeout",
        "/controls/emergency-stop",
        "/map",
        "/settings/limit",
        "/settings/unblock-network",
        "/tools/test-place",
        "/tools/samples",
        "/tools/log-detail",
        "/tools/reload-settings",
        "/tools/save-journal",
    }

    def test_consumer_route_table_is_exactly_the_ten(self):
        import appmode.dashboard as consumer_app

        paths = _route_paths(consumer_app.app.routes)
        self.assertEqual(paths, self.CONSUMER_PATHS)

    def test_no_dev_path_in_consumer_table(self):
        import appmode.dashboard as consumer_app

        paths = _route_paths(consumer_app.app.routes)
        for dev_path in sorted(self.DEV_PATHS):
            with self.subTest(path=dev_path):
                self.assertNotIn(dev_path, paths)


class ProxyImportAuditTest(unittest.TestCase):
    """Importing proxy loads neither FastAPI nor PySide6, and neither
    api nor devpanel. Runs in a fresh interpreter so the audit sees
    exactly what the import pulls in."""

    def test_proxy_import_loads_no_fastapi_or_pyside(self):
        script = (
            "import proxy as proxy_module\n"
            "import sys\n"
            'assert "fastapi" not in sys.modules, "fastapi loaded by proxy"\n'
            'assert "PySide6" not in sys.modules, "PySide6 loaded by proxy"\n'
            'assert "api" not in sys.modules, "api loaded by proxy"\n'
            'assert "devpanel" not in sys.modules, "devpanel loaded by proxy"\n'
            'print("PROXY-AUDIT-OK")\n'
        )
        env = dict(os.environ)
        env["QT_QPA_PLATFORM"] = "offscreen"
        env.pop("NO_PROXY", None)
        env.pop("no_proxy", None)
        done = subprocess.run(
            [sys.executable, "-c", script],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=90,
            env=env,
        )
        self.assertEqual(done.returncode, 0, f"stderr: {done.stderr[-2000:]}")
        self.assertIn("PROXY-AUDIT-OK", done.stdout)


class DevAppRouteTest(unittest.TestCase):
    """H-1 and H-2: the dev app serves its own handlers and its own
    tier behaviour. Uses FastAPI TestClient (in-process, no sockets),
    with no server identity installed so the Host and token checks
    stay out of the way."""

    def setUp(self):
        import tempfile

        import api as api_module
        import db as db_module
        import proxy as proxy_module
        from devpanel import panel as panel_module

        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db_path = os.path.join(self.tmp.name, "attempts.db")
        db_module.init_db(self.db_path).close()
        self.state = proxy_module.ProxyState(self.db_path)
        self.addCleanup(self.state.conn.close)
        # _collect_runs reads through api.DB_PATH, so point it at the
        # temp DB (and restore it after).
        self._old_db_path = api_module.DB_PATH
        api_module.DB_PATH = self.db_path
        self.addCleanup(setattr, api_module, "DB_PATH", self._old_db_path)
        # One flowing run: an allowed attempt row, so the detail page
        # offers the Pause button (pause is live on FLOWING).
        db_module.log_attempt(
            self.state.conn,
            trace_id="trace-h1",
            task_number=1,
            attempt=1,
            status="success",
            dest_host="127.0.0.1:19041",
            endpoint="127.0.0.1:19041",
            method="GET",
            cost_dollars=0.0,
            outcome="allowed",
            reason="",
        )
        self.panel_module = panel_module
        self._old_build = panel_module.CONSUMER_BUILD
        panel_module.set_consumer_build(False)
        self.addCleanup(panel_module.set_consumer_build, self._old_build)
        self._old_state = getattr(panel_module.app.state, "proxy_state", None)
        panel_module.app.state.proxy_state = self.state
        self.addCleanup(setattr, panel_module.app.state, "proxy_state", self._old_state)

    def _client(self):
        from fastapi.testclient import TestClient

        return TestClient(self.panel_module.app, raise_server_exceptions=False)

    def test_dev_runs_list_shows_save_journal_link(self):
        """H-1: GET / on the dev app shows the dev Runs list, with
        the Save-journal link. On the unfixed head the consumer
        handler shadows the dev one and the link is absent."""
        client = self._client()
        response = client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Save a copy of the journal", response.text)

    def test_dev_run_detail_shows_pause_form(self):
        """H-1: GET /runs/{trace_id} on the dev app shows the dev
        detail, with the inline Pause form. On the unfixed head the
        consumer handler shadows the dev one and the form is absent."""
        client = self._client()
        response = client.get("/runs/trace-h1")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Pause this Run", response.text)

    def test_dev_post_with_developer_tier_works(self):
        """H-2: in dev mode a POST with tier=developer to a shared
        route works (does not 404). The consumer app still 404s for
        the developer tier; the dev app must not, because the
        developer tier is a real tier there. Note: tier rides the
        query string (the forms put it in the action URL), not the
        form body."""
        client = self._client()
        response = client.post(
            "/runs/trace-h1/pause?tier=developer",
            data={},
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 303)
        self.assertTrue(self.state.is_paused("trace-h1"))

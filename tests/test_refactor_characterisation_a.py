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

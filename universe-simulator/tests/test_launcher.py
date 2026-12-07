"""Launcher: builds only fixed commands from validated values, guards its HTTP API, and stops the observatory
so the run is saved."""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

from tools import launcher as L

NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class TestLauncherCommands(unittest.TestCase):
    def test_commands_are_fixed_and_values_validated(self):
        """Rules: TOOL-LAUNCH-01. Each action becomes this Python running this project's own command with the typed
        values as separate arguments; text that is not a valid number or run name is refused rather than passed on,
        so nothing typed can reach a shell or become extra arguments."""
        self.assertEqual(L.build("headless", {"seed": "3", "days": "2.5"}),
                         [sys.executable, "-m", "worldsim", "headless", "--seed", "3", "--days", "2.5"])
        self.assertEqual(L.build("headless", {"seed": 1, "days": 7, "from_origins": True, "myr": "300"})[-2:],
                         ["--from-origins", "300.0"])
        obs = L.build("observatory", {"run": "my_world-2", "seed": "5", "port": "8800"})
        self.assertEqual(obs[:4], [sys.executable, "-m", "worldsim", "run"])
        self.assertIn("--stop-on-stdin", obs)
        self.assertEqual(obs[obs.index("--run") + 1], "my_world-2")
        self.assertEqual(L.build("acceptance", {"quick": True})[-1], "--quick")
        self.assertNotIn("--quick", L.build("acceptance", {"quick": False}))
        self.assertEqual(L.build("probe", {"days": "7", "compare": True})[-1],
                         os.path.join("docs", "runs", "determinism_probe_linux.txt"))
        for action in ("setup", "verify", "headless", "acceptance", "probe", "long_runs", "origins", "observatory"):
            cmd = L.build(action, {"run": "x"})
            self.assertEqual(cmd[0], sys.executable)
            self.assertTrue(all(isinstance(c, str) for c in cmd))
        bad = [("observatory", {"run": "a;rm -rf /"}), ("observatory", {"run": "../etc"}), ("observatory", {"run": ""}),
               ("observatory", {"run": "x" * 41}), ("observatory", {"run": "ok", "port": "80"}),
               ("headless", {"days": "7; del *"}), ("headless", {"days": "nan"}), ("headless", {"days": "inf"}),
               ("headless", {"days": "0"}), ("headless", {"days": "-1"}), ("headless", {"days": "4000"}),
               ("headless", {"seed": "1 --days 9"}), ("headless", {"seed": True}),
               ("headless", {"from_origins": True, "myr": "6000"}), ("long_runs", {"jobs": "0"}),
               ("probe", {"days": "1e9"}), ("rm", {}), ("headless", ["not", "a", "dict"])]
        for action, p in bad:
            with self.assertRaises(ValueError, msg=(action, p)):
                L.build(action, p)

    def test_finds_firefox_where_windows_installs_it_and_opens_the_url(self):
        """Rules: TOOL-LAUNCH-01. Firefox is found on the PATH or in its Windows install folder, and the URL is
        handed to it as a single argument; with no Firefox the default browser is used instead."""
        d = tempfile.mkdtemp()
        try:
            exe = os.path.join(d, "Mozilla Firefox", "firefox.exe")
            os.makedirs(os.path.dirname(exe))
            open(exe, "w").close()
            with mock.patch.object(L.shutil, "which", return_value=None), \
                    mock.patch.dict(os.environ, {"ProgramFiles": d}, clear=False):
                self.assertEqual(L.find_firefox(), exe)
            if os.name == "nt":
                self.skipTest("the fake browser below is a shell script")
            got = os.path.join(d, "args.txt")

            def read():
                if not os.path.exists(got):
                    return ""
                with open(got) as f:
                    return f.read()
            fake = os.path.join(d, "firefox")
            with open(fake, "w") as f:
                f.write(f"#!/bin/sh\nprintf '%s\\n' \"$@\" > {got}\n")
            os.chmod(fake, 0o755)
            logs = []
            with mock.patch.object(L, "find_firefox", return_value=fake):
                L.open_url("http://127.0.0.1:1/#/cosmos", "firefox", logs.append)
            for _ in range(50):
                if read():
                    break
                time.sleep(0.05)
            self.assertEqual(read().splitlines(), ["http://127.0.0.1:1/#/cosmos"])
            with mock.patch.object(L, "find_firefox", return_value=None), mock.patch.object(L.webbrowser, "open") as wb:
                L.open_url("http://127.0.0.1:1/", "firefox", logs.append)
                wb.assert_called_once_with("http://127.0.0.1:1/")
            self.assertTrue(any("not found" in m for m in logs))
        finally:
            shutil.rmtree(d, ignore_errors=True)


class TestExistingRuns(unittest.TestCase):
    def setUp(self):
        self.names = [f"lt_plain_{os.getpid()}", f"lt_orig_{os.getpid()}"]
        for n, cfg in zip(self.names, [{"mode": "inhabited"},
                                      {"mode": "inhabited", "origins": {"origins_t_myr": 300.0, "origins_seed": 1}}]):
            os.makedirs(os.path.join(L.DATA, n, "branches"), exist_ok=True)
            with open(os.path.join(L.DATA, n, "manifest.json"), "w", encoding="utf-8") as f:
                json.dump({"seed": 1, "config": cfg}, f)

    def tearDown(self):
        for n in self.names:
            shutil.rmtree(os.path.join(L.DATA, n), ignore_errors=True)

    def test_explains_a_refused_setup_before_starting(self):
        """Rules: TOOL-LAUNCH-01, ORIG-BRIDGE-01. An existing world's star cannot change. Asking for origins under an
        ordinary run's name, or different origins values, is refused before anything starts, with the reason and a
        free name to use instead; the run's own settings continue it, with a note when a typed seed is ignored."""
        plain, orig = self.names
        with self.assertRaisesRegex(ValueError, r"ordinary Sun-like star.*'origins-300'"):
            L.preflight({"run": plain, "seed": 1, "from_origins": True, "myr": 300})
        with self.assertRaisesRegex(ValueError, r"300 million years, origins seed 1 and seed 1"):
            L.preflight({"run": orig, "seed": 1, "from_origins": True, "myr": 1000})
        with self.assertRaises(ValueError):
            L.preflight({"run": orig, "seed": 2, "from_origins": True, "myr": 300})
        self.assertIsNone(L.preflight({"run": orig, "seed": 1, "from_origins": True, "myr": "300"}))
        self.assertIsNone(L.preflight({"run": plain, "seed": 1}))
        self.assertIn("own seed 1", L.preflight({"run": plain, "seed": 7}))
        self.assertIn("own star from origins", L.preflight({"run": orig, "seed": 1}))
        self.assertIsNone(L.preflight({"run": "lt_does_not_exist_x", "seed": 1, "from_origins": True}))
        app = L.Launcher(browser="none")
        with self.assertRaises(ValueError):
            app.start_observatory({"run": plain, "seed": 1, "from_origins": True, "myr": 300})
        self.assertIsNone(app.obs)
        listed = {r["name"]: r for r in app.runs()}
        self.assertIsNone(listed[plain]["origins"])
        self.assertEqual(listed[orig]["origins"], {"myr": 300.0, "seed": 1})

    def test_engine_refusal_is_one_line_not_a_traceback(self):
        """Rules: TOOL-LAUNCH-01, ORIG-BRIDGE-01. Started by hand, the same refusal prints the engine's reason in one
        line and exits with code 1, without a traceback."""
        from worldsim.engine import Engine
        run = f"lt_engine_{os.getpid()}"
        try:
            e = Engine(L.DATA, run, seed=1)
            e.save_checkpoint("autosave")
            del e
            r = subprocess.run([sys.executable, "-m", "worldsim", "run", "--run", run, "--port", str(free_port()),
                                "--from-origins", "300"], cwd=L.ROOT, capture_output=True, text=True, timeout=180)
            text = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, text)
            self.assertIn(f"worldsim: run '{run}' already exists with a different star_system", text)
            self.assertIn("Could not start the observatory", text)
            self.assertNotIn("Traceback", text)
        finally:
            shutil.rmtree(os.path.join(L.DATA, run), ignore_errors=True)


class TestLauncherHttp(unittest.TestCase):
    def setUp(self):
        self.app = L.Launcher(browser="none")
        self.box = [0]
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), L.make_handler(self.app, "tok", self.box, lambda: None))
        self.box[0] = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.box[0]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.app.stop_task()
        self.app.stop_observatory(wait=True)
        self.httpd.shutdown()
        self.httpd.server_close()

    def req(self, path, body=None, headers=None):
        h = {"X-Launcher-Token": "tok", **(headers or {})}
        data = None if body is None else json.dumps(body).encode()
        r = urllib.request.Request(self.base + path, data=data, headers=h, method="GET" if body is None else "POST")
        try:
            with NO_PROXY.open(r, timeout=10) as resp:
                return resp.status, json.loads(resp.read() or b"null") if path.startswith("/api") else resp.read()
        except urllib.error.HTTPError as e:
            code = e.code
            e.close()
            return code, None

    def wait_state(self, pred, timeout=120):
        end = time.time() + timeout
        s = None
        while time.time() < end:
            s = self.req("/api/state")[1]
            if pred(s):
                return s
            time.sleep(0.2)
        self.fail(f"timed out; last state {s}")

    def test_api_needs_token_same_origin_and_own_host(self):
        """Rules: TOOL-LAUNCH-01. The page carries the session token; the API refuses a missing or wrong token, another
        origin, and a request naming another host (DNS rebinding); a bad value is refused with its reason."""
        code, page = self.req("/", headers={"X-Launcher-Token": ""})
        self.assertEqual(code, 200)
        self.assertIn(b'content="tok"', page)
        self.assertEqual(self.req("/api/state", headers={"X-Launcher-Token": "nope"})[0], 403)
        self.assertEqual(self.req("/api/start", {"action": "setup"}, {"X-Launcher-Token": ""})[0], 403)
        self.assertEqual(self.req("/api/start", {"action": "setup"}, {"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.req("/api/state", headers={"Host": f"evil.example:{self.box[0]}"})[0], 421)
        self.assertEqual(self.req("/api/start", {"action": "setup"}, {"Host": f"evil.example:{self.box[0]}"})[0], 421)
        self.assertEqual(self.req("/api/start", {"action": "headless", "params": {"days": "x"}})[0], 400)
        self.assertEqual(self.req("/api/start", {"action": "observatory", "params": {"run": "a"}})[0], 400)
        self.assertIsNone(self.app.task)

    def test_runs_a_command_and_streams_its_output(self):
        """Rules: TOOL-LAUNCH-01. A headless run started from the launcher finishes with exit code 0 and its output,
        including the event count, reaches the page; a second command cannot start while one runs."""
        code, _ = self.req("/api/start", {"action": "headless", "params": {"seed": "1", "days": "0.25"}})
        self.assertEqual(code, 200)
        self.assertEqual(self.req("/api/start", {"action": "setup", "params": {}})[0], 400)
        s = self.wait_state(lambda s: s["task"] and not s["task"]["running"] and s["task"]["exit"] is not None)
        self.assertEqual(s["task"]["exit"], 0)
        text = "\n".join(l["text"] for l in self.req("/api/state?since=0")[1]["lines"])
        self.assertIn("$ python -m worldsim headless --seed 1 --days 0.25", text)
        self.assertIn('"events"', text)
        self.assertIn('"portable_hash"', text)

    def test_observatory_starts_and_stop_saves_the_run(self):
        """Rules: TOOL-LAUNCH-01, SAVE-FORMAT-01. The launcher starts the observatory, learns its address when it is
        ready, and "Stop and save" ends it the way Ctrl+C does: exit code 0 and a saved state on disk."""
        run = f"launchertest_{os.getpid()}"
        root = os.path.join(L.DATA, run)
        try:
            port = free_port()
            code, _ = self.req("/api/observatory/start", {"params": {"run": run, "seed": "1", "port": str(port), "view": "cosmos"}})
            self.assertEqual(code, 200)
            s = self.wait_state(lambda s: s["observatory"] and s["observatory"]["url"])
            self.assertEqual(s["observatory"]["url"], f"http://127.0.0.1:{port}/#/cosmos")
            self.assertTrue(s["observatory"]["running"])
            with NO_PROXY.open(f"http://127.0.0.1:{port}/api/status", timeout=10) as r:
                self.assertEqual(r.status, 200)
            self.assertIn(run, [r["name"] for r in s["runs"]])
            self.assertEqual(self.req("/api/observatory/stop", {})[0], 200)
            s = self.wait_state(lambda s: not s["observatory"]["running"] and s["observatory"]["exit"] is not None, 60)
            self.assertEqual(s["observatory"]["exit"], 0)
            self.assertTrue(os.path.exists(os.path.join(root, "branches", "main", "latest.json.gz")))
            text = "\n".join(l["text"] for l in self.req("/api/state?since=0")[1]["lines"])
            self.assertIn(f"Run '{run}' was saved", text)
        finally:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

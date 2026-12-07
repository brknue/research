"""Observatory server (rules OBS-*, SEC-HTTP-01).

* Binds 127.0.0.1 only.
* GET /api/<read command>  -> forwarded to the engine; cannot change a world.
* POST /api/control        -> requires the per-session control token (embedded
  in the served page) and a same-origin request. Other local web pages cannot
  read the token, so they cannot drive the simulation.
* Static files: a fixed allow-list from observatory/.
* Research register: parsed here from research/evidence.toml with tomllib;
  the engine process never reads research files.
"""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import threading
import tomllib
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

from . import sandbox
from .engine_main import READ_CMDS, CONTROL_CMDS

PKG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC = {"/": ("index.html", "text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/app.css": ("app.css", "text/css; charset=utf-8"), "/map.js": ("map.js", "text/javascript; charset=utf-8"),
          "/cosmos.js": ("cosmos.js", "text/javascript; charset=utf-8")}


class EngineClient:
    def __init__(self, data, run, seed, use_sandbox=True, origins=None, scenario=None):
        os.makedirs(data, exist_ok=True)
        py = sys.executable
        code = (f"import sys; sys.path.insert(0, {PKG_ROOT!r}); import worldsim.engine_main as m; "
                f"m.main(sys.argv[1:])")
        cmd = [py, "-I", "-c", code, "--data", os.path.abspath(data), "--run", run, "--seed", str(seed),
               "--package-root", PKG_ROOT]
        if origins:
            cmd += ["--from-origins-myr", repr(float(origins["myr"])), "--origins-seed", str(int(origins["seed"]))]
        if scenario:
            cmd += ["--scenario", str(scenario)]
        self.layers = []
        if use_sandbox:
            prefix, self.layers = sandbox.os_isolation_command(py, data, PKG_ROOT)
            if "unprivileged_user" in self.layers:
                for root, dirs, files in os.walk(data):
                    os.chown(root, 65534, 65534)
                    for f in files:
                        os.chown(os.path.join(root, f), 65534, 65534)
            cmd = prefix + cmd
        else:
            cmd.append("--no-guard")
        self.cmd = cmd
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=sandbox.clean_env(),
                                     cwd="/", bufsize=0)
        self.lock = threading.Lock()
        self.n = 0
        first = self.proc.stdout.readline()
        if not first:
            raise RuntimeError("the engine stopped before it was ready (its reason is printed above)")
        self.ready = json.loads(first)

    def call(self, cmd, args=None):
        with self.lock:
            self.n += 1
            self.proc.stdin.write((json.dumps({"id": self.n, "cmd": cmd, "args": args or {}}) + "\n").encode())
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("engine stopped")
        return json.loads(line)

    def close(self):
        try:
            self.call("shutdown")
        except Exception:  # noqa: BLE001
            pass
        return self.proc.wait(timeout=30)


def load_research(root):
    path = os.path.join(root, "research", "evidence.toml")
    if not os.path.exists(path):
        return {"entries": []}
    with open(path, "rb") as f:
        return tomllib.load(f)


def make_handler(client: EngineClient, token: str, research: dict, port: int):
    obs = os.path.join(PKG_ROOT, "observatory")

    class H(BaseHTTPRequestHandler):
        server_version = "worldsim-observatory"

        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            if isinstance(body, (dict, list)):
                body = json.dumps(body, default=str).encode()
            elif isinstance(body, str):
                body = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'; "
                                                        "connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def _host_ok(self):
            # DNS rebinding: a hostile site that points its own name at 127.0.0.1 would send its name as Host.
            return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

        def do_GET(self):
            if not self._host_ok():
                return self._send(421, {"ok": False, "error": "unexpected Host header"})
            u = urlparse(self.path)
            if u.path in STATIC:
                fn, ctype = STATIC[u.path]
                with open(os.path.join(obs, fn), "rb") as f:
                    body = f.read()
                if fn == "index.html":
                    body = body.replace(b"__CONTROL_TOKEN__", token.encode())
                return self._send(200, body, ctype)
            if u.path == "/api/research":
                return self._send(200, research)
            if u.path.startswith("/api/"):
                cmd = u.path[5:]
                if cmd not in READ_CMDS:
                    return self._send(404, {"ok": False, "error": "unknown read command"})
                args = {k: v[0] for k, v in parse_qs(u.query).items()}
                return self._send(200, client.call(cmd, args))
            self._send(404, {"ok": False, "error": "not found"})

        def do_POST(self):
            if not self._host_ok():
                return self._send(421, {"ok": False, "error": "unexpected Host header"})
            u = urlparse(self.path)
            if u.path != "/api/control":
                return self._send(404, {"ok": False, "error": "not found"})
            origin = self.headers.get("Origin")
            if origin not in (None, f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
                return self._send(403, {"ok": False, "error": "cross-origin control refused"})
            if not secrets.compare_digest(self.headers.get("X-Control-Token", ""), token):
                return self._send(403, {"ok": False, "error": "control token missing or wrong"})
            n = int(self.headers.get("Content-Length", "0") or 0)
            if n > 65536:
                return self._send(413, {"ok": False, "error": "request too large"})
            try:
                req = json.loads(self.rfile.read(n) or b"{}")
            except json.JSONDecodeError:
                return self._send(400, {"ok": False, "error": "bad json"})
            if not isinstance(req, dict) or req.get("cmd") not in CONTROL_CMDS - {"shutdown"}:
                return self._send(400, {"ok": False, "error": "unknown control command"})
            return self._send(200, client.call(req["cmd"], req.get("args") or {}))

    return H


def serve(data="data", run="default", seed=1, port=8765, use_sandbox=True, origins=None, stop_on_stdin=False,
          scenario=None):
    client = EngineClient(data, run, seed, use_sandbox, origins, scenario)
    token = secrets.token_urlsafe(24)
    research = load_research(PKG_ROOT)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(client, token, research, port))
    st = client.ready.get("selftest", {})
    print(f"Observatory: http://127.0.0.1:{port}/   (engine isolation layers: {', '.join(client.layers) or 'none'})")
    print("Engine self-test (observed):", json.dumps({k: v for k, v in st.items() if k != 'rlimits'}))
    if client.ready.get("recovered"):
        r = client.ready["recovered"]
        print(f"Note: run {run!r} had stopped without saving. Resumed from its newest valid keyframe "
              f"(simulated minute {r['from_keyframe_t']}); the world replays the minutes after it exactly as before.")
    if stop_on_stdin:
        # For a launcher program (rule TOOL-LAUNCH-01): the line "stop" (or end of input) on stdin stops the server the same way
        # Ctrl+C does, so the run is saved. Ctrl+C is unreliable to send to another process on Windows.
        def watch():
            for line in sys.stdin:
                if line.strip() == "stop":
                    break
            threading.Thread(target=httpd.shutdown, daemon=True).start()
        threading.Thread(target=watch, daemon=True).start()
    sys.stdout.flush()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        code = client.close()
        if code == 0:
            print(f"Stopped. Run {run!r} was saved; run the same command again to continue it.")
        else:
            print(f"Stopped. The engine exited with code {code} without confirming a save; the next start "
                  "resumes from the newest keyframe.")

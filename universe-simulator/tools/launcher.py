"""Launcher: a local page that runs the simulator's commands for you (rule TOOL-LAUNCH-01).

    python tools/launcher.py            (Windows: double-click Start-Simulator.bat)

It opens a page in Firefox (or the default browser if Firefox is not found). There you type the seed, number
of days, run name and so on, press a button, and watch the output. "Start and open" starts the observatory and
opens it in Firefox when it is ready; "Stop and save" stops it the same way Ctrl+C does, so the run is saved.

Safety:
* Binds 127.0.0.1 only and accepts only Host headers for this address (no DNS rebinding).
* Every API call needs a per-session token that only the launcher's own page receives; other web pages
  cannot read it, and cross-origin requests are refused.
* Only a fixed list of commands can run: each is built from validated numbers and names as an argument list
  (no shell), always this Python running this project's own scripts. Nothing typed into the page is ever
  executed as code or passed to a shell.
* The launcher is a host tool. Inhabitants of a world cannot reach it: the engine has no network access.
Standard library only.
"""
from __future__ import annotations

import json
import math
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(ROOT, "tools", "launcher_ui")
DATA = os.path.join(ROOT, "data")
PY = sys.executable
NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")   # same rule as the engine's run names
MAX_ORIGINS_MYR = 5000.0                          # same limit as worldsim.astro.bridge
MAX_LINES = 4000
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/launcher.js": ("launcher.js", "text/javascript; charset=utf-8"),
          "/launcher.css": ("launcher.css", "text/css; charset=utf-8")}
URL_RE = re.compile(r"Observatory: (http://127\.0\.0\.1:\d+/)")


# ------------------------------------------------------------------ validation and commands
def _int(p, k, lo, hi, default=None):
    v = p.get(k, default)
    if isinstance(v, str) and re.fullmatch(r"-?\d+", v.strip()):
        v = int(v.strip())
    if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
        raise ValueError(f"{k} must be a whole number from {lo} to {hi}")
    return v


def _num(p, k, lo, hi, default=None):
    v = p.get(k, default)
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{k} must be a number from {lo:g} to {hi:g}") from None
    if not math.isfinite(v) or not lo < v <= hi:
        raise ValueError(f"{k} must be a number above {lo:g} and at most {hi:g}")
    return v


def _flag(p, k):
    return p.get(k) in (True, "true", "on", "1", 1)


def _name(p, k="run"):
    v = str(p.get(k, "")).strip()
    if not NAME_RE.match(v):
        raise ValueError(f"{k} name must be 1-40 letters, digits, - or _")
    return v


def _origins(p, seed):
    if not _flag(p, "from_origins"):
        return []
    myr = _num(p, "myr", 0, MAX_ORIGINS_MYR, 300)
    out = ["--from-origins", repr(myr)]
    if str(p.get("origins_seed", "")).strip():
        out += ["--origins-seed", str(_int(p, "origins_seed", 0, 2**31 - 1))]
    return out


def build(action: str, p: dict) -> list:
    """The argument list for one launcher action, from validated values. Raises ValueError on bad input."""
    if not isinstance(p, dict):
        raise ValueError("parameters must be an object")
    ws = [PY, "-m", "worldsim"]
    if action == "setup":
        return ws + ["setup"]
    if action == "verify":
        return ws + ["verify"]
    if action == "headless":
        seed = _int(p, "seed", 0, 2**31 - 1, 1)
        return ws + ["headless", "--seed", str(seed), "--days", repr(_num(p, "days", 0, 3650, 7))] + _origins(p, seed)
    if action == "acceptance":
        return [PY, os.path.join("tools", "acceptance.py")] + (["--quick"] if _flag(p, "quick") else [])
    if action == "probe":
        cmd = [PY, os.path.join("tools", "determinism_probe.py"), "--days", str(_int(p, "days", 1, 60, 7))]
        if _flag(p, "compare"):
            cmd += ["--compare", os.path.join("docs", "runs", "determinism_probe_linux.txt")]
        return cmd
    if action == "long_runs":
        cmd = [PY, os.path.join("tools", "long_runs.py"), "--jobs", str(_int(p, "jobs", 1, 64, 4))]
        if str(p.get("days", "")).strip():
            cmd += ["--days", str(_int(p, "days", 1, 3650))]
        return cmd
    if action == "origins":
        return ws + ["origins", "--seed", str(_int(p, "seed", 0, 2**31 - 1, 1)),
                     "--myr", repr(_num(p, "myr", 0, MAX_ORIGINS_MYR, 1000))]
    if action == "observatory":
        seed = _int(p, "seed", 0, 2**31 - 1, 1)
        return ws + ["run", "--seed", str(seed), "--run", _name(p), "--port", str(_int(p, "port", 1024, 65535, 8765)),
                     "--stop-on-stdin"] + _origins(p, seed)
    raise ValueError(f"unknown action {action!r}")


def shown(cmd: list) -> str:
    """The command as a person would type it (for the output pane only; never executed)."""
    return " ".join(["python"] + [c if re.fullmatch(r"[\w.:/\\-]+", c) else json.dumps(c) for c in cmd[1:]])


# ------------------------------------------------------------------ existing runs
def describe_run(name: str) -> dict | None:
    """What an existing run was made with, from its manifest: the seed and, for a run from origins, the origins
    time and seed. None if there is no such run."""
    path = os.path.join(DATA, name, "manifest.json")
    if not NAME_RE.match(name) or not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
        o = (m.get("config") or {}).get("origins")
        return {"name": name, "seed": int(m.get("seed", 1)),
                "origins": {"myr": float(o["origins_t_myr"]), "seed": int(o["origins_seed"])} if o else None}
    except (OSError, ValueError, KeyError, TypeError):
        return {"name": name, "seed": None, "origins": None, "unreadable": True}


def free_name(base: str) -> str:
    name, i = base, 2
    while os.path.exists(os.path.join(DATA, name)):
        name, i = f"{base}-{i}", i + 1
    return name


def preflight(params: dict) -> str | None:
    """Explain, before starting, why an existing run would refuse the requested setup (the engine never replaces
    a world's history). Returns a note for the output when the run will simply continue, else None."""
    run = _name(params)
    have = describe_run(run)
    if have is None or have.get("unreadable"):
        return None
    seed = _int(params, "seed", 0, 2**31 - 1, 1)
    want_origins = _flag(params, "from_origins")
    if want_origins:
        myr = _num(params, "myr", 0, MAX_ORIGINS_MYR, 300)
        oseed = _int(params, "origins_seed", 0, 2**31 - 1) if str(params.get("origins_seed", "")).strip() else seed
        o = have["origins"]
        if o is None:
            raise ValueError(f"Run '{run}' already exists as a world around an ordinary Sun-like star, so it cannot "
                             f"be switched to a star from origins. Use a new run name, for example "
                             f"'{free_name(f'origins-{int(myr)}')}', or untick origins to continue '{run}'.")
        if abs(o["myr"] - myr) > 1e-6 or (o["seed"], have["seed"]) != (oseed, seed):
            raise ValueError(f"Run '{run}' was made from origins with {o['myr']:g} million years, origins seed "
                             f"{o['seed']} and seed {have['seed']}. Use those values to continue it, or a new run "
                             f"name, for example '{free_name(f'origins-{int(myr)}')}', for a new world.")
        return None
    if have["origins"]:
        return (f"[launcher] run '{run}' continues with its own star from origins "
                f"({have['origins']['myr']:g} million years)")
    if have["seed"] is not None and have["seed"] != seed:
        return f"[launcher] run '{run}' continues with its own seed {have['seed']} (the seed box is only used for new runs)"
    return None


# ------------------------------------------------------------------ browser
def find_firefox() -> str | None:
    found = shutil.which("firefox")
    if found:
        return found
    cands = []
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA", "ProgramW6432"):
        base = os.environ.get(var)
        if base:
            cands.append(os.path.join(base, "Mozilla Firefox", "firefox.exe"))
    cands += ["/Applications/Firefox.app/Contents/MacOS/firefox", "/usr/lib/firefox/firefox", "/snap/bin/firefox"]
    return next((c for c in cands if os.path.isfile(c)), None)


def open_url(url: str, browser: str, log) -> None:
    if browser == "none":
        return
    ff = find_firefox() if browser == "firefox" else None
    if ff:
        try:
            subprocess.Popen([ff, url], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            log(f"[launcher] opened {url} in Firefox")
            return
        except OSError as e:
            log(f"[launcher] Firefox could not be started ({e}); using the default browser")
    elif browser == "firefox":
        log("[launcher] Firefox was not found; using the default browser")
    webbrowser.open(url)
    log(f"[launcher] opened {url}")


# ------------------------------------------------------------------ processes and output
class Launcher:
    def __init__(self, browser="firefox"):
        self.browser = browser
        self.lock = threading.Lock()
        self.lines = []          # (seq, source, text)
        self.seq = 0
        self.task = None         # {"action", "proc", "cmd", "started", "exit"}
        self.obs = None          # {"proc", "url", "run", "view", "exit"}

    def log(self, text, source="launcher"):
        with self.lock:
            for t in str(text).splitlines() or [""]:
                self.seq += 1
                self.lines.append((self.seq, source, t))
            del self.lines[:-MAX_LINES]

    def _env(self):
        env = dict(os.environ)
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        return env

    def _spawn(self, cmd, stdin=None):
        kw = {}
        if os.name == "nt":
            kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP   # Ctrl+C in the launcher window stays ours
        return subprocess.Popen(cmd, cwd=ROOT, env=self._env(), stdin=stdin or subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                errors="replace", bufsize=1, **kw)

    def start_task(self, action, params):
        if action == "observatory":
            raise ValueError("use the observatory section to start the observatory")
        cmd = build(action, params)
        with self.lock:
            if self.task and self.task["proc"].poll() is None:
                raise ValueError(f"'{self.task['action']}' is still running; stop it or wait")
        self.log(f"$ {shown(cmd)}", "task")
        proc = self._spawn(cmd)
        t = {"action": action, "proc": proc, "cmd": shown(cmd), "started": time.time(), "exit": None}
        with self.lock:
            self.task = t
        threading.Thread(target=self._pump, args=(t, "task"), daemon=True).start()
        return {"ok": True, "cmd": t["cmd"]}

    def start_observatory(self, params):
        cmd = build("observatory", params)
        note = preflight(params)
        view = "cosmos" if params.get("view") == "cosmos" else "map"
        with self.lock:
            if self.obs and self.obs["proc"].poll() is None:
                raise ValueError(f"the observatory for run '{self.obs['run']}' is already running; stop it first")
        self.log(f"$ {shown(cmd)}", "observatory")
        if note:
            self.log(note, "observatory")
        proc = self._spawn(cmd, stdin=subprocess.PIPE)
        o = {"proc": proc, "url": None, "run": params.get("run"), "view": view, "exit": None, "cmd": shown(cmd)}
        with self.lock:
            self.obs = o
        threading.Thread(target=self._pump, args=(o, "observatory"), daemon=True).start()
        return {"ok": True, "cmd": o["cmd"]}

    def _pump(self, rec, source):
        for line in rec["proc"].stdout:
            line = line.rstrip("\n")
            self.log(line, source)
            if source == "observatory" and rec["url"] is None:
                m = URL_RE.search(line)
                if m:
                    rec["url"] = m.group(1) + ("#/cosmos" if rec["view"] == "cosmos" else "#/map")
                    open_url(rec["url"], self.browser, self.log)
        rec["exit"] = rec["proc"].wait()
        self.log(f"[launcher] {'observatory' if source == 'observatory' else rec['action']} finished "
                 f"(exit code {rec['exit']})", source)

    def stop_task(self):
        t = self.task
        if t and t["proc"].poll() is None:
            t["proc"].terminate()
            self.log(f"[launcher] stopping {t['action']}", "task")

    def stop_observatory(self, wait=False):
        o = self.obs
        if not o or o["proc"].poll() is not None:
            return
        self.log("[launcher] stopping the observatory and saving the run", "observatory")
        try:
            o["proc"].stdin.write("stop\n")
            o["proc"].stdin.flush()
        except (OSError, ValueError):
            pass
        if wait:
            try:
                o["proc"].wait(timeout=60)
            except subprocess.TimeoutExpired:
                o["proc"].terminate()

    def reopen(self):
        o = self.obs
        if not o or not o["url"] or o["proc"].poll() is not None:
            raise ValueError("the observatory is not running")
        open_url(o["url"], self.browser, self.log)
        return {"ok": True}

    def runs(self):
        try:
            names = sorted(n for n in os.listdir(DATA)
                           if NAME_RE.match(n) and os.path.isdir(os.path.join(DATA, n, "branches")))
        except OSError:
            names = []
        return [describe_run(n) or {"name": n, "seed": None, "origins": None} for n in names]

    def state(self, since):
        with self.lock:
            lines = [{"n": n, "src": s, "text": t} for n, s, t in self.lines if n > since]
            t, o = self.task, self.obs
        return {"lines": lines, "next": lines[-1]["n"] if lines else since,
                "task": t and {"action": t["action"], "cmd": t["cmd"], "running": t["proc"].poll() is None,
                               "exit": t["exit"], "seconds": round(time.time() - t["started"])},
                "observatory": o and {"running": o["proc"].poll() is None, "url": o["url"], "run": o["run"],
                                      "exit": o["exit"]},
                "runs": self.runs(), "firefox": bool(find_firefox()), "browser": self.browser}


# ------------------------------------------------------------------ HTTP
def make_handler(app: Launcher, token: str, port_box: list, stop_server):
    class H(BaseHTTPRequestHandler):
        server_version = "worldsim-launcher"

        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            if isinstance(body, (dict, list)):
                body = json.dumps(body).encode()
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
            port = port_box[0]
            return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

        def _token_ok(self):
            return secrets.compare_digest(self.headers.get("X-Launcher-Token", ""), token)

        def do_GET(self):
            if not self._host_ok():
                return self._send(421, {"ok": False, "error": "unexpected Host header"})
            u = urlparse(self.path)
            if u.path in STATIC:
                fn, ctype = STATIC[u.path]
                with open(os.path.join(UI, fn), "rb") as f:
                    body = f.read()
                if fn == "index.html":
                    body = body.replace(b"__LAUNCHER_TOKEN__", token.encode())
                return self._send(200, body, ctype)
            if u.path == "/api/state":
                if not self._token_ok():
                    return self._send(403, {"ok": False, "error": "token missing or wrong"})
                q = dict(x.split("=", 1) for x in u.query.split("&") if "=" in x)
                since = int(q["since"]) if q.get("since", "").isdigit() else 0
                return self._send(200, app.state(since))
            self._send(404, {"ok": False, "error": "not found"})

        def do_POST(self):
            if not self._host_ok():
                return self._send(421, {"ok": False, "error": "unexpected Host header"})
            port = port_box[0]
            if self.headers.get("Origin") not in (None, f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
                return self._send(403, {"ok": False, "error": "cross-origin request refused"})
            if not self._token_ok():
                return self._send(403, {"ok": False, "error": "token missing or wrong"})
            n = int(self.headers.get("Content-Length", "0") or 0)
            if n > 16384:
                return self._send(413, {"ok": False, "error": "request too large"})
            try:
                req = json.loads(self.rfile.read(n) or b"{}")
            except json.JSONDecodeError:
                return self._send(400, {"ok": False, "error": "bad json"})
            if not isinstance(req, dict):
                return self._send(400, {"ok": False, "error": "bad request"})
            path = urlparse(self.path).path
            try:
                if path == "/api/start":
                    return self._send(200, app.start_task(str(req.get("action")), req.get("params") or {}))
                if path == "/api/observatory/start":
                    return self._send(200, app.start_observatory(req.get("params") or {}))
                if path == "/api/observatory/stop":
                    app.stop_observatory()
                    return self._send(200, {"ok": True})
                if path == "/api/observatory/open":
                    return self._send(200, app.reopen())
                if path == "/api/stop":
                    app.stop_task()
                    return self._send(200, {"ok": True})
                if path == "/api/quit":
                    self._send(200, {"ok": True})
                    threading.Thread(target=stop_server, daemon=True).start()
                    return None
            except ValueError as e:
                return self._send(400, {"ok": False, "error": str(e)})
            self._send(404, {"ok": False, "error": "not found"})

    return H


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    browser = "firefox"
    if "--browser" in argv:
        browser = argv[argv.index("--browser") + 1]
        if browser not in ("firefox", "default", "none"):
            print("--browser must be firefox, default or none")
            return 2
    port = int(argv[argv.index("--port") + 1]) if "--port" in argv else 8760
    app = Launcher(browser)
    token = secrets.token_urlsafe(24)
    port_box = [port]
    httpd = None
    for p in range(port, port + 20):
        port_box[0] = p
        try:
            httpd = ThreadingHTTPServer(("127.0.0.1", p), make_handler(app, token, port_box, lambda: httpd.shutdown()))
            break
        except OSError:
            continue
    if httpd is None:
        print(f"no free port between {port} and {port + 19}")
        return 1
    url = f"http://127.0.0.1:{port_box[0]}/"
    print(f"Launcher: {url}   (close this window or press Ctrl+C to quit; a running observatory is saved first)",
          flush=True)
    open_url(url, browser, lambda m: print(m, flush=True))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        app.stop_task()
        app.stop_observatory(wait=True)
        print("Launcher stopped.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

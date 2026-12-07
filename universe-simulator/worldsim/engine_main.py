"""Engine process: JSON-lines protocol on stdin/stdout (rules SEC-PROTO-01, TIME-LOOP-01).

Started by the observatory server inside the sandbox. It owns the live world
and the playback clock. Requests are validated against a fixed command list;
read commands and control commands are distinct sets, and the server only
forwards control commands that carry the session's control token.
"""
from __future__ import annotations

import json
import os
import queue
import signal
import sys
import threading
import time

READ_CMDS = {"status", "universe", "cosmos", "settlement", "map", "person", "relationship", "perspective", "event", "events", "why",
             "manifest", "selftest", "branches"}
CONTROL_CMDS = {"pause", "resume", "set_speed", "step", "save", "restore", "branch_create", "branch_switch",
                "review_seek", "review_exit", "shutdown"}
MAX_LINE = 64 * 1024


def _int(args, k, lo=None, hi=None):
    v = args.get(k)
    if isinstance(v, str) and v.lstrip("-").isdigit():
        v = int(v)
    if not isinstance(v, int) or isinstance(v, bool):
        raise ValueError(f"{k} must be an integer")
    if (lo is not None and v < lo) or (hi is not None and v > hi):
        raise ValueError(f"{k} out of range")
    return v


def handle(engine, views, req, selftest_result):
    cmd = req.get("cmd")
    args = req.get("args") or {}
    if not isinstance(args, dict):
        raise ValueError("args must be an object")
    if cmd not in READ_CMDS | CONTROL_CMDS:
        raise ValueError("unknown command")
    w = engine.view_world()
    pid_ok = lambda k: _int(args, k) if _int(args, k) in w.people else (_ for _ in ()).throw(ValueError("no such person"))
    if cmd == "status":
        return engine.status()
    if cmd == "universe":
        return views.universe(w)
    if cmd == "settlement":
        return views.settlement(w)
    if cmd == "map":
        return views.living_map(w)
    if cmd == "cosmos":
        return engine.cosmos()
    if cmd == "person":
        return views.person(w, pid_ok("id"))
    if cmd == "relationship":
        return views.relationship(w, pid_ok("a"), pid_ok("b"))
    if cmd == "perspective":
        return views.perspective(w, pid_ok("id"))
    if cmd == "event":
        return views.event(w, _int(args, "id", 0))
    if cmd == "events":
        limit = _int(args, "limit", 1, 2000) if "limit" in args else 200
        kind = args.get("kind")
        actor = _int(args, "actor") if "actor" in args else None
        evs = w.log.events if actor is None else w.log.for_actor(actor, limit=100000)
        out = [e for e in (reversed(evs) if actor is None else evs) if not kind or e["kind"] == kind]
        return out[:limit]
    if cmd == "why":
        return views.why(w, pid_ok("a"), pid_ok("b"), _int(args, "since") if "since" in args else None)
    if cmd == "manifest":
        return w.manifest
    if cmd == "selftest":
        return selftest_result
    if cmd == "branches":
        return engine.branches()
    # control
    if cmd == "pause":
        engine.playback.paused = True
        return engine.status()
    if cmd == "resume":
        if engine.mode != "live":
            raise ValueError("in review mode: exit review to advance the live world")
        engine.playback.paused = False
        return engine.status()
    if cmd == "set_speed":
        v = args.get("speed")
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not (0.1 <= v <= 1_000_000):
            raise ValueError("speed must be between 0.1 and 1000000 simulated seconds per real second")
        engine.playback.requested = float(v)
        return engine.status()
    if cmd == "step":
        engine.step(_int(args, "minutes", 1, 1440) if "minutes" in args else 1)
        return engine.status()
    if cmd == "save":
        return engine.save_checkpoint(str(args.get("name", "")))
    if cmd == "restore":
        return engine.restore_checkpoint(str(args.get("name", "")))
    if cmd == "branch_create":
        ivs = args.get("interventions") or []
        if not isinstance(ivs, list) or len(ivs) > 10:
            raise ValueError("interventions must be a short list")
        allowed = {"set_edge": {"kind", "edge", "open", "steps"}, "infect": {"kind", "person"},
                   "give_glasses_off": {"kind", "person"}}
        for iv in ivs:
            if not isinstance(iv, dict) or iv.get("kind") not in allowed or set(iv) - allowed[iv["kind"]]:
                raise ValueError("unsupported intervention")
            if "edge" in iv and iv["edge"] not in engine.world.edges:
                raise ValueError("unknown edge")
            if "person" in iv and _int(iv, "person") not in engine.world.people:
                raise ValueError("unknown person")
        return engine.create_branch(str(args.get("name", "")), str(args.get("from_checkpoint", "")), ivs)
    if cmd == "branch_switch":
        return engine.switch_branch(str(args.get("name", "")))
    if cmd == "review_seek":
        return engine.review_seek(_int(args, "t", 0))
    if cmd == "review_exit":
        return engine.review_exit()
    if cmd == "shutdown":
        engine.flush_events()
        engine.save_checkpoint("autosave")
        raise SystemExit(0)


SCENARIOS = {"riverbend": "riverbend-0.1", "newcomers": "newcomers-0.1"}   # SCEN-SEED-01, SCEN-NEW-01


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--run", default="default")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--package-root", required=True)
    ap.add_argument("--no-guard", action="store_true")
    ap.add_argument("--from-origins-myr", type=float, default=None)
    ap.add_argument("--origins-seed", type=int, default=None)
    ap.add_argument("--scenario", choices=SCENARIOS, default=None)
    a = ap.parse_args(argv)
    # Ctrl+C in the terminal reaches every process in it, this one included (on Windows always). The server
    # owns the lifecycle: on Ctrl+C it sends "shutdown", and this process saves and exits. Ignoring SIGINT
    # here means the save is never cut off halfway.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    from . import sandbox
    os_layer = sandbox.os_probe()
    if not a.no_guard:
        sandbox.install_guard(a.data, a.package_root)
    st = sandbox.self_test(a.data)
    st["os_layer_before_guard"] = os_layer
    from .engine import Engine
    from . import views
    config = None
    if a.from_origins_myr is not None:
        # Computed inside the sandboxed process: only numbers cross the boundary.
        from .astro import bridge
        config = bridge.world_config(a.origins_seed if a.origins_seed is not None else a.seed,
                                     a.from_origins_myr, a.seed)
    if a.scenario:
        config = {**(config or {}), "scenario": SCENARIOS[a.scenario]}
    try:
        eng = Engine(a.data, a.run, a.seed, config)
    except (ValueError, OSError) as e:      # includes SaveError: a refusal, reported in one line
        sys.stderr.write(f"worldsim: {e}\n")
        sys.stderr.flush()
        sys.exit(2)
    out = sys.stdout
    out.write(json.dumps({"ready": True, "selftest": st, "recovered": eng.recovered}) + "\n")
    out.flush()
    last = time.monotonic()
    buf = b""
    # stdin is read on a thread: select() on a pipe works only on POSIX, a blocking read in a
    # thread works on Windows too. The queue is bounded so a flood of input cannot grow memory.
    fd = sys.stdin.fileno()
    inbox: queue.Queue = queue.Queue(maxsize=64)

    def _reader():
        while True:
            chunk = os.read(fd, 65536)
            inbox.put(chunk)
            if not chunk:
                return

    threading.Thread(target=_reader, name="stdin-reader", daemon=True).start()
    while True:
        try:
            chunk = inbox.get(timeout=0.02)
        except queue.Empty:
            chunk = None
        except KeyboardInterrupt:
            # Only if the platform delivered Ctrl+C despite SIG_IGN: save rather than lose the run.
            eng.flush_events()
            eng.save_checkpoint("autosave")
            return
        now = time.monotonic()
        dt, last = now - last, now
        eng.tick(dt, budget_s=0.04)
        if chunk is None:
            continue
        if not chunk:
            eng.flush_events()
            eng.save_checkpoint("autosave")
            return
        buf += chunk
        if len(buf) > MAX_LINE * 4:
            buf = b""
            continue
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            rid = None
            try:
                if len(line) > MAX_LINE:
                    raise ValueError("request too large")
                req = json.loads(line)
                if not isinstance(req, dict):
                    raise ValueError("request must be an object")
                rid = req.get("id")
                res = {"id": rid, "ok": True, "result": handle(eng, views, req, st)}
            except SystemExit:
                out.write(json.dumps({"id": rid, "ok": True, "result": "bye"}) + "\n")
                out.flush()
                return
            except Exception as e:  # noqa: BLE001 - errors are reported to the caller, never executed
                res = {"id": rid, "ok": False, "error": f"{type(e).__name__}: {str(e)[:300]}"}
            out.write(json.dumps(res, default=str) + "\n")
            out.flush()


if __name__ == "__main__":
    main()

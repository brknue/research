"""Command line: setup, run, verify, headless, reference, origins, acceptance."""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cmd_setup(a):
    ok = sys.version_info >= (3, 11)
    print(f"Python {platform.python_version()} ({'ok' if ok else 'needs 3.11 or newer'})")
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    print("No third-party packages are required. Data directory:", os.path.join(ROOT, "data"))
    from .world.world import World
    t0 = time.perf_counter()
    w = World(1)
    w.run_until(w.t + 60)
    print(f"Smoke run: one simulated hour in {time.perf_counter() - t0:.2f} s, {w.log.next_id} events. Setup complete.")
    return 0 if ok else 1


def cmd_run(a):
    from .server import serve
    origins = {"myr": a.from_origins, "seed": a.origins_seed if a.origins_seed is not None else a.seed} \
        if a.from_origins is not None else None
    try:
        serve(os.path.join(ROOT, "data"), a.run, a.seed, a.port, not a.no_sandbox, origins, a.stop_on_stdin,
              a.scenario)
    except RuntimeError as e:
        print(f"Could not start the observatory: {e}", flush=True)
        return 1


def cmd_headless(a):
    """Rendering disabled: advance the world directly, no observatory."""
    from .world.world import World
    from . import persist
    config, origin = None, None
    if a.from_origins is not None:
        from .astro import bridge
        config = bridge.world_config(a.origins_seed if a.origins_seed is not None else a.seed, a.from_origins, a.seed)
        o, st = config["origins"], config["star_system"]
        origin = {"origins_seed": o["origins_seed"], "origins_myr": o["origins_t_myr"], "planet": o["planet"],
                  "star_mass_msun": round(st["star_mass_msun"], 3), "a_au": round(st["a_au"], 3)}
    if a.scenario:
        from .engine_main import SCENARIOS
        config = {**(config or {}), "scenario": SCENARIOS[a.scenario]}
    w = World(a.seed, config)
    t0 = time.perf_counter()
    w.run_until(w.t + int(a.days * 1440))
    dt = time.perf_counter() - t0
    print(json.dumps({"seed": a.seed, "simulated_days": a.days, "origins": origin,
                      "year_days": round(w.star.year_days(), 2), "wall_s": round(dt, 2),
                      "speed_x": round(a.days * 86400 / dt), "events": w.log.next_id,
                      "state_hash": persist.state_hash(w),
                      "portable_hash": persist.portable_hash(w)}, indent=1))


def cmd_reference(a):
    from tools import reference_case
    return reference_case.main()


def cmd_origins(a):
    from tools import origins_report
    return origins_report.main(a.seed, a.myr, a.abiogenesis_rate)


def cmd_verify(a):
    r1 = subprocess.call([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", ".", "-v"], cwd=ROOT)
    r2 = subprocess.call([sys.executable, "tools/reference_case.py"], cwd=ROOT)
    r3 = subprocess.call([sys.executable, "tools/check_links.py"], cwd=ROOT)
    print(f"\nunit+integration tests: {'PASS' if r1 == 0 else 'FAIL'}; reference case: {'PASS' if r2 == 0 else 'FAIL'}; "
          f"research links: {'PASS' if r3 == 0 else 'FAIL'}")
    return 0 if r1 == r2 == r3 == 0 else 1


def cmd_acceptance(a):
    return subprocess.call([sys.executable, "tools/acceptance.py"] + (["--quick"] if a.quick else []), cwd=ROOT)


def main():
    ap = argparse.ArgumentParser(prog="python3 -m worldsim")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup")
    r = sub.add_parser("run")
    r.add_argument("--seed", type=int, default=1)
    r.add_argument("--from-origins", type=float, default=None, metavar="MYR",
                   help="take the star and planet from an origins run of this many Myr (planet chosen by --seed)")
    r.add_argument("--origins-seed", type=int, default=None, help="origins region seed (default: --seed)")
    r.add_argument("--run", default="default")
    r.add_argument("--scenario", choices=("riverbend", "newcomers"), default=None,
                   help="newcomers: five families who have never met (default: the riverbend village)")
    r.add_argument("--port", type=int, default=8765)
    r.add_argument("--no-sandbox", action="store_true")
    r.add_argument("--stop-on-stdin", action="store_true", help="stop and save when the line 'stop' arrives on stdin")
    h = sub.add_parser("headless")
    h.add_argument("--seed", type=int, default=1)
    h.add_argument("--from-origins", type=float, default=None, metavar="MYR",
                   help="take the star and planet from an origins run of this many Myr (planet chosen by --seed)")
    h.add_argument("--origins-seed", type=int, default=None, help="origins region seed (default: --seed)")
    h.add_argument("--days", type=float, default=7)
    h.add_argument("--scenario", choices=("riverbend", "newcomers"), default=None)
    sub.add_parser("reference")
    o = sub.add_parser("origins")
    o.add_argument("--seed", type=int, default=1)
    o.add_argument("--myr", type=float, default=1000)
    o.add_argument("--abiogenesis-rate", type=float, default=0.0)
    sub.add_parser("verify")
    ac = sub.add_parser("acceptance")
    ac.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    fn = globals()["cmd_" + a.cmd]
    sys.exit(fn(a) or 0)


if __name__ == "__main__":
    main()

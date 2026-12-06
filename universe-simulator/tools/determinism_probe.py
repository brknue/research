"""Compare determinism across machines (rule SIM-RNG-01).

Prints a short fingerprint that two machines can compare line by line:
  1. the floating-point results of the math functions the world uses, per function, on fixed inputs
     (the platform's maths library can differ in the last bit between operating systems);
  2. for seed 1, every 6 simulated hours for 7 days: the event count, the event chain and a hash per
     state section, so the first point and the part of the state where two machines diverge show up.

Usage:  python3 tools/determinism_probe.py [--days 7] [--compare docs/runs/determinism_probe_linux.txt]
With --compare it also reports which lines differ from a reference made on another machine.
Runs offline, writes nothing.
"""
from __future__ import annotations

import hashlib
import math
import os
import platform
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from worldsim import persist  # noqa: E402
from worldsim.world.world import World  # noqa: E402

FUNCS = {
    "exp": (math.exp, lambda i: (i - 500) / 37.0),
    "log": (math.log, lambda i: 1e-3 + i * 0.731),
    "log10": (math.log10, lambda i: 1e-3 + i * 0.731),
    "sqrt": (math.sqrt, lambda i: i * 0.917),
    "sin": (math.sin, lambda i: (i - 500) * 0.0371),
    "cos": (math.cos, lambda i: (i - 500) * 0.0371),
    "tan": (math.tan, lambda i: (i - 500) * 0.00297),
    "asin": (math.asin, lambda i: (i - 500) / 501.0),
    "acos": (math.acos, lambda i: (i - 500) / 501.0),
    "atan": (math.atan, lambda i: (i - 500) * 0.113),
    "atan2": (lambda x: math.atan2(x, 1.7 - x), lambda i: (i - 500) * 0.0113),
    "hypot": (lambda x: math.hypot(x, 3.3), lambda i: (i - 500) * 0.0791),
    "pow": (lambda x: x ** 0.6745, lambda i: 1e-3 + i * 0.731),
    "pow_frac": (lambda x: (1.0 + x) ** -0.35, lambda i: i * 0.0731),
    "erf": (math.erf, lambda i: (i - 500) * 0.0113),
}


def h(x) -> str:
    return hashlib.sha256(repr(x).encode()).hexdigest()[:12]


def math_fingerprint() -> dict:
    return {name: h([f(x(i)) for i in range(1000)]) for name, (f, x) in FUNCS.items()}


def main(argv):
    days = int(argv[argv.index("--days") + 1]) if "--days" in argv else 7
    lines = []
    out = lines.append
    out(f"python {platform.python_version()} on {platform.system()} {platform.machine()}")
    out("math " + " ".join(f"{k}={v}" for k, v in math_fingerprint().items()))
    w = World(1)
    t0 = w.t
    for step in range(1, days * 4 + 1):
        w.run_until(t0 + step * 360)
        s = persist.section_hashes(w)
        sec = " ".join(f"{k}={s[k][:8]}" for k in ("people", "sched", "streams", "env", "convs", "expectations",
                                                    "objects", "households", "orders"))
        out(f"h{step * 6:03d} ev={w.log.next_id} chain={w.log.chain[:10]} {sec}")
    out(f"state_hash {persist.state_hash(w)}")
    out(f"portable_hash {persist.portable_hash(w)}")
    # Finest split of the people section: which person, and which part of them.
    d = w.to_dict()["people"]
    for pid in sorted(d, key=lambda k: int(k)):
        p = d[pid]
        out(f"p{pid} " + " ".join(f"{k}={h(persist.canonical(p[k]))[:6]}" for k in sorted(p)))
    print("\n".join(lines))
    if "--compare" in argv:
        with open(argv[argv.index("--compare") + 1], encoding="utf-8") as f:
            ref = f.read().splitlines()
        print("\n--- comparison with", argv[argv.index("--compare") + 1], "(first line, the Python version, is skipped)")
        diffs = 0
        mine_by = {l.split()[0]: l for l in lines[1:]}
        ref_by = {l.split()[0]: l for l in ref[1:]}
        # Behaviour: the event count and event chain at every checkpoint (the chain covers every event's data).
        hs = [k for k in mine_by if k.startswith("h") and k in ref_by]
        same_beh = sum(1 for k in hs if mine_by[k].split()[1:3] == ref_by[k].split()[1:3])
        print(f"events: count and chain identical at {same_beh} of {len(hs)} checkpoints")
        for key, mine in mine_by.items():
            theirs = ref_by.get(key)
            if theirs is None:
                print(f"ONLY HERE {key} (the reference was made by an older probe)")
                continue
            if mine == theirs:
                continue
            diffs += 1
            a, b = mine.split(), theirs.split()
            parts = [f"{x.split('=')[0]}: {y.split('=')[-1]} here vs {x.split('=')[-1]} reference"
                     for x, y in zip(b, a) if x != y]
            print(f"DIFFERS {key}  " + "; ".join(parts))
        missing = [k for k in ref_by if k not in mine_by]
        if missing:
            print("only in the reference:", " ".join(missing))
        print("IDENTICAL to the reference" if diffs == 0 and not missing and len(mine_by) == len(ref_by)
              else f"{diffs} lines differ")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

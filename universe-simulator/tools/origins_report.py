"""Origins mode: run the bounded star-forming region and report what formed.

Usage:  python3 -m worldsim origins --seed 1 --myr 1000 [--abiogenesis-rate 0.0]
Writes data/origins/seed<seed>.json. The abiogenesis rate is a HYPOTHESIS
parameter (ORIG-LIFE-HYP-01); 0 (default) means life never starts.
"""
import collections
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from worldsim.astro.region import Region  # noqa: E402


def main(seed=1, myr=1000.0, rate=0.0):
    t0 = time.perf_counter()
    r = Region(seed, {"abiogenesis_rate_per_gyr": rate})
    steps = int(myr / r.p["dt_myr"])
    marks = {int(steps * f) for f in (0.01, 0.1, 0.25, 0.5, 1.0)}
    timeline = []
    for i in range(1, steps + 1):
        r.step()
        if i in marks:
            s = r.summary()
            timeline.append({k: s[k] for k in ("t_myr", "gas_msun", "stars_individual_alive", "stars_low_mass_cohorts",
                                               "planets", "planets_liquid_water", "planets_with_life")})
    s = r.summary()
    kinds = collections.Counter(e["kind"] for e in r.log.events)
    out = {"seed": seed, "simulated_myr": myr, "abiogenesis_rate_per_gyr": rate,
           "claim_labels": {"star formation": "simplified (eps_ff = 0.01 per free-fall time)",
                            "planets": "design placeholder (no formation physics)",
                            "life": "HYPOTHESIS, off unless the rate is > 0"},
           "region": {"radius_pc": s["radius_pc"], "t_ff_myr": s["t_ff_myr"]}, "timeline": timeline,
           "final": {k: v for k, v in s.items() if k not in ("budget",)}, "budget": s["budget"],
           "event_counts": dict(kinds), "wall_s": round(time.perf_counter() - t0, 2)}
    d = os.path.join(ROOT, "data", "origins")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f"seed{seed}.json")
    json.dump(out, open(path, "w", encoding="utf-8"), indent=1, default=str)
    print(json.dumps({k: out[k] for k in ("seed", "simulated_myr", "timeline", "wall_s")}, indent=1, default=str))
    print(f"mass budget max relative error {s['budget']['max_rel_mass_error']:.2e}; full report: {path}")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    sys.exit(main(int(a[0]) if a else 1, float(a[1]) if len(a) > 1 else 1000.0, float(a[2]) if len(a) > 2 else 0.0))

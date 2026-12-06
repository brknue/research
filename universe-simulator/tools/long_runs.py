"""Pre-registered long ordinary runs (docs/runs/LONG_preregistration.json).

Usage:  python3 tools/long_runs.py [--jobs 4] [--days N] [--out docs/runs]

Runs every pre-registered seed for the registered number of days with the default
configuration, samples the state at the end of each day, and evaluates measures M1-M8
exactly as registered. Raw per-seed samples go to <out>/long/seed_<n>.json.gz; the summary to
<out>/LONG_REPORT.json and <out>/LONG_REPORT.md. --days is only for smoke tests and marks the
report as not the registered run.
"""
from __future__ import annotations

import argparse
import collections
import gzip
import json
import math
import multiprocessing
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tools.acceptance import NOTABLE  # noqa: E402  same event kinds as acceptance G

PREREG = os.path.join(ROOT, "docs", "runs", "LONG_preregistration.json")
ENERGY_DEFICIT_KCAL, WATER_DEFICIT_L = 2500.0, 3.0


def run_seed(args):
    seed, days = args
    from worldsim import persist
    from worldsim.world.world import World
    t0 = time.perf_counter()
    w = World(seed)
    names = {pid: p["name"] for pid, p in w.people.items()}
    daily, weekly = [], []
    week_counts, seen = collections.Counter(), 0
    hash_day30 = None
    for day in range(1, days + 1):
        w.run_until(w.t + 1440)
        lg = w.log
        for e in lg.events[max(0, seen - lg.base):]:
            week_counts[e["kind"]] += 1
            week_counts["_all"] += 1
        seen = lg.next_id
        rel = {f"{names[pid]}->{names[int(k)]}": [round(r["resentment"], 4), round(r["affection"], 4)]
               for pid, p in w.people.items() for k, r in p["mind"].rel.items()}
        people = {}
        for pid, p in w.people.items():
            b, hh = p["body"], w.households[p["household"]]
            people[names[pid]] = {"energy_deficit": round(b.energy_kcal, 1), "water_deficit": round(b.water_l, 3),
                                  "ill": round(b.illness_severity(), 3), "hh_water_l": round(hh["water_l"], 1),
                                  "hh_food_kcal": round(hh["food_kcal"])}
        daily.append({"day": day, "rel": rel, "people": people, "well_l": round(w.env["well_l"]),
                      "garden_kcal": round(w.env["garden_kcal"]), "market_kcal": round(w.market_food_kcal)})
        if day % 7 == 0:
            weekly.append(dict(week_counts))
            week_counts = collections.Counter()
        if day == 30:
            hash_day30 = persist.state_hash(w)
    counts = w.log.kind_counts
    rss = None
    try:
        import resource
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    except ImportError:          # not on Windows
        pass
    return {"seed": seed, "days": days, "wall_s": round(time.perf_counter() - t0, 1), "events": w.log.next_id,
            "peak_rss_mb": rss, "events_in_memory_at_end": len(w.log.events),
            "counts": {k: counts.get(k, 0) for k in NOTABLE}, "weekly": weekly, "daily": daily,
            "hash_day30": hash_day30, "state_hash": persist.state_hash(w)}


def hash_at_30_in_new_process(seed):
    code = ("import sys; sys.path.insert(0, %r); from worldsim.world.world import World; from worldsim import persist;"
            "w = World(%d); w.run_until(w.t + 30 * 1440); print(persist.state_hash(w))") % (ROOT, seed)
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8",
                          check=True).stdout.strip()


def slope(ys):
    n = len(ys)
    xm, ym = (n - 1) / 2, sum(ys) / n
    den = sum((i - xm) ** 2 for i in range(n))
    return sum((i - xm) * (y - ym) for i, y in enumerate(ys)) / den if den else 0.0


def longest_run(flags):
    best = cur = 0
    for f in flags:
        cur = cur + 1 if f else 0
        best = max(best, cur)
    return best


def evaluate(prereg, runs, det_hash):
    days = runs[0]["days"]
    out = {}
    # M1
    sat = []
    for r in runs:
        for pair, (res, aff) in r["daily"][-1]["rel"].items():
            if res > 0.95 or aff > 0.99:
                sat.append({"seed": r["seed"], "pair": pair, "resentment": res, "affection": aff})
    out["M1_relationship_saturation"] = {"pairs": sat, "defect_candidate": bool(sat)}
    # M2
    per = []
    for r in runs:
        weekly_max = [max(v[0] for v in r["daily"][d - 1]["rel"].values()) for d in range(7, days + 1, 7)]
        tail = weekly_max[8:12] if len(weekly_max) >= 12 else weekly_max[-4:]
        per.append({"seed": r["seed"], "weekly_max_resentment": [round(x, 3) for x in weekly_max],
                    "slope_last_4_weeks": round(slope(tail), 4)})
    rising = sum(1 for p in per if p["slope_last_4_weeks"] > 0.02)
    out["M2_resentment_trend"] = {"runs": per, "runs_rising_over_0_02": rising,
                                  "defect_candidate": rising > len(runs) / 2}
    # M3
    flagged = []
    for r in runs:
        for name in r["daily"][0]["people"]:
            series = [d["people"][name] for d in r["daily"]]
            flags = [s["energy_deficit"] > ENERGY_DEFICIT_KCAL or s["water_deficit"] > WATER_DEFICIT_L for s in series]
            n_days, streak = sum(flags), longest_run(flags)
            if n_days:
                bad = [dict(day=i + 1, **s) for i, (s, f) in enumerate(zip(series, flags)) if f]
                flagged.append({"seed": r["seed"], "person": name, "days": n_days, "longest_streak": streak,
                                "worst_energy_deficit": max(s["energy_deficit"] for s in series),
                                "worst_water_deficit": max(s["water_deficit"] for s in series),
                                "ill_on_flagged_days": sum(1 for b in bad if b["ill"] > 0.1),
                                "empty_household_store_on_flagged_days": sum(1 for b in bad if b["hh_water_l"] < 1 or b["hh_food_kcal"] < 500),
                                "first_flagged_days": bad[:3]})
    out["M3_subsistence"] = {"people_with_flagged_days": flagged,
                             "streaks_of_3_or_more": [f for f in flagged if f["longest_streak"] >= 3],
                             "defect_candidate": any(f["longest_streak"] >= 3 for f in flagged)}
    # M4
    res = []
    for r in runs:
        well0 = longest_run([d["well_l"] <= 0 for d in r["daily"]])
        food0 = sum(1 for d in r["daily"] if d["garden_kcal"] <= 0 and d["market_kcal"] <= 0)
        res.append({"seed": r["seed"], "well_empty_longest_streak": well0, "days_no_garden_or_market_food": food0,
                    "well_l_min": min(d["well_l"] for d in r["daily"]), "well_l_end": r["daily"][-1]["well_l"],
                    "market_kcal_min": min(d["market_kcal"] for d in r["daily"]),
                    "garden_kcal_min": min(d["garden_kcal"] for d in r["daily"])})
    out["M4_resources"] = {"runs": res, "defect_candidate": any(x["well_empty_longest_streak"] >= 3 or x["days_no_garden_or_market_food"] > 0 for x in res)}
    # M5
    ratios = []
    for r in runs:
        wk = [w.get("_all", 0) for w in r["weekly"]]
        ratio = (wk[11] / wk[3]) if len(wk) >= 12 and wk[3] else None
        ratios.append({"seed": r["seed"], "events_per_week": wk, "week12_over_week4": None if ratio is None else round(ratio, 3)})
    out["M5_activity_stationarity"] = {"runs": ratios, "defect_candidate": any(x["week12_over_week4"] is not None and not 0.5 <= x["week12_over_week4"] <= 2.0 for x in ratios)}
    # M6
    stats = {}
    for k in NOTABLE:
        xs = [r["counts"][k] for r in runs]
        stats[k] = {"per_run": xs, "runs_with_any": sum(x > 0 for x in xs)}
    out["M6_emergent_counts"] = {"kinds": stats,
                                 "in_every_run": [k for k, v in stats.items() if v["runs_with_any"] == len(runs)],
                                 "anecdote_one_run_only": [k for k, v in stats.items() if v["runs_with_any"] == 1],
                                 "never": [k for k, v in stats.items() if v["runs_with_any"] == 0]}
    # M7
    lam = days / 90.0
    k = sum(1 for r in runs if r["counts"]["infection"] > 0)
    out["M7_imported_infections"] = {"runs_with_infection": k, "runs": len(runs),
                                     "expected": round(len(runs) * (1 - math.exp(-lam)), 2),
                                     "note": "infection counts include onward transmission, so runs with any infection is the comparable quantity"}
    # M8
    first = next((r for r in runs if r["seed"] == prereg["seeds"][0]), None)
    out["M8_determinism"] = {"seed": prereg["seeds"][0], "hash_day30_first_run": first and first["hash_day30"],
                             "hash_day30_rerun": det_hash,
                             "pass": bool(first and det_hash and first["hash_day30"] == det_hash)}
    return out


def markdown(report):
    m = report["measures"]
    L = ["# Long ordinary runs (pre-registered)", "",
         f"Registered in `docs/runs/LONG_preregistration.json` before these runs. Seeds {report['seeds']}, "
         f"{report['days']} simulated days each{'' if report['as_registered'] else ' (NOT the registered seeds and length: smoke test)'}. "
         f"Run on {report['date']} ({report['env']}). Total wall time {report['wall_s']} s.", "",
         "Outcomes are reported whatever they are. *Defect candidate* means the registered decision rule flagged something to investigate; it is not a verdict on its own.", "",
         "| Measure | Result | Defect candidate |", "|---|---|---|"]
    L.append(f"| M1 relationship saturation | {len(m['M1_relationship_saturation']['pairs'])} saturated pairs on the last day | {m['M1_relationship_saturation']['defect_candidate']} |")
    L.append(f"| M2 resentment trend | {m['M2_resentment_trend']['runs_rising_over_0_02']} of {len(report['seeds'])} runs rising > 0.02/week over weeks 9-12 | {m['M2_resentment_trend']['defect_candidate']} |")
    L.append(f"| M3 subsistence | {len(m['M3_subsistence']['people_with_flagged_days'])} person-runs with flagged days; {len(m['M3_subsistence']['streaks_of_3_or_more'])} with 3+ consecutive | {m['M3_subsistence']['defect_candidate']} |")
    L.append(f"| M4 resources | well minimum {min(r['well_l_min'] for r in m['M4_resources']['runs'])} L across runs | {m['M4_resources']['defect_candidate']} |")
    rs = [r["week12_over_week4"] for r in m["M5_activity_stationarity"]["runs"] if r["week12_over_week4"] is not None]
    L.append(f"| M5 activity stationarity | week 12 / week 4 events: {min(rs) if rs else 'n/a'}-{max(rs) if rs else 'n/a'} | {m['M5_activity_stationarity']['defect_candidate']} |")
    L.append(f"| M6 emergent counts | in every run: {', '.join(m['M6_emergent_counts']['in_every_run']) or 'none'}; never: {', '.join(m['M6_emergent_counts']['never']) or 'none'} | descriptive |")
    L.append(f"| M7 imported infections | {m['M7_imported_infections']['runs_with_infection']} of {m['M7_imported_infections']['runs']} runs (expected {m['M7_imported_infections']['expected']}) | reported |")
    L.append(f"| M8 determinism | day-30 hash rerun in a new process: {'equal' if m['M8_determinism']['pass'] else 'DIFFERENT'} | {not m['M8_determinism']['pass']} |")
    L += ["", "## Per-run summary", "", "| Seed | Wall s | Events | Max resentment, last week | Well min L | Week 12 / week 4 |", "|---|---|---|---|---|---|"]
    for r, m2, m4, m5 in zip(report["runs"], m["M2_resentment_trend"]["runs"], m["M4_resources"]["runs"], m["M5_activity_stationarity"]["runs"]):
        L.append(f"| {r['seed']} | {r['wall_s']} | {r['events']} | {m2['weekly_max_resentment'][-1]} | {m4['well_l_min']} | {m5['week12_over_week4']} |")
    L += ["", "## Emergent event counts per run", "", "| Kind | " + " | ".join(str(s) for s in report["seeds"]) + " | runs with any |",
          "|---|" + "---|" * (len(report["seeds"]) + 1)]
    for k, v in m["M6_emergent_counts"]["kinds"].items():
        L.append(f"| {k} | " + " | ".join(str(x) for x in v["per_run"]) + f" | {v['runs_with_any']} |")
    if m["M3_subsistence"]["people_with_flagged_days"]:
        L += ["", "## M3 flagged people", "", "| Seed | Person | Flagged days | Longest streak | Worst energy deficit kcal | Worst water deficit L | Ill on flagged days | Empty store on flagged days |", "|---|---|---|---|---|---|---|---|"]
        for f in m["M3_subsistence"]["people_with_flagged_days"]:
            L.append(f"| {f['seed']} | {f['person']} | {f['days']} | {f['longest_streak']} | {f['worst_energy_deficit']} | {f['worst_water_deficit']} | {f['ill_on_flagged_days']} | {f['empty_household_store_on_flagged_days']} |")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--days", type=int, default=None)
    ap.add_argument("--seeds", type=lambda v: [int(x) for x in v.split(",")], default=None,
                    help="smoke tests only (e.g. development seeds 1,2); the report is marked as not registered")
    # Default is outside the committed record so a local run never blocks git pull; --out docs/runs publishes.
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "reports", "runs"))
    a = ap.parse_args(argv)
    with open(PREREG, encoding="utf-8") as f:
        prereg = json.load(f)
    days = a.days or prereg["days"]
    if a.seeds:
        prereg = dict(prereg, seeds=a.seeds)
    t0 = time.perf_counter()
    with multiprocessing.Pool(max(1, a.jobs)) as pool:
        runs = pool.map(run_seed, [(s, days) for s in prereg["seeds"]])
    det = hash_at_30_in_new_process(prereg["seeds"][0]) if days >= 30 else None
    from tools.acceptance import env_info
    report = {"preregistration": prereg, "seeds": prereg["seeds"], "days": days, "as_registered": days == prereg["days"] and not a.seeds,
              "date": time.strftime("%Y-%m-%d"), "env": f"{env_info()['cpu']}, {env_info()['cores']} cores, Python {env_info()['python']}",
              "wall_s": round(time.perf_counter() - t0, 1),
              "runs": [{k: r.get(k) for k in ("seed", "wall_s", "events", "peak_rss_mb", "events_in_memory_at_end", "counts", "state_hash", "hash_day30")} for r in runs],
              "measures": evaluate(prereg, runs, det)}
    os.makedirs(os.path.join(a.out, "long"), exist_ok=True)
    for r in runs:
        with gzip.open(os.path.join(a.out, "long", f"seed_{r['seed']}.json.gz"), "wt", encoding="utf-8") as f:
            json.dump(r, f, separators=(",", ":"))
    with open(os.path.join(a.out, "LONG_REPORT.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    with open(os.path.join(a.out, "LONG_REPORT.md"), "w", encoding="utf-8") as f:
        f.write(markdown(report))
    print(markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())

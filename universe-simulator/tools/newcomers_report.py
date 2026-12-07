"""Follow the newcomers scenario (SCEN-NEW-01): who learns whose name, who becomes friends, what people do.

Usage:  python3 tools/newcomers_report.py [--seed 1] [--days 60] [--every 10]
Prints a plain-text report. Runs offline, writes nothing. Every number is measured in the run; none is a target.
"""
from __future__ import annotations

import argparse
import collections
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from worldsim.world import scenarios as SC  # noqa: E402
from worldsim.world.world import World  # noqa: E402


def snapshot(w):
    ppl = w.people
    names = right = cross = 0
    friends = []
    for p in ppl.values():
        for k, h in p["mind"].beliefs.items():
            if k.startswith("name:"):
                q = int(k[5:])
                if ppl[q]["household"] != p["household"]:
                    cross += 1
                    right += h[-1]["value"] == ppl[q]["name"]
        for k, r in p["mind"].rel.items():
            q = int(k)
            if ppl[q]["household"] != p["household"] and r["affection"] >= 0.3:
                friends.append((p["name"], ppl[q]["name"], round(r["affection"], 2)))
    possible = sum(1 for p in ppl.values() for q in ppl.values() if p["household"] != q["household"])
    return cross, right, possible, friends


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--every", type=int, default=10)
    a = ap.parse_args(argv)
    w = World(a.seed, {"scenario": SC.NEWCOMERS_ID})
    t0 = w.t
    work = collections.Counter()
    kinds = collections.Counter()
    print(f"# Newcomers scenario, seed {a.seed}, {a.days} days")
    print("day | names known across families (right / believed / possible) | pairs with affection >= 0.3 across families")
    for d in range(1, a.days + 1):
        w.run_until(t0 + d * 1440)
        for e in w.log.events:
            if e["t"] >= t0 + (d - 1) * 1440:
                kinds[e["kind"]] += 1
                if e["kind"] == "activity" and e["data"]["activity"] in ("work", "harvest"):
                    work[(w.people[e["actors"][0]]["name"], e["data"]["data"]["craft"])] += 1
        if d % a.every == 0 or d == a.days:
            cross, right, possible, friends = snapshot(w)
            print(f"{d} | {right} / {cross} / {possible} | {len(friends)}")
    cross, right, possible, friends = snapshot(w)
    print("\nWrong names still believed at the end:")
    for p in w.people.values():
        for k, h in sorted(p["mind"].beliefs.items()):
            if k.startswith("name:") and h[-1]["value"] != w.people[int(k[5:])]["name"]:
                print(f"  {p['name']} thinks {w.people[int(k[5:])]['name']} is called {h[-1]['value']!r} ({h[-1].get('note', '')})")
    print("\nCross-family affection >= 0.3:", ", ".join(f"{a}->{b} {x}" for a, b, x in sorted(friends)) or "none")
    print("\nWork sessions by person and craft:")
    for name in [p["name"] for p in sorted(w.people.values(), key=lambda p: p["id"])]:
        row = {c: n for (pn, c), n in work.items() if pn == name}
        print(f"  {name}: " + ", ".join(f"{c} {n}" for c, n in sorted(row.items(), key=lambda x: -x[1])))
    print("\nWhat others call them at the end:", {p["name"]: p["role"] for p in w.people.values()})
    print("\nEvent counts:", {k: kinds[k] for k in ("approached_stranger", "learned_name", "told_name", "said_who",
                                                    "could_not_say_who", "name_corrected", "conversation_started",
                                                    "declined_talk", "visited", "made_item", "role_label_changed")})


if __name__ == "__main__":
    main()

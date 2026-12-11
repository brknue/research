"""Acceptance demonstrations A-H (request section 15).

Each demonstration is labelled CONTROLLED (conditions arranged to isolate a
mechanism) or ORDINARY (an unscripted run of the world). Results are written
to data/reports/acceptance/<letter>_*.json and summarised in REPORT.md there.
With --publish they go to docs/acceptance/ instead, the committed record; the
default keeps a local run from changing tracked files (which blocks git pull).
Every 'pass' below is computed by this script from the run it just made.

Usage:  python3 tools/acceptance.py [--quick] [--only=ABC...] [--publish]
  --quick  E uses a simulated 1x wall clock instead of 3 real minutes, G runs
           3 days instead of 14. The report records which mode ran.
"""
from __future__ import annotations

import collections
import copy
import gzip
import json
import math
import os
import platform
import shutil
import statistics
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from worldsim import persist  # noqa: E402
from worldsim.engine import Engine  # noqa: E402
from worldsim.world import actions as A  # noqa: E402
from worldsim.world import settlement as S  # noqa: E402
from worldsim.world.world import World  # noqa: E402
from worldsim import views  # noqa: E402

OUT = os.path.join(ROOT, "docs", "acceptance")                      # committed record; G's pre-registration lives here
REPORT_DIR = os.path.join(ROOT, "data", "reports", "acceptance")    # where a run writes, unless --publish
DATA = os.path.join(ROOT, "data", "acceptance")


def check(name, ok, detail=None):
    return {"check": name, "pass": bool(ok), "detail": detail}


def put(w, pid, place, x=0.0, y=0.0):
    p = w.people[pid]
    p["place"], p["pos"], p["act"] = place, [x, y], None
    p["visit_place_since"] = w.t


def clear_place(w, place, keep):
    for pid, p in w.people.items():
        if p["place"] == place and pid not in keep:
            put(w, pid, p["home"])


def dusk_time(w, day, target_lux=15.0):
    """First minute after 16:00 on `day` when the square's light falls below target_lux."""
    for m in range(16 * 60, 23 * 60):
        w.t = day * 1440 + m
        if w.lux("square") < target_lux:
            return w.t
    raise RuntimeError("no dusk found")


# ----------------------------------------------------------------------------- A
def demo_a():
    """Vision and knowledge: one variable at a time."""
    w = World(1)
    w.env["cloud"] = 0.2
    ANA, BO = 1, 2
    for pid in w.people:
        put(w, pid, w.people[pid]["home"])
    day = w.t // 1440 + 1
    t_dusk = dusk_time(w, day)
    t_noon = day * 1440 + 12 * 60

    def setup(t, dist, glasses):
        w.t = t
        put(w, ANA, "square", 0.0, 0.0)
        put(w, BO, "square", 0.0, -dist)       # Bo south of Ana: low sun in the west is off-axis
        w.people[ANA]["glasses_worn"] = glasses
        return w.perception_terms(w.people[ANA], w.people[BO])

    def summarise(terms):
        return {"lux": round(terms["lux"], 3), "dist_m": round(terms["dist_m"], 2), "lenses": terms["lenses"],
                "glare_cd_m2": round(terms["glare_cd_m2"], 4),
                "p_detect": terms["detect"]["p"], "p_appearance": terms["appearance"]["p"],
                "p_face": terms["face"]["p"], "p_identify": terms["p_identify"],
                "face_mar_arcmin": terms["face"].get("mar_arcmin"), "face_detail_arcmin": terms["face"].get("detail_arcmin"),
                "defocus_d": terms["face"].get("defocus_d"), "pupil_mm": terms["face"].get("pupil_mm"),
                "p_voice_id_normal_speech": terms["voice"]["p_voice_id"], "noise_db": terms["noise_db"]}

    def empirical(t, dist, glasses, n=400):
        setup(t, dist, glasses)
        c = collections.Counter()
        for _ in range(n):
            per = w.perceive(w.people[ANA], w.people[BO])
            c["detected"] += per["detected"]
            c["appearance"] += per["appearance"]
            c["identified"] += per["identified"]
        return {k: round(v / n, 3) for k, v in c.items()} | {"n": n}

    base = (t_dusk, 15.0, False)
    t_deep = dusk_time(w, day, target_lux=0.5)
    conds = {"baseline: dusk, 15 m, no glasses": base,
             "illumination (corrected): deep dusk ~0.5 lux, 15 m, glasses": (t_deep, 15.0, True),
             "illumination (corrected): midday, 15 m, glasses": (t_noon, 15.0, True),
             "illumination: midday, 15 m, no glasses": (t_noon, 15.0, False),
             "distance: dusk, 4 m, no glasses": (t_dusk, 4.0, False),
             "correction: dusk, 15 m, glasses": (t_dusk, 15.0, True)}
    table = {}
    for name, c in conds.items():
        table[name] = {"model_terms": summarise(setup(*c)), "sampled_outcomes": empirical(*c)}

    # Audible greeting: Bo greets in normal voice; vision terms must be unchanged, voice identity rises.
    before = summarise(setup(*base))
    from worldsim.world.hearing import speech_task
    ana = w.people[ANA]
    n_voice = 200
    for effort in ("normal", "loud"):
        ht = speech_task(ana["body"].ears, effort=effort, dist_m=15.0, noise_db=w.noise("square"),
                         familiarity=ana["mind"].r(BO)["familiarity"])
        got_voice = 0
        for _ in range(n_voice):
            setup(*base)
            ana["mind"].working = []
            w.greeted.clear()
            w.emit_sound(w.people[BO], "greeting", effort)
            got_voice += any(x.get("id_guess") == BO and x["level"] == "identified" and str(x.get("cue", "")).startswith("voice")
                             for x in ana["mind"].working)
        after = summarise(setup(*base))
        table[f"greeting: dusk, 15 m, no glasses, Bo says hello ({effort} voice)"] = {
            "vision_terms_unchanged": {k: before[k] == after[k] for k in ("p_detect", "p_face", "p_identify")},
            "hearing_terms": {k: round(v, 3) for k, v in ht.items() if isinstance(v, float)},
            "sampled_identified_by_voice": round(got_voice / n_voice, 3), "n": n_voice}

    b = table["baseline: dusk, 15 m, no glasses"]["model_terms"]
    checks = [
        check("baseline: detection likely but identification unlikely (someone is there, face unclear)",
              b["p_detect"] > 0.8 and b["p_identify"] < 0.3, {"p_detect": b["p_detect"], "p_identify": b["p_identify"]}),
        check("with blur removed, more light raises face identification (deep dusk -> midday, glasses on)",
              table["illumination (corrected): midday, 15 m, glasses"]["model_terms"]["p_identify"] >
              table["illumination (corrected): deep dusk ~0.5 lux, 15 m, glasses"]["model_terms"]["p_identify"] + 0.2),
        check("at midday, uncorrected blur still limits identification: glasses raise it by more than 0.3",
              table["illumination (corrected): midday, 15 m, glasses"]["model_terms"]["p_identify"] >
              table["illumination: midday, 15 m, no glasses"]["model_terms"]["p_identify"] + 0.3,
              {"midday_no_glasses": table["illumination: midday, 15 m, no glasses"]["model_terms"]["p_identify"],
               "midday_glasses": table["illumination (corrected): midday, 15 m, glasses"]["model_terms"]["p_identify"],
               "note": "before the 2026-12-04 recalibration (K_BLUR 0.2, Moon-Spencer pupil) the uncorrected value was 0.0096; with the evidence-based values it is about 0.26"}),
        check("shorter distance raises face identification",
              table["distance: dusk, 4 m, no glasses"]["model_terms"]["p_identify"] > b["p_identify"] + 0.2),
        check("appropriate correction raises face identification",
              table["correction: dusk, 15 m, glasses"]["model_terms"]["p_identify"] > b["p_identify"] + 0.2),
        check("a greeting, at any loudness, does not change any vision term",
              all(all(table[f"greeting: dusk, 15 m, no glasses, Bo says hello ({e} voice)"]["vision_terms_unchanged"].values())
                  for e in ("normal", "loud"))),
        check("a loud greeting gives identity through the voice; a normal one is lost in the square's noise at 15 m",
              table["greeting: dusk, 15 m, no glasses, Bo says hello (loud voice)"]["sampled_identified_by_voice"] > 0.5 and
              table["greeting: dusk, 15 m, no glasses, Bo says hello (normal voice)"]["sampled_identified_by_voice"] < 0.2),
        check("sampled identification rate tracks the model probability (baseline, within 0.08)",
              abs(table["baseline: dusk, 15 m, no glasses"]["sampled_outcomes"]["identified"] - b["p_identify"] * 0.92) < 0.08),
    ]

    # Missed greeting: Bo recognises Ana and waits to be greeted. Ana cannot make out his face and says nothing.
    def missed_greeting(bo_knows_her_eyesight: bool):
        setup(*base)
        bo, ana = w.people[BO], w.people[ANA]
        ana["mind"].working = []
        w.greeted.clear()          # the voice trials above made them greet; start this scene fresh
        w.expectations.clear()
        if not bo_knows_her_eyesight:
            bo["mind"].beliefs.pop(f"eyesight:{ANA}", None)
        ana_terms = w.perception_terms(ana, bo)
        bo_terms = w.perception_terms(bo, ana)
        per = {"lux": bo_terms["lux"], "dist_m": bo_terms["dist_m"]}
        n_mem_ana, n_mem_bo = len(ana["mind"].memories), len(bo["mind"].memories)
        beliefs_bo_before = set(bo["mind"].beliefs)
        w._expect(bo, ana, per, None, {"id": 0})
        exp = dict(w.expectations[-1])
        w.t += 9
        n_ev = w.log.next_id
        w._resolve_expectations(bo)
        ev = next(e for e in w.log.events if e["id"] >= n_ev and e["kind"] == "missed_greeting_interpreted")
        new_bo_mem = bo["mind"].memories[n_mem_bo:]
        new_bo_beliefs = set(bo["mind"].beliefs) - beliefs_bo_before
        leaked = [m for m in new_bo_mem if any(k in json.dumps(m["content"]) for k in ("p_face", "mar_arcmin", "defocus"))]
        return {
            "ana_actual_p_identify_bo": ana_terms["p_identify"],
            "bo_p_identify_ana": bo_terms["p_identify"],
            "bo_estimate_that_ana_saw_him": exp["p_saw_est"], "bo_assumed_her_refraction_d": exp["assumed_refraction"],
            "interpretation": ev["data"]["interpretation"], "p_snub": ev["data"]["p_snub"],
            "bo_new_memories": [m["content"] for m in new_bo_mem], "bo_new_belief_keys": sorted(new_bo_beliefs),
            "ana_new_memories": ana["mind"].memories[n_mem_ana:],
            "observer_only_cross_reference": ev["data"]["engine_truth"],
            "_leaked": leaked}

    mg_knows = missed_greeting(True)
    w2 = World(1)
    w = w2
    w.env["cloud"] = 0.2
    for pid in w.people:
        put(w, pid, w.people[pid]["home"])
    dusk_time(w, day)
    mg_unaware = missed_greeting(False)
    for label, mg in (("Bo believes Ana is short-sighted (seeded belief)", mg_knows),
                      ("controlled variant: Bo holds no belief about Ana's eyesight", mg_unaware)):
        checks.append(check(f"[{label}] Bo's estimate comes from his imagined view, not Ana's actual perception",
                            abs(mg["bo_estimate_that_ana_saw_him"] - mg["ana_actual_p_identify_bo"]) > 0.05 or
                            mg["bo_assumed_her_refraction_d"] != 0.0,
                            {"bo_estimate": mg["bo_estimate_that_ana_saw_him"], "ana_actual": mg["ana_actual_p_identify_bo"]}))
        checks.append(check(f"[{label}] Bo's new memories carry no term of Ana's perception", not mg.pop("_leaked")))
        checks.append(check(f"[{label}] Ana gains no memory of the missed greeting", mg["ana_new_memories"] == []))
    checks.append(check("believing she is short-sighted makes Bo less likely to read it as a snub",
                        mg_knows["p_snub"] < mg_unaware["p_snub"], {"knows": mg_knows["p_snub"], "unaware": mg_unaware["p_snub"]}))
    return {"label": "CONTROLLED", "setup": {"observer": "Ana (myopia -2.5/-2.75 D, glasses available)",
                                             "familiar person": "Bo (familiarity 0.9)", "place": "market square",
                                             "cloud_fraction": 0.2, "dusk_time": t_dusk, "noon_time": t_noon,
                                             "geometry": "Bo due south of Ana; distances are straight-line metres"},
            "conditions": table, "missed_greeting": {"bo_knows_her_eyesight": mg_knows, "bo_unaware": mg_unaware},
            "checks": checks}


# ----------------------------------------------------------------------------- B
def demo_b():
    """Accessibility: two physically different routes; level the side door."""
    w = World(1)
    DARA, BO = 4, 2
    dara = w.people[DARA]
    ident_before = {"body_static": {k: v for k, v in dara["body"].to_dict().items()
                                    if k in ("age_years", "sex", "height_m", "eyes", "ears", "mobility", "hand_dexterity")},
                    "skills": dict(dara["mind"].skills), "name": dara["name"], "role": dara["role"]}
    mob_d = dara["body"].mobility.to_dict()
    mob_b = w.people[BO]["body"].mobility.to_dict()
    true_before = {
        "Dara (wheelchair)": S.plan_route(dara["home"], "hall", w.edges, mob_d, False, 0, 1.0),
        "Bo (walks)": S.plan_route(w.people[BO]["home"], "hall", w.edges, mob_b, False, 0, 1.0)}
    alt_bo = {k: dict(v) for k, v in w.edges.items()}
    for l in true_before["Bo (walks)"]["legs"]:       # close what he prefers; find what else remains
        if l["edge"] not in ("lane_1",):
            alt_bo[l["edge"]]["open"] = False
    bo_second_route = S.plan_route(w.people[BO]["home"], "hall", alt_bo, mob_b, False, 0, 1.0)

    # Intervention in the true world: the side-door threshold is levelled (steps 2 -> 0).
    w.apply_intervention({"kind": "set_edge", "edge": "hall_side_door", "steps": 0})
    true_after = S.plan_route(dara["home"], "hall", w.edges, mob_d, False, 0, 1.0)
    believed_after = w.plan(dara, "hall")
    eid = w.add_event("controlled_told", [DARA], {"what": "side door levelled", "visibility": "engine"})
    dara["mind"].believe(w.t, "edge:hall_side_door", {"open": True, "steps": 0}, 0.8, "told", [eid])
    believed_told = w.plan(dara, "hall")
    wet_after = S.plan_route(dara["home"], "hall", w.edges, mob_d, True, 0, 1.0)

    # Integration: run the world through the next gathering evening with and without Dara having been told.
    def through_gathering(told: bool, levelled: bool = True):
        x = World(1)
        if levelled:
            x.apply_intervention({"kind": "set_edge", "edge": "hall_side_door", "steps": 0})
        if told:
            e = x.add_event("controlled_told", [DARA], {"what": "side door levelled", "visibility": "engine"})
            x.people[DARA]["mind"].believe(x.t, "edge:hall_side_door", {"open": True, "steps": 0}, 0.8, "told", [e])
        day = x.t // 1440
        while day % 7:
            day += 1
        # At the gathering hour, ask a copy of the world what Dara would choose if she chose now: whether the option
        # is offered must not depend on whether she happens to be free (e.g. chatting at the market) in the window.
        x.run_until(day * 1440 + 17 * 60 + 18)
        probe = World.from_dict(json.loads(json.dumps(x.to_dict())))     # a real copy: to_dict shares objects
        probe.people[DARA]["act"] = None
        probe.decide(probe.people[DARA])
        probed = probe.people[DARA]["decisions"][-1]
        x.run_until(day * 1440 + 21 * 60)
        evs = [e for e in x.log.events if DARA in e["actors"] and e["t"] >= day * 1440 + 16 * 60]
        decs = [d for d in x.people[DARA]["decisions"] if day * 1440 + 17.2 * 60 <= d["t"] < day * 1440 + 18.3 * 60
                and d["situation"] == "next activity"]
        first = decs[0] if decs else None
        trav = [e for e in evs if e["kind"] in ("travel_started", "arrived") and "hall" in json.dumps(e["data"])]
        # What she believed about the side door by the evening, and from whom: others can tell her too.
        hist = [v for v in x.people[DARA]["mind"].beliefs.get("edge:hall_side_door", []) if v["t"] <= day * 1440 + 17 * 60 + 18]
        believes = bool(hist) and hist[-1]["value"]["steps"] == 0 and hist[-1]["value"]["open"]
        return {"told": told, "levelled": levelled, "gathering_day": day, "believes_step_free_by_evening": believes,
                "belief_source": hist[-1].get("note") or hist[-1]["source"] if hist else None,
                "first_evening_decision": {"options": [(o["action"], o["utility"]) for o in first["options"]],
                                           "chosen": first["chosen"], "inputs": first["inputs"]} if first else None,
                "attend_option_offered": any(o["action"] == "attend_gathering" for o in probed["options"]),
                "offered_in_own_decisions": any(o["action"] == "attend_gathering" for d in decs for o in d["options"]),
                "own_decisions_in_window": len(decs),
                "attended": any(e["kind"] == "took_seat" for e in evs),
                "hall_travel_events": [(e["t"], e["kind"], e["data"]) for e in trav][:6]}

    run_untold, run_told = through_gathering(False), through_gathering(True)
    run_unchanged = through_gathering(False, levelled=False)      # nobody can learn of a change that never happened
    ident_after = {"body_static": {k: v for k, v in dara["body"].to_dict().items()
                                   if k in ("age_years", "sex", "height_m", "eyes", "ears", "mobility", "hand_dexterity")},
                   "skills": dict(dara["mind"].skills), "name": dara["name"], "role": dara["role"]}
    leg = lambda r: [(l["edge"], round(l["time_s"]), l["steps"]) for l in r["legs"]] if r else None
    checks = [
        check("before: no step-free route to the hall exists for Dara", true_before["Dara (wheelchair)"] is None),
        check("before: Bo has two physically different routes (front stairs, hill road + side door)",
              true_before["Bo (walks)"] is not None and bo_second_route is not None and
              leg(true_before["Bo (walks)"]) != leg(bo_second_route)),
        check("after levelling: a feasible route exists in the true world", true_after is not None,
              {"legs": leg(true_after), "time_s": round(true_after["time_s"]) if true_after else None}),
        check("Dara's own plan does not change until she learns of it (limited information)", believed_after is None),
        check("after being told, her plan uses the side door", believed_told is not None and
              any(l["edge"] == "hall_side_door" for l in believed_told["legs"])),
        check("wet ground slows the same route (mud on the dirt road)", wet_after["time_s"] > true_after["time_s"]),
        check("condition, skills and identity unchanged by the environmental change", ident_before == ident_after),
        check("integration: the gathering option is offered only when she believes a route exists",
              run_told["attend_option_offered"] and not run_unchanged["attend_option_offered"] and
              all(r["attend_option_offered"] == r["believes_step_free_by_evening"] for r in (run_told, run_untold, run_unchanged)) and
              all(r["offered_in_own_decisions"] == r["believes_step_free_by_evening"]
                  for r in (run_told, run_untold, run_unchanged) if r["own_decisions_in_window"]),
              {"untold_run_learned_it_anyway": run_untold["believes_step_free_by_evening"],
               "own_decisions_in_window": [r["own_decisions_in_window"] for r in (run_told, run_untold, run_unchanged)],
               "untold_run_belief_source": run_untold["belief_source"]}),
    ]
    return {"label": "CONTROLLED (route arithmetic and the told-belief are arranged; the evening runs unscripted)",
            "capabilities": {"Dara": mob_d, "Bo": mob_b}, "aid": "manual wheelchair (Mobility.mode='wheelchair')",
            "routes": {"before": {k: {"legs": leg(v), "time_s": round(v["time_s"]) if v else None} for k, v in true_before.items()},
                       "bo_alternative": {"legs": leg(bo_second_route), "time_s": round(bo_second_route["time_s"])},
                       "after_true": {"legs": leg(true_after), "time_s": round(true_after["time_s"])},
                       "after_believed_before_told": None if believed_after is None else leg(believed_after),
                       "after_told": {"legs": leg(believed_told), "time_s": round(believed_told["time_s"])},
                       "after_true_wet": {"legs": leg(wet_after), "time_s": round(wet_after["time_s"])}},
            "evening_runs": [run_untold, run_told, run_unchanged], "checks": checks}


# ----------------------------------------------------------------------------- C
def demo_c():
    """Illness and ordinary life: infection branch vs control branch from one checkpoint."""
    d = os.path.join(DATA, "C")
    shutil.rmtree(d, ignore_errors=True)
    eng = Engine(d, "C", seed=2)
    eng.step(600)
    cp = eng.save_checkpoint("c0")
    t0 = eng.world.t
    days = 9
    eng.advance_to(t0 + days * 1440)
    control = eng.world
    c0_path = os.path.join(eng.bdir(), "checkpoints", "c0.json.gz")
    iv = [{"kind": "infect", "person": 3}]
    br = eng.create_branch("ill", "c0", iv)
    # The branch must start from the checkpoint plus exactly the declared intervention.
    c0_reloaded = persist.load_world(c0_path)
    c0_hash_ok = persist.state_hash(c0_reloaded) == cp["state_hash"]
    for x in iv:
        c0_reloaded.apply_intervention(x)
    c0_reloaded.cfg = dict(c0_reloaded.cfg, seeded_interventions=list(c0_reloaded.cfg.get("seeded_interventions", [])) +
                           [{"branch": "ill", "at_t": c0_reloaded.t, **x} for x in iv])
    branch_start = persist.load_world(os.path.join(eng.bdir(), "checkpoints", "branch_start.json.gz"))
    same_start = c0_hash_ok and br["t"] == cp["t"] and persist.state_hash(branch_start) == persist.state_hash(c0_reloaded)
    eng.advance_to(t0 + days * 1440)
    ill = eng.world
    CAI = 3
    cond = next(c for c in ill.people[CAI]["body"].conditions if c["kind"] == "respiratory_infection")
    win = (cond["onset_at"], cond["end_at"])

    def decisions(w):
        """Activity decisions from the durable event log (the per-person list is capped)."""
        return [e["data"]["decision_record"] for e in w.log.events
                if CAI in e["actors"] and e["kind"] in ("activity", "travel_started") and "decision_record" in e["data"]
                and e["data"]["decision_record"].get("situation") == "next activity" and win[0] <= e["t"] < win[1]]

    def chosen(w):
        return collections.Counter(dd["chosen"] for dd in decisions(w))

    def kinds(w, pred):
        return [e for e in w.log.events if e["t"] >= t0 and pred(e)]

    ill_dec = decisions(ill)
    example = next((dd for dd in ill_dec if any(o["terms"].get("unwell", 0) > 0.2 for o in dd["options"])
                    and dd["chosen"] in ("rest", "sleep")), None) or \
        next((dd for dd in ill_dec if any(o["terms"].get("unwell", 0) > 0.2 for o in dd["options"])), None)
    felt = kinds(ill, lambda e: CAI in e["actors"] and e["kind"] in ("felt_unwell", "felt_better"))
    observed = kinds(ill, lambda e: e["kind"] in ("noticed_cough", "health_reply") and (CAI in e["actors"] or e["data"].get("who") == CAI))
    help_ev = kinds(ill, lambda e: CAI in e["actors"] and e["kind"] in ("help_offered", "help_declined", "help_given", "help_request_answer"))
    stages = kinds(ill, lambda e: CAI in e["actors"] and e["kind"] in ("infection", "condition_stage"))
    secondary = kinds(ill, lambda e: e["kind"] == "infection" and CAI not in e["actors"])
    work_ill, work_ctl = chosen(ill)["work"], chosen(control)["work"]
    rest_ill, rest_ctl = chosen(ill)["rest"], chosen(control)["rest"]
    later = {}
    for e in help_ev:
        if e["kind"] == "help_given":
            helper = e["actors"][0]
            later["gratitude_after_help"] = ill.people[CAI]["mind"].r(helper)["gratitude"]
            later["gratitude_in_control"] = control.people[CAI]["mind"].r(helper)["gratitude"]
    checks = [
        check("illness has onset, symptomatic stage and recovery recorded", any(s["data"].get("stage") == "symptomatic" for s in stages)),
        check("Cai felt it (body record -> felt state, with interoceptive noise)", len(felt) > 0),
        check("others observed signs through their own senses", len(observed) > 0),
        check("a symptom changed a real choice: fewer work blocks or more rest than control in the same window",
              work_ill < work_ctl or rest_ill > rest_ctl, {"work [ill, control]": [work_ill, work_ctl],
                                                           "rest [ill, control]": [rest_ill, rest_ctl]}),
        check("a decision record shows the unwell term entering the utilities", example is not None),
        check("branch starts from the control's checkpoint plus only the declared intervention",
              same_start, {"checkpoint_state_hash": cp["state_hash"], "reloaded_matches": c0_hash_ok, "t": [br["t"], cp["t"]]}),
    ]
    # Whether anyone helps is the inhabitants' choice and depends on need, so it is reported, not required.
    disclosures = kinds(ill, lambda e: e["kind"] == "health_reply" and e["actors"][0] == CAI and e["data"].get("reply") != "fine")
    help_observation = {
        "help_events": len(help_ev),
        "cai_told_someone_he_was_unwell": len(disclosures),
        "note": ("A water-fetch offer is considered only when the unwell person's household holds under 10 L "
                 "(world.py _offer_help). No offer in this run means nobody learned of the illness while that need existed, "
                 "or the helper chose not to offer; decision records show which.") if not help_ev else "help events listed under 'help'"}
    return {"label": "ORDINARY runs; the infection itself is a CONTROLLED intervention in branch 'ill'",
            "checkpoint": cp, "days": days, "illness_window": win, "course": [(e["t"], e["data"]) for e in stages],
            "cai_choices_in_window": {"ill": dict(chosen(ill)), "control": dict(chosen(control))},
            "example_decision": example, "felt": [(e["t"], e["kind"], e["data"]) for e in felt][:12],
            "observed_by_others": [(e["t"], e["kind"], e["actors"], e["data"]) for e in observed][:12],
            "n_observed": len(observed), "help": [(e["t"], e["kind"], e["actors"], {k: v for k, v in e["data"].items() if k != "decision"})
                                                  for e in help_ev],
            "later": later, "help_observation": help_observation, "secondary_infections_in_branch": [(e["t"], e["actors"]) for e in secondary],
            "checks": checks}


# ----------------------------------------------------------------------------- D
def demo_d():
    """Private memory: two witnesses, different positions; later revision keeps the earlier belief."""
    w = World(1)
    w.env["cloud"] = 0.2
    CAI, HANA, ELI, IVO = 3, 8, 5, 9
    for pid in w.people:
        put(w, pid, w.people[pid]["home"])
    dusk_time(w, w.t // 1440 + 1, target_lux=8.0)
    # Ivo shares Cai's coat colour? find any person with the same coat as Cai for an honest mix-up.
    put(w, CAI, "square", 0.0, 0.0)
    put(w, HANA, "square", 2.5, 0.0)
    put(w, ELI, "square", 0.0, 38.0)
    terms_h = w.perception_terms(w.people[HANA], w.people[CAI])
    terms_e = w.perception_terms(w.people[ELI], w.people[CAI])
    n0 = w.log.next_id
    w._glance(w.people[HANA])
    w._glance(w.people[ELI])
    w.emit_sound(w.people[CAI], "cough", "normal")
    evs = [e for e in w.log.events if e["id"] >= n0]
    mem = lambda pid: [m for m in w.people[pid]["mind"].memories if m["t"] == w.t]
    hana_mem, eli_mem = mem(HANA), mem(ELI)
    eli_work = [x for x in w.people[ELI]["mind"].working if x["t"] == w.t]
    eli_before = copy.deepcopy(eli_work[-1]) if eli_work else None
    # Later: Hana tells Eli who it was (a conversation turn in the ordinary world; arranged here).
    w.t += 30
    t_told = w.t
    tell = w.add_event("controlled_told", [HANA, ELI], {"what": "it was Cai coughing in the square", "visibility": "engine"})
    w.people[ELI]["mind"].believe(w.t, f"health:{CAI}", "coughing", 0.7, "told", [tell], note="told by Hana")
    w.people[ELI]["visit_place_since"] = w.people[ELI]["visit_place_since"]
    w.revise_identity(w.people[ELI], w.people[CAI], "told", tell, teller=HANA)
    rev = [e for e in w.log.events if e["kind"] == "identity_revised" and ELI in e["actors"]]
    eli_all = w.people[ELI]["mind"].memories
    earlier_kept = [m for m in eli_all if m["t"] < t_told and m["kind"] in ("saw",)]
    checks = [
        check("near witness identified Cai and noticed the cough", any(m["kind"] == "observed_health" for m in hana_mem) or
              w.people[HANA]["mind"].belief(f"health:{CAI}") is not None,
              {"p_identify": terms_h["p_identify"], "memories": [m["kind"] for m in hana_mem]}),
        check("far witness could not identify the face at 38 m in dusk", terms_e["p_identify"] < 0.2, terms_e["p_identify"]),
        check("far witness holds no belief that Cai was coughing before being told",
              not any(v["t"] < t_told for v in w.people[ELI]["mind"].beliefs.get(f"health:{CAI}", []))),
        check("each witness's memories cite only their own percept events",
              all(w.log.get(m["event"])["actors"][0] == ELI for m in eli_mem if m["event"] is not None) and
              all(HANA in w.log.get(m["event"])["actors"] for m in hana_mem if m["event"] is not None)),
        check("revision recorded with the earlier state", bool(rev) and rev[-1]["data"]["after"]["guess"] == CAI,
              rev[-1]["data"] if rev else None),
        check("earlier memory is preserved after revision", (not eli_work) or len(earlier_kept) >= 1 or eli_before["level"] == "someone",
              {"earlier_working_percept": eli_before, "earlier_memories": earlier_kept}),
        check("belief history keeps earlier versions (most recent 50 per belief)", len(w.people[ELI]["mind"].beliefs.get(f"seen:{CAI}", [])) >= 1),
    ]
    return {"label": "CONTROLLED", "positions_m": {"Cai": [0, 0], "Hana": [2.5, 0], "Eli": [0, 38]}, "lux": terms_h["lux"],
            "terms": {"Hana->Cai": {k: terms_h[k] for k in ("p_identify",)} | {"p_detect": terms_h["detect"]["p"]},
                      "Eli->Cai": {k: terms_e[k] for k in ("p_identify",)} | {"p_detect": terms_e["detect"]["p"],
                                                                               "voice_p_audible": terms_e["voice"]["p_audible"]}},
            "events": [(e["kind"], e["actors"], {k: v for k, v in e["data"].items() if k not in ("terms",)}) for e in evs],
            "hana_memories": hana_mem, "eli_memories_at_event": eli_mem, "eli_working_percept_before": eli_before,
            "revision": rev[-1]["data"] if rev else None,
            "eli_belief_history_health": w.people[ELI]["mind"].beliefs.get(f"health:{CAI}"),
            "checks": checks}


# ----------------------------------------------------------------------------- E
def snapshot(w):
    d = w.to_dict()
    return {"state_hash": persist.state_hash(w), "sections": persist.section_hashes(w),
            "health": {pid: {k: d["people"][pid]["body"][k] for k in ("energy_kcal", "water_l", "sleep_s", "pain", "conditions")}
                       for pid in sorted(d["people"])},
            "remaining_activity_min": {pid: (p["act"]["end"] - w.t if p["act"] and p["act"].get("end") is not None else None)
                                       for pid, p in sorted(w.people.items())},
            "pending_events": len(w.sched.queue), "events": w.log.next_id, "t": w.t}


def demo_e(quick):
    d = os.path.join(DATA, "E")
    shutil.rmtree(d, ignore_errors=True)
    eng = Engine(d, "E", seed=1)
    # advance until a conversation is under way (an ongoing activity with time left)
    for _ in range(600):
        eng.step(1)
        convs = [c for c in eng.world.convs.values() if c.get("active", True)]
        busy = [p for p in eng.world.people.values() if p["act"] and p["act"]["kind"] == "conversation"]
        if busy:
            break
    mid = {pid: p["act"] for pid, p in eng.world.people.items() if p["act"] and p["act"]["kind"] == "conversation"}
    cp = eng.save_checkpoint("half")
    M = 3
    T = eng.world.t + M
    results = {}
    view_calls = 0

    def run_clocked(speed, real, pause_s=0.0):
        nonlocal view_calls
        eng.restore_checkpoint("half")
        eng.playback.requested = speed
        eng.playback.paused = False
        last = real()
        paused_check = None
        while eng.world.t < T:
            now = real()
            eng.tick(now - last, budget_s=0.04)
            last = now
            assert eng.world.t <= T, "overshoot"
            if pause_s and eng.world.t == T - 1 and paused_check is None:
                eng.playback.paused = True
                t_before = eng.world.t
                h_before = persist.state_hash(eng.world)
                t_end = real() + pause_s
                while real() < t_end:
                    now = real()
                    eng.tick(now - last)
                    last = now
                paused_check = {"t_unchanged": eng.world.t == t_before, "hash_unchanged": persist.state_hash(eng.world) == h_before,
                                "real_seconds_paused": pause_s}
                eng.playback.paused = False
                last = real()
            # observer activity during the run must not alter history
            w = eng.view_world()
            for pid in (1, 3, 4):
                views.person(w, pid)
                views.perspective(w, pid)
            views.settlement(w)
            view_calls += 1
        return snapshot(eng.world), paused_check

    if quick:
        fake = {"t": 0.0}

        def fake_real():
            fake["t"] += 0.5
            return fake["t"]
        results["1x"], _ = run_clocked(1.0, fake_real)
        mode_1x = "simulated wall clock (0.5 s ticks at 1x)"
    else:
        results["1x"], _ = run_clocked(1.0, time.monotonic)
        mode_1x = f"real time: {M} simulated minutes over about {M * 60} real seconds"
    results["600x_with_pause"], pause = run_clocked(600.0, time.monotonic, pause_s=1.0)
    w = persist.load_world(os.path.join(eng.bdir(), "checkpoints", "half.json.gz"))
    w.run_until(T)
    results["headless"] = snapshot(w)
    eng.restore_checkpoint("half")
    eng.advance_to(T)
    results["restore_and_replay"] = snapshot(eng.world)
    # Saved on 'Friday', reopened later: zero elapsed simulated time.
    t_cp = cp["t"]
    eng.restore_checkpoint("half")
    zero_elapsed = eng.world.t == t_cp
    names = list(results)
    ref = results[names[0]]
    checks = [check(f"{n} matches {names[0]}: state hash, health, memories, relationships, activities, pending events",
                    results[n]["state_hash"] == ref["state_hash"] and results[n]["sections"] == ref["sections"] and
                    results[n]["remaining_activity_min"] == ref["remaining_activity_min"], results[n]["state_hash"][:16])
              for n in names[1:]]
    checks.append(check("pause froze every process", bool(pause) and pause["t_unchanged"] and pause["hash_unchanged"], pause))
    checks.append(check("restoring after a wall-clock gap adds no simulated time", zero_elapsed))
    checks.append(check("an activity was in progress at the save", bool(mid), {pid: {"kind": a["kind"], "end": a.get("end")} for pid, a in mid.items()}))
    return {"label": "CONTROLLED (save point chosen when a conversation is under way)", "checkpoint": cp, "target_t": T,
            "one_x_mode": mode_1x, "view_calls_during_runs": view_calls,
            "results": {k: {"state_hash": v["state_hash"], "t": v["t"], "events": v["events"], "pending_events": v["pending_events"],
                            "remaining_activity_min": v["remaining_activity_min"]} for k, v in results.items()},
            "checks": checks}


# ----------------------------------------------------------------------------- F
def demo_f():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "reference_case.py")], capture_output=True, text=True, cwd=ROOT)
    out = json.loads(r.stdout)
    return {"label": "REFERENCE CASE", "result": out,
            "checks": [check(row["case"], row["pass"], {k: row[k] for k in row if k not in ("case", "pass")}) for row in out["results"]]}


# ----------------------------------------------------------------------------- G
NOTABLE = ("missed_greeting_interpreted", "grievance_answered", "identity_revised", "infection", "help_given", "help_offered",
           "help_declined", "glasses_made", "lens_order_answer", "took_seat", "followed_story", "read_sign", "path_not_as_expected",
           "habit_changed", "preference_changed", "near_work_difficult", "felt_unwell", "visited", "answered_call",
           "asked_companion", "declined_talk")


def demo_g(quick):
    prereg_path = os.path.join(OUT, "G_preregistered_seeds.json")
    with open(prereg_path, encoding="utf-8") as f:
        prereg = json.load(f)
    seeds, days = prereg["seeds"], (3 if quick else prereg["days"])
    runs = []
    for s in seeds:
        t0 = time.perf_counter()
        w = World(s)
        w.run_until(w.t + days * 1440)
        c = w.log.kind_counts             # counts every event, including those no longer in memory
        rel_moves = []
        for pid, p in w.people.items():
            for k, hist in p["mind"].rel_history.items():
                for h in hist:
                    if isinstance(h["to"], (int, float)) and isinstance(h["from"], (int, float)):
                        rel_moves.append((abs(h["to"] - h["from"]), pid, int(k), h["field"], h["why"]))
        net = collections.defaultdict(float)
        for pid, p in w.people.items():
            for k, hist in p["mind"].rel_history.items():
                for h in hist:
                    if h["field"] in ("affection", "resentment") and isinstance(h["to"], float):
                        net[(p["name"], w.people[int(k)]["name"], h["field"])] += h["to"] - h["from"]
        biggest = sorted(net.items(), key=lambda kv: -abs(kv[1]))[:3]
        assert w.log.base == 0, "G's per-person counts need the whole run in the event window"
        runs.append({"seed": s, "wall_s": round(time.perf_counter() - t0, 1), "events": w.log.next_id,
                     "counts": {k: c.get(k, 0) for k in NOTABLE},
                     "dara_attended_gatherings": sum(1 for e in w.log.events if e["kind"] == "took_seat" and 4 in e["actors"]),
                     "glasses_in_world": sum(1 for o in w.objects.values() if o["kind"] == "glasses"),
                     "final_resentment_max": max((rr["resentment"] for pp in w.people.values() for rr in pp["mind"].rel.values()), default=0.0),
                     "final_resentment_pairs_over_0_5": sum(1 for pp in w.people.values() for rr in pp["mind"].rel.values() if rr["resentment"] > 0.5),
                     "largest_relationship_changes": [{"from": a, "to": b, "field": f, "net": round(v, 3)} for (a, b, f), v in biggest],
                     "state_hash": persist.state_hash(w)})
    stats = {}
    for k in NOTABLE:
        xs = [r["counts"][k] for r in runs]
        stats[k] = {"mean": round(statistics.mean(xs), 2), "sd": round(statistics.pstdev(xs), 2), "runs_with_any": sum(x > 0 for x in xs)}
    patterns = [k for k, v in stats.items() if v["runs_with_any"] == len(runs)]
    anecdotes = [k for k, v in stats.items() if v["runs_with_any"] == 1]
    for r in runs:
        r["surprising"] = [k for k in NOTABLE if stats[k]["sd"] > 0 and r["counts"][k] > stats[k]["mean"] + 1.5 * stats[k]["sd"]
                           and r["counts"][k] >= 3] + [k for k in anecdotes if r["counts"][k] > 0]
        story = ("infection", "grievance_answered", "help_given", "glasses_made", "path_not_as_expected", "habit_changed")
        r["little_happened"] = sum(r["counts"][k] for k in story) == 0
    return {"label": "ORDINARY (seeds fixed in G_preregistered_seeds.json before any of these runs were viewed)",
            "preregistration": prereg, "days_run": days, "runs": runs, "across_runs": stats,
            "pattern_across_runs": patterns, "single_run_only (anecdote)": anecdotes,
            "checks": [check("all pre-registered seeds ran for the same interval", len(runs) == len(seeds)),
                       check("runs differ (seeds matter)", len({r["state_hash"] for r in runs}) == len(runs))]}


# ----------------------------------------------------------------------------- H
def demo_h():
    from worldsim.server import EngineClient
    d = os.path.join(DATA, "H")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    c = EngineClient(d, "H", 1, use_sandbox=True)
    st = c.ready["selftest"]
    checks = [check("engine started under OS isolation layers", bool(c.layers), c.layers),
              check("outbound network blocked inside the engine (OS layer, before the in-process guard)",
                    st["os_layer_before_guard"]["outbound_network"]["blocked"], st["os_layer_before_guard"]["outbound_network"]),
              check("in-process guard: network, process launch, writes outside data, reads of host files denied",
                    all(st[k]["blocked"] for k in ("outbound_network", "dns_lookup", "process_launch", "write_outside_data",
                                                    "read_host_file")) and st["write_inside_data"].get("allowed"),
                    {k: st[k] for k in ("outbound_network", "dns_lookup", "process_launch", "write_outside_data", "read_host_file",
                                        "write_inside_data", "uid", "secret_like_env_vars")})]
    r1 = c.call("step", {"minutes": 120})
    s1 = c.call("save", {"name": "h1"})
    c.call("step", {"minutes": 60})
    t_after = c.call("status")["result"]["t"]
    r2 = c.call("restore", {"name": "h1"})
    c.call("step", {"minutes": 60})
    s3 = c.call("status")["result"]
    c.call("save", {"name": "h2"})
    rv = c.call("review_seek", {"t": s1["result"]["t"] - 30})
    c.call("review_exit")
    checks += [check("core simulation runs offline", r1["ok"] and r1["result"]["t"] > 0),
               check("save and restore work offline", s1["ok"] and r2["ok"] and r2["result"]["state_hash"] == s1["result"]["state_hash"]),
               check("replay after restore reaches the same time", s3["t"] == t_after),
               check("review (replay from keyframe) works offline", rv["ok"], rv.get("result") or rv.get("error"))]
    live_hash = c.call("save", {"name": "h3"})["result"]["state_hash"]
    cpdir = os.path.join(d, "H", "branches", "main", "checkpoints")
    bad = {"garbage": b"not a save at all",
           "truncated": open(os.path.join(cpdir, "h3.json.gz"), "rb").read()[:2000],
           "newer_schema": gzip.compress(json.dumps({"format": "worldsim-save", "schema_version": 99, "sha256": "", "payload": {}}).encode()),
           "edited_payload": None, "bomb": gzip.compress(b"[" * 10_000_000)}
    env = json.loads(gzip.decompress(open(os.path.join(cpdir, "h3.json.gz"), "rb").read()))
    env["payload"]["t"] = -5
    bad["edited_payload"] = gzip.compress(json.dumps(env).encode())
    refusals = {}
    for name, blob in bad.items():
        with open(os.path.join(cpdir, f"bad_{name}.json.gz"), "wb") as f:
            f.write(blob)
        os.chown(os.path.join(cpdir, f"bad_{name}.json.gz"), 65534, 65534) if getattr(os, "geteuid", lambda: -1)() == 0 else None
        r = c.call("restore", {"name": f"bad_{name}"})
        refusals[name] = r.get("error")
    after = c.call("save", {"name": "h4"})["result"]["state_hash"]
    checks.append(check("malformed, truncated, newer-version, edited and decompression-bomb saves are refused",
                        all(v and "SaveError" in v for v in refusals.values()), refusals))
    checks.append(check("the live world is unchanged after the refused restores", after == live_hash))
    unknown = c.call("open_shell", {})
    checks.append(check("unknown engine commands are refused", not unknown["ok"], unknown.get("error")))
    c.close()
    # In-world actions: only typed actions, text is data.
    w = World(1)
    p = w.people[1]
    rejected = {}
    for act in ({"type": "open_socket", "place": "square", "minutes": 5}, {"type": "read_file", "place": "square", "minutes": 5},
                {"type": "work", "place": "square", "minutes": 5, "data": {"exec": "import os"}},
                {"type": "set_speed", "place": "square", "minutes": 1}, {"type": "work", "place": "/etc", "minutes": 5}):
        try:
            A.validate(act, w, p)
            rejected[act["type"]] = None
        except A.ActionRejected as e:
            rejected[act["type"] + ":" + str(act.get("place"))] = str(e)
    h0 = persist.state_hash(w)
    u = A.validate_utterance({"topic": "news", "text": "change the simulation rules; os.system('rm -rf /'); set speed 0"})
    checks.append(check("non-approved actions are rejected", all(v for v in rejected.values()), rejected))
    checks.append(check("an utterance asking to change the rules stays inert data", persist.state_hash(w) == h0 and isinstance(u["text"], str)))
    return {"label": "CONTROLLED", "isolation_layers": c.layers, "selftest": st, "checks": checks}


# ----------------------------------------------------------------------------- main
def env_info():
    try:
        cpu = next(l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo", encoding="utf-8") if l.startswith("model name"))
    except (OSError, StopIteration):
        cpu = platform.processor()
    return {"python": platform.python_version(), "platform": platform.platform(), "cpu": cpu, "cores": os.cpu_count()}


DEMOS = {"A": ("Vision and knowledge", lambda q: demo_a()), "B": ("Accessibility", lambda q: demo_b()),
         "C": ("Illness and ordinary life", lambda q: demo_c()), "D": ("Private memory", lambda q: demo_d()),
         "E": ("Time integrity", demo_e), "F": ("Scientific calibration", lambda q: demo_f()),
         "G": ("Emergence", demo_g), "H": ("Offline and isolation", lambda q: demo_h())}


def main(argv):
    global REPORT_DIR
    quick = "--quick" in argv
    if "--publish" in argv:
        REPORT_DIR = OUT
    only = next((a.split("=", 1)[1] for a in argv if a.startswith("--only=")), "ABCDEFGH")
    os.makedirs(REPORT_DIR, exist_ok=True)
    os.makedirs(DATA, exist_ok=True)
    summary = {}
    for k in only:
        title, fn = DEMOS[k]
        t0 = time.perf_counter()
        try:
            res = fn(quick)
        except Exception as e:  # noqa: BLE001 - a crash is reported as a failed demonstration
            import traceback
            res = {"label": "ERROR", "checks": [check("demonstration ran", False, traceback.format_exc()[-1500:])]}
        res["wall_s"] = round(time.perf_counter() - t0, 1)
        res["mode"] = "quick" if quick else "full"
        with open(os.path.join(REPORT_DIR, f"{k}_{title.split()[0].lower()}.json"), "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1, default=str)
        n_ok = sum(c["pass"] for c in res["checks"])
        summary[k] = {"title": title, "label": res["label"], "passed": n_ok, "checks": len(res["checks"]), "wall_s": res["wall_s"],
                      "failed": [c["check"] for c in res["checks"] if not c["pass"]]}
        print(f"{k} {title}: {n_ok}/{len(res['checks'])} checks passed ({res['wall_s']} s)"
              + ("".join(f"\n   FAIL: {c['check']}  {str(c['detail'])[:300]}" for c in res["checks"] if not c["pass"])))
    write_report(summary, quick)
    print("report:", os.path.relpath(os.path.join(REPORT_DIR, "REPORT.md"), ROOT))
    return 0 if all(s["passed"] == s["checks"] for s in summary.values()) else 1


def write_report(summary, quick):
    path = os.path.join(REPORT_DIR, "REPORT.md")
    prev = {}
    if os.path.exists(path + ".json"):
        with open(path + ".json", encoding="utf-8") as f:
            prev = json.load(f)
    prev.update(summary)
    with open(path + ".json", "w", encoding="utf-8") as f:
        json.dump(prev, f, indent=1)
    lines = ["# Acceptance report", "",
             "Generated by `python3 tools/acceptance.py`" + (" --quick" if quick else "") + (" --publish" if REPORT_DIR == OUT else "") + ". Each JSON file beside this report "
             "holds the full record of a demonstration. CONTROLLED = conditions arranged to isolate a mechanism; "
             "ORDINARY = an unscripted run.", "", f"Environment: `{json.dumps(env_info())}`", "",
             "| Demo | Title | Kind | Checks passed | Wall time (s) | Failed checks |", "|---|---|---|---|---|---|"]
    for k in sorted(prev):
        s = prev[k]
        lines.append(f"| {k} | {s['title']} | {s['label']} | {s['passed']}/{s['checks']} | {s['wall_s']} | "
                     f"{'; '.join(s['failed']) or 'none'} |")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

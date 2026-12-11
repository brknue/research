"""Read-only views for the observatory (rule OBS-READONLY-01).

Every function takes a World and returns plain data. None of them draws a
random number, schedules an event or creates a record.
tests/test_persist_time_security.py checks this by comparing state hashes of
runs with and without every view called at each tick.

Each view labels what kind of knowledge it shows:
  "model state"     the engine's underlying truth (inhabitants do not have it)
  "their belief"    a specific inhabitant's memory or belief
"""
from __future__ import annotations

import math

from .clock import fmt_time
from .astro import sky, stars
from .world import settlement as S
from .world.vision import Eye

ENGINE_ONLY_KINDS = {"weather_day", "well_level_crossed", "infection", "condition_stage", "intervention"}


def _rel(m, other):
    return m.rel.get(str(other))


def universe(w) -> dict:
    st = w.star
    pos = sky.star_position(st, w.t)
    light = sky.outdoor_lux(st, w.t, w.env["cloud"])
    return {
        "label": "model state",
        "path": ["Bounded region (origins mode runs separately)", "Star system", "Planet", "Settlement: Riverbend"],
        "star": {"mass_msun": st.star_mass_msun, "age_gyr": st.star_age_gyr,
                 "luminosity_lsun": stars.luminosity_lsun(st.star_mass_msun, st.star_age_gyr),
                 "main_sequence_lifetime_gyr": stars.ms_lifetime_gyr(st.star_mass_msun),
                 "rules": ["ASTRO-MLR-01", "ASTRO-TMS-01", "ASTRO-LUM-01"]},
        "planet": {"a_au": st.a_au, "e": st.e, "obliquity_deg": st.obliquity_deg, "year_days": st.year_days(),
                   "solar_day_min": st.solar_day_min, "distance_now_au": pos["r_au"],
                   "star_declination_deg": math.degrees(pos["dec_rad"]),
                   "rules": ["ASTRO-ORBIT-01", "ASTRO-KEPLER-02"]},
        "site": {"latitude_deg": st.latitude_deg, "solar_elevation_deg": light["elev_deg"], "outdoor_lux": light["lux"],
                 "cloud_fraction": w.env["cloud"], "day_length_h": sky.day_length_hours(st, w.t),
                 "temperature_c": S.temperature_c(w.env, w.t), "daily_toa_w_m2": w.env.get("toa_w_m2"),
                 "rules": ["SKY-ELEV-01", "SKY-ILLUM-01", "SKY-CLOUD-01", "SKY-TWILIGHT-01", "ENV-TEMP-01"]},
    }


def settlement(w) -> dict:
    places = []
    for pid, p in w.places.items():
        here = [q for q in sorted(w.people) if w.people[q]["place"] == pid]
        places.append({"id": pid, "label": p["label"], "x": p["x"], "y": p["y"], "indoor": p["indoor"],
                       "people": here, "lux": round(S.place_lux(w.places, pid, w.star, w.env, w.t, w.lamps), 3),
                       "noise_db": round(w.noise(pid), 1)})
    access = {}
    wet = w.env["rain_24h"] > 3.0
    for qid in sorted(w.people):
        q = w.people[qid]
        row = {}
        for dest in ("square", "well", "river", "hall", "workshop", "garden"):
            r = S.plan_route(q["home"], dest, w.edges, q["body"].mobility.to_dict(), wet, q["felt"]["pain"],
                             q["body"].fatigue_multiplier())
            row[dest] = None if r is None else {"minutes": round(r["time_s"] / 60, 1), "steps": r["steps"],
                                                "via": [l["edge"] for l in r["legs"]]}
        access[q["name"]] = row
    return {"label": "model state", "places": places, "edges": list(w.edges.values()),
            "env": {k: w.env[k] for k in ("wet", "rain_mm", "cloud", "temp_mean_c", "soil_mm", "well_l", "garden_kcal")},
            "well_low_threshold_l": S.WELL_LOW_L, "weather_history": w.env["history"][-60:],
            "households": w.households, "market_food_kcal": w.market_food_kcal,
            "access_from_home": access, "access_note": "Routes computed from the true path network; "
            "inhabitants plan with their own beliefs, which may be out of date.",
            "people": [{"id": q, "name": w.people[q]["name"], "place": w.people[q]["place"],
                        "activity": (w.people[q]["act"] or {}).get("kind")} for q in sorted(w.people)]}


def person(w, pid: int) -> dict:
    p = w.people[pid]
    b, m = p["body"], p["mind"]
    act = p["act"]
    act_view = None
    if act:
        act_view = {"kind": act["kind"], "since": fmt_time(act["start"]), "remaining_min": max(0, act.get("end", w.t) - w.t),
                    "place": act.get("place"), "data": act.get("data")}
        if act["kind"] == "travel":
            act_view.update({"to": act["then"]["place"], "for": act["then"]["kind"], "leg": act["leg"],
                             "legs": [l["edge"] for l in act["legs"]]})
    others_view = {}
    for qid in sorted(w.people):
        if qid == pid:
            continue
        bel = w.people[qid]["mind"].beliefs
        rec = {k: v[-1] for k, v in bel.items() if k in (f"health:{pid}", f"eyesight:{pid}", f"seen:{pid}")}
        if rec:
            others_view[w.people[qid]["name"]] = rec
    g = w.objects.get(p["glasses"]) if p["glasses"] else None
    return {
        "id": pid, "name": p["name"], "role": p["role"], "household": p["household"], "place": p["place"],
        "life_stage": "child" if b.age_years < 13 else ("adolescent" if b.age_years < 18 else
                                                         ("older adult" if b.age_years >= 60 else "adult")),
        "age_years": round(b.age_years, 2),
        "activity": act_view, "paused_activity": p.get("paused"),
        "body_model_state": {"label": "model state (the person does not see these numbers)",
                             "eyes": [e.to_dict() for e in b.eyes], "ears": b.ears.to_dict(),
                             "mobility": b.mobility.to_dict(), "pupil_scale": b.pupil_scale,
                             "hand_dexterity": b.hand_dexterity, "energy_deficit_kcal": round(b.energy_kcal),
                             "water_deficit_l": round(b.water_l, 2), "sleep_pressure": round(b.sleep_s, 3),
                             "exertion_kj": round(b.exertion_kj), "pain_0_10": b.pain, "asleep": b.asleep,
                             "conditions": b.conditions, "condition_note": p["condition_note"]},
        "felt": {"label": "what the person feels", **p["felt"]},
        "observed_by_others": {"label": "other people's beliefs about this person", **others_view},
        "diagnosis": {"label": "named explanation", "value": None,
                      "note": "no one in this society has a role that names illnesses yet"},
        "aids": {"glasses": g, "worn": p["glasses_worn"], "habit_wear_outdoors": p["glasses_habit"]},
        "skills": m.skills, "preferences": m.prefs, "knowledge": m.knowledge, "goals": m.goals,
        "traits": p["traits"],
        "relationships": {w.people[int(k)]["name"]: {"id": int(k), **{f: r[f] for f in ("familiarity", "affection",
                          "resentment", "gratitude", "dependence", "commitment")},
                          "trust_promises_mean": round(r["trust_promises"][0] / sum(r["trust_promises"]), 3)}
                          for k, r in sorted(m.rel.items(), key=lambda kv: int(kv[0]))},
        "memories": m.memories[-80:],
        "beliefs": {k: v for k, v in m.beliefs.items() if not k.startswith(("edge:", "coat:", "role:", "name:"))},
        "names_known": {"label": "names this person believes (SOC-NAME-01); 'correct' is engine truth, hidden from them",
                        **{w.people[int(k[5:])]["name"]: {"believed": h[-1]["value"], "confidence": h[-1]["confidence"],
                                                         "source": h[-1].get("note", h[-1]["source"]),
                                                         "correct": h[-1]["value"] == w.people[int(k[5:])]["name"]}
                           for k, h in sorted(m.beliefs.items()) if k.startswith("name:")}},
        "liking_for_work": p.get("liking", {}),
        "mood": {"valence": p["mind"].mood["valence"], "loneliness": p["mind"].mood["loneliness"],   # MIND-MOOD-01
                 "recent_causes": [h["why"] for h in p["mind"].mood_history[-5:]]},
        "working_memory": m.working[-10:],
        "decisions": p["decisions"][-30:],
        "recent_events": w.log.for_actor(pid, limit=60),
    }


def relationship(w, a: int, b: int) -> dict:
    out = {"a": a, "b": b, "names": [w.people[a]["name"], w.people[b]["name"]]}
    for x, y in ((a, b), (b, a)):
        m = w.people[x]["mind"]
        r = _rel(m, y)
        hist = m.rel_history.get(str(y), [])
        out[f"view_of_{x}"] = {"label": f"{w.people[x]['name']}'s side (their own record)", "now": r, "changes": hist[-80:],
                               "memories": [mm for mm in m.memories if y in mm["about"]][-40:],
                               "beliefs": {k: v for k, v in m.beliefs.items() if k.endswith(f":{y}") or
                                           (k.startswith("snub:") and v[-1]["value"].get("who") == y)}}
    shared = []
    ids_a = set(e["id"] for e in w.log.for_actor(a, limit=5000))
    for e in w.log.for_actor(b, limit=5000):
        if e["id"] in ids_a:
            shared.append(e)
    one_sided = []
    for x, y in ((a, b), (b, a)):
        for e in w.log.for_actor(x, limit=5000):
            truth = e["data"].get("engine_truth", {})
            if (truth.get("target") == y or truth.get("figure_was") == y or e["data"].get("about") == y) and e["id"] not in ids_a & set():
                one_sided.append(e)
    out["shared_encounters"] = sorted(shared, key=lambda e: e["id"])[-80:]
    out["one_sided_events"] = {"label": "events only one person took part in (the other was not told)",
                               "events": sorted(one_sided, key=lambda e: e["id"])[-80:]}
    return out


def perspective(w, pid: int) -> dict:
    p = w.people[pid]
    others = []
    for qid in sorted(w.people):
        if qid == pid or w.people[qid]["place"] != p["place"]:
            continue
        terms = w.perception_terms(p, w.people[qid])
        wm = next((x for x in reversed(p["mind"].working) if w.figures.get(x["handle"]) == qid), None)
        others.append({"engine_truth_id": qid, "engine_truth_name": w.people[qid]["name"],
                       "model_probabilities": terms,
                       "their_current_percept": wm,
                       "visual_approximation": {"label": "model approximation, not what the person sees",
                                                "blur_arcmin": terms["face"].get("blur_arcmin", 0.0),
                                                "mar_arcmin": terms["face"].get("mar_arcmin")}})
    lux = S.place_lux(w.places, p["place"], w.star, w.env, w.t, w.lamps)
    d_sign = None
    if p["place"] == w.sign["place"]:
        d_sign = math.hypot(p["pos"][0] - w.sign["x"], p["pos"][1] - w.sign["y"])
    return {"person": pid, "name": p["name"], "time": fmt_time(w.t), "place": p["place"], "lux": lux,
            "noise_db": round(w.noise(p["place"]), 1), "glasses_worn": p["glasses_worn"],
            "others_here": others, "sign_distance_m": d_sign,
            "felt": p["felt"], "believes": {"label": "their belief", "working_memory": p["mind"].working[-8:]}}


def event(w, eid: int) -> dict:
    e = w.log.get(eid)
    if e is None:
        raise KeyError("no such event")
    return {"event": e, "upstream": w.log.upstream(eid), "downstream": w.log.downstream(eid),
            "engine_only": e["kind"] in ENGINE_ONLY_KINDS or e["data"].get("visibility") == "engine",
            "time": fmt_time(e["t"])}


def why(w, a: int, b: int, since_t: int | None = None) -> dict:
    """'Why did a walk past b, and did either learn what happened?'"""
    since_t = since_t if since_t is not None else w.t - 2 * 1440
    rows = []
    for e in w.log.for_actor(a, limit=20000):
        if e["t"] < since_t:
            break
        d = e["data"]
        truth = d.get("engine_truth", {})
        if e["kind"] in ("uncertain_figure_choice",) and (truth.get("figure_was") == b or d.get("candidate") == b):
            rows.append({"who": a, "event": e, "upstream": w.log.upstream(e["id"], 2)})
        if e["kind"] == "percept" and truth.get("target") == b:
            rows.append({"who": a, "event": e})
    for e in w.log.for_actor(b, limit=20000):
        if e["t"] < since_t:
            break
        if e["kind"] == "missed_greeting_interpreted" and e["data"].get("about") == a:
            rows.append({"who": b, "event": e})
    learned = [e for e in w.log.for_actor(a, limit=20000) if e["kind"] == "grievance_answered" and b in e["actors"]]
    revised = [e for e in w.log.for_actor(a, limit=20000) if e["kind"] == "identity_revised"]
    return {"a": a, "b": b, "rows": sorted(rows, key=lambda r: r["event"]["id"]),
            "learned": learned, "identity_revisions_by_a": revised[-10:]}


ACTIVITY_WORDS = {
    "sleep": "sleeping", "eat": "eating", "drink": "drinking", "travel": "walking", "fetch_water": "fetching water",
    "draw_water": "drawing water", "work": "working", "rest": "resting", "conversation": "talking",
    "collect_food": "collecting food", "attend_gathering": "at the gathering", "help_water": "helping carry water",
    "visit": "visiting", "harvest": "harvesting", "market": "at the market", "idle": "idle",
    "apprentice": "learning a craft", "fetch_food_for": "fetching food to give", "deliver_food": "bringing food",
    "fetch_gift": "fetching a gift", "deliver_gift": "bringing a gift",
}


def _leg_position(w, p) -> dict | None:
    """Where a walking person is along the current path: an observer approximation (straight line between the two
    places, progress from the time left on the leg). Read-only; draws nothing."""
    a = p["act"]
    leg = a["legs"][a["leg"]]
    edge = w.edges[leg["edge"]]
    tr = S.edge_traverse(p["body"].mobility.to_dict(), edge, w.env["rain_24h"] > 3.0, p["felt"]["pain"],
                         p["body"].fatigue_multiplier())
    total = max(1, math.ceil((tr or leg)["time_s"] / 60))
    frac = max(0.0, min(1.0, 1.0 - (a["end"] - w.t) / total))
    src, dst = w.places[p["place"]], w.places[leg["to"]]
    return {"x": src["x"] + (dst["x"] - src["x"]) * frac, "y": src["y"] + (dst["y"] - src["y"]) * frac,
            "edge": leg["edge"], "from": p["place"], "to": leg["to"], "progress": round(frac, 3),
            "leg_end_t": a["end"], "destination": a["then"]["place"], "purpose": a["then"]["kind"]}


def living_map(w) -> dict:
    """Everything the living map draws, in one read (rules OBS-MAP-01, OBS-READONLY-01). Positions are in metres on the
    settlement plane; all values are model state."""
    light = sky.outdoor_lux(w.star, w.t, w.env["cloud"])
    places = []
    for pid, p in w.places.items():
        places.append({"id": pid, "label": p["label"], "x": p["x"], "y": p["y"], "half": p["half"],
                       "indoor": p["indoor"], "lux": round(S.place_lux(w.places, pid, w.star, w.env, w.t, w.lamps), 3)})
    edges = [{"id": k, "a": e["a"], "b": e["b"], "steps": e["steps"], "surface": e["surface"], "width_m": e["width_m"], "length_m": e["length_m"],
              "open": e["open"], "slope_pct": e["slope_pct"]} for k, e in w.edges.items()]
    people = []
    for qid in sorted(w.people):
        q = w.people[qid]
        act = q["act"]
        kind = act["kind"] if act else "idle"
        if q["body"].asleep:
            kind = "sleep"
        rec = {"id": qid, "name": q["name"], "role": q["role"], "household": q["household"], "place": q["place"],
               "activity": kind, "activity_words": ACTIVITY_WORDS.get(kind, kind.replace("_", " ")),
               "asleep": q["body"].asleep, "mobility": q["body"].mobility.mode,
               "felt": {k: q["felt"].get(k, 0.0) for k in ("unwell", "pain", "fatigue", "hunger", "thirst")},
               "walking": None, "talking_with": [], "last_decision": None}
        place = w.places[q["place"]]
        rec["x"], rec["y"] = place["x"] + q["pos"][0], place["y"] + q["pos"][1]
        if act and act["kind"] == "travel":
            rec["walking"] = _leg_position(w, q)
            rec["x"], rec["y"] = rec["walking"]["x"], rec["walking"]["y"]
        if act and act["kind"] == "conversation" and act.get("conv") in w.convs:
            rec["talking_with"] = [m for m in w.convs[act["conv"]]["members"] if m != qid]
        if q["decisions"]:
            d = q["decisions"][-1]
            rec["last_decision"] = {"t": d["t"], "time": fmt_time(d["t"]), "situation": d["situation"],
                                    "chosen": d["chosen"],
                                    "options": sorted(({"action": o["action"], "utility": o["utility"]} for o in d["options"]),
                                                      key=lambda o: -o["utility"])[:5]}
        people.append(rec)
    return {"label": "model state", "t": w.t, "time": fmt_time(w.t),
            "light": {"outdoor_lux": round(light["lux"], 3), "sun_elevation_deg": round(light["elev_deg"], 2)},
            "weather": {k: w.env[k] for k in ("wet", "rain_mm", "cloud", "temp_mean_c")},
            "temperature_c": round(S.temperature_c(w.env, w.t), 1),
            "places": places, "edges": edges, "people": people,
            "households": sorted(w.households)}

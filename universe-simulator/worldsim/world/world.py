"""Inhabited world engine (rules SIM-*, PERC-*, SOC-*, CARE-*, ACT-*).

The world advances only through scheduled events on an integer-minute clock.
``run_until(t)`` processes every event up to ``t`` and nothing else touches
world state. Observers read; they never write (see engine.py for the split
between read and control commands).

Causal path implemented for every inhabitant:
  world state -> senses (vision.py, hearing.py, felt body) -> attention
  -> percept with uncertainty -> memory / belief (mind.py)
  -> decision (options and scores recorded) -> typed action (actions.py)
  -> state change -> other people's senses ...
"""
from __future__ import annotations

import collections
import math

from ..astro import sky
from ..clock import Scheduler, PRIO_ENV, PRIO_BODY, PRIO_PERCEPT, PRIO_SOCIAL, PRIO_AGENT, fmt_time
from ..events import EventLog, cause, json_native
from ..rng import Stream, key_hash
from . import settlement as S
from . import scenarios as SC
from .body import Body, Mobility, circadian_c, new_infection, resp_severity, knee_pain, RESP_TRANSMISSION_PER_HOUR_CLOSE
from .hearing import Ears, speech_task
from .mind import Mind
from .vision import Eye, Lens, binocular_task, FACE_DETAIL_M, FACE_CONTRAST, BODY_DETAIL_M, APPEARANCE_DETAIL_M
from . import actions as A

SCHEMA_VERSION = 2
GLANCE_MIN = 2
BODY_TICK_MIN = 15
PUBLIC = {"square", "well", "river", "garden", "workshop", "hall", "hall_front", "hill_road"}
COAT_REFLECTANCE = {"light": 0.6, "dark": 0.1}
BACKGROUND_REFLECTANCE = 0.25
SKIN_REFLECTANCE = 0.3
ID_CONFIDENCE = 0.6


NAME_TOPICS = ("introduce_self", "ask_name", "ask_who")


def _pair(a, b):
    return f"{min(a, b)}-{max(a, b)}"


def _logit_softmax(utils, temp=0.15):
    m = max(utils)
    return [math.exp((u - m) / temp) for u in utils]


EVENT_WINDOW_DAYS = 14   # days of events kept in memory (design; older events live in the engine's events.jsonl)


class World:
    def __init__(self, seed: int, config: dict | None = None):
        cfg = {"scenario": SC.SCENARIO_ID, "mode": "inhabited", "control": "ordinary",
               "weather_pain_hypothesis": False, "infection_import_per_day": 1 / 90.0,
               "fidelity": "full", "start_day": 120, "seeded_interventions": []}
        cfg.update(config or {})
        self.cfg = cfg
        self.seed = seed
        self.t = cfg["start_day"] * 1440 + 6 * 60
        # Rules: ORIG-BRIDGE-01. The star and orbit come from an origins run when given.
        self.star = sky.StarSystem(**cfg["star_system"]) if cfg.get("star_system") else sky.StarSystem()
        self.places = S.initial_places()
        self.edges = S.initial_edges()
        self.env = S.new_env(self.star, self.t)
        self.log = EventLog()
        self.sched = Scheduler()
        self.streams: dict[str, int] = {}
        self.people: dict[int, dict] = {}
        self.objects: dict[str, dict] = {}
        self.figures: dict[str, int] = {}
        self.expectations: list[dict] = []
        self.convs: dict[str, dict] = {}
        self.greeted: dict[str, int] = {}
        self.lamps: dict[str, float] = {"workshop": S.WORKSHOP_LAMP_LUX}
        self.households: dict[str, dict] = {}
        self.market_food_kcal = 40000.0
        self.counters = {"conv": 0, "fig": 0, "dec": 0, "act": 0, "obj": 0, "order": 0}
        self.orders: dict[str, dict] = {}
        self.gathering: dict | None = None
        self.newcomers = cfg["scenario"] == SC.NEWCOMERS_ID
        self.sign = dict(SC.SIGN) if not self.newcomers else {"place": None, "text": ""}
        self._seed_people()
        self.manifest = json_native(self._manifest())   # a copy: later changes to the world do not edit the record
        self.log.add(self.t, "world_seeded", data={"manifest_digest": key_hash(str(sorted(self.cfg.items())))})
        self._schedule_initial()

    # ------------------------------------------------------------------ setup
    def rng(self, name: str) -> Stream:
        st = Stream(self.streams.get(name, key_hash(self.seed, name)))
        return st

    def save_rng(self, name: str, st: Stream):
        self.streams[name] = st.state

    def _draw(self, name, fn):
        st = self.rng(name)
        v = fn(st)
        self.save_rng(name, st)
        return v

    def _seed_people(self):
        spec = SC.people_spec()
        for sp in spec:
            body = Body(age_years=float(sp["age"]), sex=sp["sex"], height_m=sp["height"], eyes=sp["eyes"],
                        ears=sp["ears"], mobility=sp["mobility"], pupil_scale=max(0.6, 1.0 - 0.006 * max(0, sp["age"] - 30)),
                        hand_dexterity=sp.get("dexterity", 1.0))
            body.energy_kcal = 200.0
            if "knee_pain" in sp:
                body.conditions.append({"kind": "knee_osteoarthritis", "active": True, **sp["knee_pain"],
                                        "pattern": "chronic, fluctuating"})
            mind = Mind()
            mind.skills = dict(SC.SKILLS.get(sp["id"], {}))
            mind.prefs = {"seat_front": 0.5 if sp["age"] < 60 else 0.6}
            hh = sp["household"]
            self.households.setdefault(hh, {"id": hh, "home": sp["home"], "members": [], "water_l": 20.0,
                                            "food_kcal": 8000.0})
            self.households[hh]["members"].append(sp["id"])
            self.people[sp["id"]] = {
                "id": sp["id"], "name": sp["name"], "household": hh, "home": sp["home"], "role": sp["role"],
                "work_place": sp["work_place"], "traits": sp["traits"], "coat": sp["coat"],
                "body": body, "mind": mind, "place": sp["home"], "pos": [0.0, 0.0], "act": None,
                "glasses": None, "glasses_worn": False, "glasses_habit": sp.get("glasses_habit", 0.0),
                "felt": {"unwell": 0.0, "pain": 0.0, "fatigue": 0.0, "cold": 0.0, "hot": 0.0}, "steps_24h": 0.0,
                "condition_note": sp.get("condition_note", ""), "alive": True, "near_struggles": 0,
                "decisions": [], "visit_place_since": self.t, "last_seen": {},
            }
            if sp.get("glasses_power"):
                gid = self._new_object("glasses", owner=sp["id"], maker=None if self.newcomers else 4,
                                       made_at=self.t - 3 * 365 * 1440,
                                       powers=sp["glasses_power"], scratch=0.1, fit_error=0.0,
                                       material="ground glass in a horn frame")
                self.people[sp["id"]]["glasses"] = gid
                self.people[sp["id"]]["glasses_worn"] = True
        ids = sorted(self.people)
        same_hh = lambda a, b: self.people[a]["household"] == self.people[b]["household"]
        for a in ids:
            for b in ids:
                if a != b:
                    r = self.people[a]["mind"].r(b)
                    if self.newcomers:     # SCEN-NEW-01: strangers outside the family, close within it
                        r["familiarity"], r["affection"] = (0.95, 0.6) if same_hh(a, b) else (0.0, 0.0)
                    else:
                        r["familiarity"], r["affection"] = SC.DEFAULT_FAMILIARITY, SC.DEFAULT_AFFECTION
        for a, b, fam, aff in SC.RELATIONSHIPS:
            if self.newcomers and not same_hh(a, b):
                continue
            for x, y in ((a, b), (b, a)):
                r = self.people[x]["mind"].r(y)
                r["familiarity"], r["affection"] = fam, aff
        for (a, b), kind in SC.KIN.items():
            for x, y in ((a, b), (b, a)):
                self.people[x]["mind"].r(y)["commitment"] = 0.8
                self.people[x]["mind"].believe(self.t, f"kin:{y}", kind, 1.0, "told", note="seeded")
        # Seeded shared knowledge (each item recorded in the manifest).
        for pid, p in self.people.items():
            m = p["mind"]
            for qid, q in self.people.items():
                if qid != pid and m.r(qid)["familiarity"] >= 0.3:
                    m.believe(self.t, f"coat:{qid}", q["coat"], 0.8, "observed", note="seeded")
                    m.believe(self.t, f"role:{qid}", q["role"], 0.9, "told", note="seeded")
                    m.believe(self.t, f"name:{qid}", q["name"], 1.0, "told", note="seeded")
            for eid, e in self.edges.items():
                m.believe(self.t, f"edge:{eid}", {"open": e["open"], "steps": e["steps"]}, 0.9, "observed", note="seeded")
            m.believe(self.t, "well_low", False, 0.7, "observed", note="seeded")
            if not self.newcomers or self.households[p["household"]]["id"] == "h4":
                m.knowledge["lens_making_exists"] = {"how": "seeded", "since": self.t}
        for qid, q in self.people.items():          # SOC-BLIND-01: people who know someone well know they are blind
            if not any(e.functional for e in q["body"].eyes):
                for pid, p in self.people.items():
                    if pid != qid and p["mind"].r(qid)["familiarity"] >= 0.6:
                        p["mind"].believe(self.t, f"eyesight:{qid}", SC.BLIND_BELIEF, 0.95, "observed", note="seeded")
        for pid in (1,):
            for q in self.people:
                if q != pid and self.people[q]["mind"].r(pid)["familiarity"] >= 0.6:
                    self.people[q]["mind"].believe(self.t, f"eyesight:{pid}", "short-sighted, wears glasses", 0.7,
                                                   "observed", note="seeded")

    def _new_object(self, kind, **kw) -> str:
        self.counters["obj"] += 1
        oid = f"{kind}-{self.counters['obj']}"
        self.objects[oid] = {"id": oid, "kind": kind, "condition": "intact", "history": [], **kw}
        return oid

    def _manifest(self) -> dict:
        return {
            "schema_version": SCHEMA_VERSION, "seed": self.seed, "config": self.cfg,
            "mode": (f"inhabited-world (star and orbit derived from origins: seed {self.cfg['origins']['origins_seed']}, "
                     f"{self.cfg['origins']['origins_t_myr']:g} Myr, planet {self.cfg['origins']['planet']}; "
                     "settlement, people and site geometry seeded)") if self.cfg.get("origins")
                    else "inhabited-world (seeded; not derived from origins mode)",
            "star_system": self.star.to_dict(),
            "places": self.places, "edges": self.edges,
            "people": {pid: {"name": p["name"], "age": p["body"].age_years, "role": p["role"],
                             "household": p["household"], "condition_note": p["condition_note"],
                             "eyes": [e.to_dict() for e in p["body"].eyes], "ears": p["body"].ears.to_dict(),
                             "mobility": p["body"].mobility.to_dict(), "traits": p["traits"],
                             "skills": p["mind"].skills, "coat": p["coat"]} for pid, p in sorted(self.people.items())},
            "relationships": SC.RELATIONSHIPS, "kin": {f"{a}-{b}": k for (a, b), k in SC.KIN.items()},
            "objects": self.objects, "households": self.households,
            "seeded_knowledge": (["everyone knows the path network as it was at the start (they surveyed the site)",
                                  "only family members know each other: names, coats and past trades",
                                  "Dara's household knows lens making exists",
                                  "no gathering custom and no sign"] if self.newcomers else
                                 ["everyone knows the path network as it was at the start",
                                  "familiar people know each other's name, usual coat and role",
                                  "people who know Ana well know she is short-sighted and wears glasses",
                                  "everyone knows lens making exists (Dara's craft)",
                                  "weekly hall gathering custom (every 7th day, 18:00)"]),
            "seeded_materials": {"workshop_glass_blanks": 3},
            "not_seeded": ["no planned encounters, couples, illnesses or conflicts",
                           "illness can enter only through the documented import rate (ordinary runs) "
                           "or a labelled controlled intervention"],
        }

    def _schedule_initial(self):
        day0 = (self.t // 1440 + 1) * 1440
        self.sched.schedule(day0, PRIO_ENV, "env_day", {})
        self.workshop_blanks = 3
        for pid in sorted(self.people):
            self.people[pid]["body"].asleep = False
            self.sched.schedule(self.t + pid % 5, PRIO_AGENT, "decide", {"p": pid})
            self.sched.schedule(self.t + BODY_TICK_MIN, PRIO_BODY, "body", {"p": pid})
            self.sched.schedule(self.t + 1 + pid % GLANCE_MIN, PRIO_PERCEPT, "glance", {"p": pid})
        if not self.newcomers:
            self._schedule_gathering(self.t)

    def _schedule_gathering(self, after: int):
        day = after // 1440
        while (day % SC.GATHERING_EVERY_DAYS) != 0 or day * 1440 + SC.GATHERING_HOUR * 60 <= after:
            day += 1
        self.sched.schedule(day * 1440 + SC.GATHERING_HOUR * 60, PRIO_SOCIAL, "gathering_start", {})

    # ------------------------------------------------------------------ clock
    def run_until(self, t_target: int, max_events: int | None = None) -> int:
        """Process every event with time <= t_target, in (time, priority, seq) order."""
        n = 0
        while self.sched.queue and self.sched.peek_time() <= t_target:
            t, prio, seq, kind, payload = self.sched.pop()
            self.t = t
            getattr(self, "h_" + kind)(payload)
            n += 1
            if max_events and n >= max_events:
                return n
        self.t = max(self.t, t_target)
        return n

    # ------------------------------------------------------------------ helpers
    def lux(self, place: str) -> float:
        return S.place_lux(self.places, place, self.star, self.env, self.t, self.lamps)

    def at(self, place: str) -> list[int]:
        return [pid for pid in sorted(self.people) if self.people[pid]["place"] == place and self.people[pid]["alive"]]

    def noise(self, place: str) -> float:
        n_awake = sum(1 for q in self.at(place) if not self.people[q]["body"].asleep)
        extra = 0.0
        if place == "workshop" and any(self.people[q]["act"] and self.people[q]["act"]["kind"] in ("work", "apprentice") for q in self.at(place)):
            extra = 55.0
        return S.place_noise_db(self.places, place, n_awake, extra)

    def lenses(self, p: dict):
        g = p["glasses"]
        if g and p["glasses_worn"] and self.objects[g]["condition"] == "intact" and self.objects[g].get("holder", p["id"]) == p["id"]:
            o = self.objects[g]
            return [Lens(power_d=o["powers"][i], scratch=o["scratch"], fit_error_d=o["fit_error"]) for i in range(2)]
        return None

    def dist(self, a: dict, b: dict) -> float:
        return max(0.5, math.hypot(a["pos"][0] - b["pos"][0], a["pos"][1] - b["pos"][1]))

    def glare_cd(self, p: dict, q: dict) -> float:
        if self.places[p["place"]]["indoor"]:
            return 0.0
        e, n, u = sky.sun_vector_enu(self.star, self.t)
        if u < -0.03 or u > 0.35 or self.env["cloud"] > 0.6:
            return 0.0
        dx, dy = q["pos"][0] - p["pos"][0], q["pos"][1] - p["pos"][1]
        d = math.hypot(dx, dy) or 1.0
        hz = math.hypot(e, n) or 1.0
        facing = (dx * e + dy * n) / (d * hz)
        return max(0.0, facing) * self.lux(p["place"]) * 0.05 / math.pi

    def add_event(self, kind, actors=(), data=None, causes=(), place=None) -> int:
        return self.log.add(self.t, kind, actors, place, data, causes)

    def record_decision(self, p: dict, situation: str, options: list, chosen: int, inputs=None) -> dict:
        self.counters["dec"] += 1
        rec = {"id": self.counters["dec"], "t": self.t, "situation": situation,
               "options": [{"action": o[0], "utility": round(o[1], 4), "terms": o[2]} for o in options],
               "chosen": options[chosen][0], "inputs": inputs or {}}
        p["decisions"].append(rec)
        if len(p["decisions"]) > 300:
            p["decisions"].pop(0)
        return rec

    def choose(self, p: dict, situation: str, options: list, inputs=None, temp=0.15):
        """Softmax choice over (action, utility, terms) with this person's stream."""
        weights = _logit_softmax([o[1] for o in options], temp)
        st = self.rng(f"dec{p['id']}")
        i = st.weighted_index(weights)
        self.save_rng(f"dec{p['id']}", st)
        return i, self.record_decision(p, situation, options, i, inputs)

    # ------------------------------------------------------------------ environment
    def h_env_day(self, _):
        st = self.rng("env")
        before_low = self.env["well_l"] < S.WELL_LOW_L
        rec = S.env_daily(self.env, self.star, self.t, st)
        self.save_rng("env", st)
        self.add_event("weather_day", data={"visibility": "engine", **rec})
        if (self.env["well_l"] < S.WELL_LOW_L) != before_low:
            self.add_event("well_level_crossed", data={"visibility": "engine", "now_low": not before_low,
                                                       "well_l": round(self.env["well_l"])})
        for pid in sorted(self.people):
            p = self.people[pid]
            c = p["body"].condition("knee_osteoarthritis")
            if c:
                c["fluct"] = round(0.7 * c["fluct"] + self._draw(f"body{pid}", lambda s: s.gauss(0, 0.8)), 4)
            p["body"].age_years += 1 / 365.0
            p["mind"].relax_resentment(self.t, 1.0)
            self._update_role_label(p)
        self._spoil_food()
        # Rules: SIM-LOG-01. Keep only a recent window of events in memory, so memory and save size
        # stay bounded however long the world runs. On a fixed simulated-time schedule, so the world's
        # state never depends on when it is observed or saved.
        self.log.compact(self.t - int(self.cfg.get("event_window_days", EVENT_WINDOW_DAYS) * 1440))
        imp = self.cfg["infection_import_per_day"]
        if imp > 0 and self._draw("import", lambda s: s.chance(imp)):
            cands = [q for q in sorted(self.people) if not self._immune_or_ill(q)]
            if cands:
                q = cands[self._draw("import", lambda s: s.randint(0, len(cands) - 1))]
                self.infect(q, source="outside the modeled region (import rate)")
        self.sched.schedule(self.t + 1440, PRIO_ENV, "env_day", {})

    def _immune_or_ill(self, pid):
        b = self.people[pid]["body"]
        return b.immune.get("respiratory_infection", 0) > self.t or b.condition("respiratory_infection") is not None

    def infect(self, pid: int, source: str, cause_eid=None) -> int:
        st = self.rng(f"body{pid}")
        c = new_infection(st, self.t, source)
        self.save_rng(f"body{pid}", st)
        self.people[pid]["body"].conditions.append(c)
        return self.add_event("infection", [pid], {"visibility": "engine", "source": source,
                                                    "onset_at": c["onset_at"], "end_at": c["end_at"], "peak": c["peak"]},
                              [cause(cause_eid, "inferred", "probable exposure")] if cause_eid is not None else [])

    # ------------------------------------------------------------------ body
    def felt_temperature(self, place, exerting=False) -> float:
        """BODY-THERM-01: the temperature a person would feel at a place now."""
        indoor = self.places.get(place, {}).get("indoor", False)
        return (S.temperature_c(self.env, self.t) + (SC.THERM_INDOOR_C if indoor else 0.0)
                - (SC.THERM_WET_C if self.env["wet"] and not indoor else 0.0) + (SC.THERM_EXERT_C if exerting else 0.0))

    @staticmethod
    def thermal(temp_c):
        """BODY-THERM-01: (cold, heat) felt at this temperature, each in [0, 1]."""
        return (round(max(0.0, min(1.0, (SC.COMFORT_LOW_C - temp_c) / SC.COLD_SPAN_C)), 4),
                round(max(0.0, min(1.0, (temp_c - SC.COMFORT_HIGH_C) / SC.HOT_SPAN_C)), 4))

    def _mood_tick(self, p):
        """MIND-MOOD-01: mood drifts toward a baseline set by how the body feels; loneliness grows with time out of
        conversation (faster for extraverts) and falls in conversation. Asleep, loneliness does not change."""
        mood, f = p["mind"].mood, p["felt"]
        target = -(SC.MOOD_W_UNWELL * f["unwell"] + SC.MOOD_W_PAIN * f["pain"] + SC.MOOD_W_WEAK * f["weak_from_hunger"]
                   + SC.MOOD_W_THERMAL * (f.get("cold", 0.0) + f.get("hot", 0.0)))      # BODY-THERM-01
        k = 1.0 - math.exp(-BODY_TICK_MIN / SC.MOOD_TAU_MIN)
        mood["valence"] = round(max(-1.0, min(1.0, mood["valence"] + (target - mood["valence"]) * k)), 6)
        if p["body"].asleep:
            return
        L = mood["loneliness"]
        if p["act"] and p["act"]["kind"] == "conversation":
            L *= math.exp(-BODY_TICK_MIN / SC.LONELY_RELIEF_MIN)
        else:
            tau = SC.LONELY_TAU_MIN * (1.5 - p["traits"]["extraversion"])
            L += (1.0 - L) * (1.0 - math.exp(-BODY_TICK_MIN / tau))
        mood["loneliness"] = round(min(1.0, max(0.0, L)), 6)

    def h_body(self, pl):
        pid = pl["p"]
        p = self.people[pid]
        b = p["body"]
        act = p["act"]["kind"] if p["act"] else "idle"
        exert = {"travel": 3.0, "fetch_water": 4.0, "work": 2.0, "apprentice": 2.0, "sleep": 0.0, "rest": 0.2}.get(act, 1.0)
        b.energy_kcal += BODY_TICK_MIN * (1.1 + exert * b.fatigue_multiplier() * 0.5)
        b.water_l += BODY_TICK_MIN * (2.4 / 1440.0) * (1.0 + 0.3 * max(0.0, S.temperature_c(self.env, self.t) - 22) / 10)
        b.update_sleep(BODY_TICK_MIN)
        b.exertion_kj = max(0.0, b.exertion_kj + BODY_TICK_MIN * (exert * 8.0 * b.fatigue_multiplier()
                                                                  - (25.0 if act in ("sleep", "rest") else 6.0)))
        p["steps_24h"] *= math.exp(-BODY_TICK_MIN / 1440.0)
        # Conditions
        for c in b.conditions:
            if c["kind"] == "respiratory_infection" and c["active"]:
                stage, sev = resp_severity(c, self.t)
                if stage != c["stage"]:
                    c["course"].append({"t": self.t, "stage": stage})
                    self.add_event("condition_stage", [pid], {"visibility": "engine", "condition": c["kind"],
                                                              "stage": stage, "severity": round(sev, 3)})
                    c["stage"] = stage
                c["severity"] = round(sev, 4)
                if stage == "recovered":
                    c["active"] = False
                    b.immune["respiratory_infection"] = self.t + 120 * 1440
            if c["kind"] == "knee_osteoarthritis":
                damp_cold = self.env["wet"] and S.temperature_c(self.env, self.t) < 10
                b.pain = round(knee_pain(c, p["steps_24h"], damp_cold, self.cfg["weather_pain_hypothesis"]), 4)
        # What the person feels (separate record, noisy interoception)
        sev = b.illness_severity()
        felt_prev = p["felt"]["unwell"]
        noise = self._draw(f"body{pid}", lambda s: s.gauss(0, b.interoception_noise))
        p["felt"]["unwell"] = round(max(0.0, min(1.0, sev + noise * max(sev, 0.05))), 4)
        p["felt"]["pain"] = round(b.pain, 3)
        # Hunger and dehydration (BODY-FAST-01, BODY-HYDR-01): less endurance, more felt fatigue; a water
        # deficit above 2 % of body mass also adds headache-like malaise. These change only the felt record and
        # the endurance used for it, not energy use.
        hunger_fx, dehyd_fx = b.hunger_effect(), b.dehydration_effect()
        endurance = b.endurance_kj * (1.0 - 0.4 * hunger_fx) * (1.0 - 0.3 * dehyd_fx)
        p["felt"]["fatigue"] = round(min(1.0, b.exertion_kj / endurance + 0.5 * max(0, b.sleep_s - 0.5)
                                         + 0.3 * hunger_fx + 0.3 * dehyd_fx), 4)
        p["felt"]["hunger"] = round(max(0.0, min(1.0, b.energy_kcal / 1500.0 + noise * 0.1)), 4)
        p["felt"]["thirst"] = round(max(0.0, min(1.0, b.water_l / 1.5 + noise * 0.1)), 4)
        p["felt"]["weak_from_hunger"] = round(hunger_fx, 4)
        p["felt"]["dehydrated"] = round(dehyd_fx, 4)
        if b.asleep and self.places.get(p["place"], {}).get("indoor", False):
            p["felt"]["cold"], p["felt"]["hot"] = 0.0, 0.0          # BODY-THERM-01: in bed, under bedding
        else:
            p["felt"]["cold"], p["felt"]["hot"] = self.thermal(self.felt_temperature(p["place"], act in SC.EXERTING))
        self._mood_tick(p)
        # Noticed on waking if it began during sleep; the belief records that the person knows.
        knows_hungry = (p["mind"].belief("self:going_hungry") or {}).get("value")
        knows_dry = (p["mind"].belief("self:very_thirsty") or {}).get("value")
        if hunger_fx > 0.0 and not knows_hungry and not b.asleep:
            eid = self.add_event("felt_weak_from_hunger", [pid], {
                "unmet_kcal": round(b.energy_kcal), "effect": round(hunger_fx, 4),
                "description": "weak, light-headed and short-tempered from going without enough food"})
            p["mind"].remember(self.t, "body", {"felt": "weak and short-tempered from hunger"}, "felt", 0.9,
                               salience=0.6, event_id=eid)
            p["mind"].believe(self.t, "self:going_hungry", True, 0.9, "felt", [eid])
        elif hunger_fx == 0.0 and knows_hungry:
            eid = self.add_event("hunger_relieved", [pid], {"unmet_kcal": round(b.energy_kcal)})
            p["mind"].believe(self.t, "self:going_hungry", False, 0.9, "felt", [eid])
        if dehyd_fx > 0.0 and not knows_dry and not b.asleep:
            eid = self.add_event("felt_dehydrated", [pid], {
                "deficit_l": round(b.water_l, 2), "deficit_frac_body_mass": round(b.dehydration_frac(), 4),
                "description": "very thirsty, headache, tired"})
            p["mind"].remember(self.t, "body", {"felt": "very thirsty, headache"}, "felt", 0.9,
                               salience=0.5, event_id=eid)
            p["mind"].believe(self.t, "self:very_thirsty", True, 0.9, "felt", [eid])
        elif dehyd_fx == 0.0 and knows_dry:
            eid = self.add_event("thirst_relieved", [pid], {"deficit_l": round(b.water_l, 2)})
            p["mind"].believe(self.t, "self:very_thirsty", False, 0.9, "felt", [eid])
        if p["felt"]["unwell"] >= 0.2 > felt_prev and not b.asleep:
            eid = self.add_event("felt_unwell", [pid], {"felt": p["felt"]["unwell"],
                                                       "description": "feels hot, achy and tired"})
            p["mind"].remember(self.t, "body", {"felt": "hot, achy, tired", "level": p["felt"]["unwell"]},
                               "felt", 0.9, salience=0.5, event_id=eid)
            p["mind"].believe(self.t, "self:unwell", True, 0.8, "felt", [eid], note="cause unknown to them")
        if p["felt"]["unwell"] < 0.08 and (p["mind"].belief("self:unwell") or {}).get("value"):
            eid = self.add_event("felt_better", [pid], {"felt": p["felt"]["unwell"]})
            p["mind"].believe(self.t, "self:unwell", False, 0.8, "felt", [eid])
        if sev > 0.35 and not b.asleep:
            self.emit_sound(p, "cough", "loud")
        if sev > 0.1:
            self._transmit(p, sev)
        self.sched.schedule(self.t + BODY_TICK_MIN, PRIO_BODY, "body", {"p": pid})

    def _transmit(self, p, sev):
        place = p["place"]
        indoor = self.places[place]["indoor"]
        for qid in self.at(place):
            if qid == p["id"] or self._immune_or_ill(qid):
                continue
            q = self.people[qid]
            close = indoor or self.dist(p, q) < 5.0
            if not close:
                continue
            rate = RESP_TRANSMISSION_PER_HOUR_CLOSE * sev * (BODY_TICK_MIN / 60.0)
            if self._draw(f"body{qid}", lambda s: s.chance(1.0 - math.exp(-rate))):
                self.infect(qid, source=f"close contact (engine record: person {p['id']})")

    # ------------------------------------------------------------------ sounds and hearing
    def emit_sound(self, src: dict, kind: str, effort: str, content=None, to=None) -> list:
        """A sound at src's place. Every awake listener there gets a hearing percept."""
        out = []
        place = src["place"]
        noise = self.noise(place)
        for qid in self.at(place):
            if qid == src["id"]:
                continue
            q = self.people[qid]
            if q["body"].asleep and effort not in ("shout",):
                continue
            d = 1.2 if (to == qid) else self.dist(src, q)
            fam = q["mind"].r(src["id"])["familiarity"]
            h = speech_task(q["body"].ears, effort=effort, dist_m=d, noise_db=noise, familiarity=fam)
            st = self.rng(f"perc{qid}")
            heard = st.random() < h["p_audible"]
            voice_id = heard and st.random() < h["p_voice_id"]
            understood = heard and st.random() < h["p_intelligible"]
            self.save_rng(f"perc{qid}", st)
            r = {"listener": qid, "heard": heard, "voice_identified": voice_id, "understood": understood,
                 "terms": {k: round(v, 3) for k, v in h.items() if isinstance(v, float)}, "dist_m": round(d, 2)}
            out.append(r)
            if voice_id and kind in ("speech", "laugh", "greeting", "call", "reply") and q["place"] in PUBLIC | {q["home"]}:
                self._voice_recognition(q, src, kind)
            if kind == "cough" and heard:
                knows = voice_id or self._sees_identity(q, src)
                if knows and not (q["mind"].belief(f"health:{src['id']}") or {}).get("value") == "coughing":
                    eid = self.add_event("noticed_cough", [qid], {"who": src["id"] if knows else None,
                                                                  "how": "voice" if voice_id else "sight+sound"})
                    q["mind"].remember(self.t, "observed_health", {"who": src["id"], "sign": "coughing"},
                                       "heard", 0.7, event_id=eid, about=[src["id"]])
                    q["mind"].believe(self.t, f"health:{src['id']}", "coughing", 0.7, "heard", [eid])
        return out

    def _voice_recognition(self, q, src, kind):
        handle = self._handle_for(q, src)
        prev = next((w for w in reversed(q["mind"].working) if w["handle"] == handle and self.t - w["t"] <= 30), None)
        if prev and prev["level"] == "identified":
            return
        w = {"t": self.t, "handle": handle, "truth_key": True, "level": "identified", "id_guess": src["id"],
             "id_conf": 0.8, "coat": None, "dist_est_m": None, "cue": f"voice ({kind})"}
        q["mind"].working.append(w)
        q["mind"].working = q["mind"].working[-30:]
        eid = self.add_event("recognised_voice", [q["id"]], {"who": src["id"], "cue": kind,
                                                            "engine_truth": {"target": src["id"], "visibility": "observer only"}},
                             place=q["place"])
        w["event"] = eid
        q["mind"].remember(self.t, "recognised", {"who": src["id"], "via": f"voice ({kind})", "place": q["place"]},
                           "heard", 0.8, salience=0.2, event_id=eid, about=[src["id"]])
        q["last_seen"][str(src["id"])] = self.t
        if q["place"] in PUBLIC and not q["body"].asleep:
            self._social_after_percept(q, src, w, {"lux": self.lux(q["place"]), "dist_m": self.dist(q, src)}, eid)

    def _sees_identity(self, q, src) -> bool:
        for w in reversed(q["mind"].working):
            if w.get("truth_key") and self.figures.get(w["handle"]) == src["id"] and w["id_conf"] >= ID_CONFIDENCE and self.t - w["t"] <= 4:
                return True
        return False

    # ------------------------------------------------------------------ perception
    def perception_terms(self, p: dict, q: dict, view_s: float = 2.0) -> dict:
        """Pure (no random draws, no state change): probabilities for each visual task.
        Used by the observatory's perspective view."""
        b = p["body"]
        d = self.dist(p, q)
        lux = self.lux(p["place"])
        lum_face = S.sky.surface_luminance_cd_m2(lux, SKIN_REFLECTANCE)
        lum_bg = S.sky.surface_luminance_cd_m2(lux, BACKGROUND_REFLECTANCE)
        coat_c = abs(COAT_REFLECTANCE[q["coat"]] - BACKGROUND_REFLECTANCE) / BACKGROUND_REFLECTANCE
        glare = self.glare_cd(p, q)
        lenses = self.lenses(p)
        common = dict(age_years=b.age_years, dist_m=d, glare_cd_m2=glare, view_s=view_s, pupil_scale=b.pupil_scale)
        rel = p["mind"].rel.get(str(q["id"]), {})
        fam = rel.get("familiarity", 0.0)
        out = {"dist_m": d, "lux": lux, "glare_cd_m2": glare, "lenses": bool(lenses), "familiarity": fam,
               "pattern_vision": any(e.functional for e in b.eyes)}
        for name, det, con, lum in (("detect", BODY_DETAIL_M, coat_c, lum_bg), ("appearance", APPEARANCE_DETAIL_M, coat_c, lum_bg),
                                    ("face", FACE_DETAIL_M, FACE_CONTRAST, lum_face)):
            r = binocular_task(b.eyes, lenses, detail_m=det, contrast=con, lum_cd_m2=lum, **common)
            out[name] = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}
        out["p_identify"] = round(out["face"]["p"] * min(1.0, fam / 0.5), 4)
        noise = self.noise(p["place"])
        out["voice"] = {k: (round(v, 3) if isinstance(v, float) else v) for k, v in
                        speech_task(b.ears, effort="normal", dist_m=d, noise_db=noise, familiarity=fam).items()}
        out["noise_db"] = round(noise, 1)
        return out

    def perceive(self, p: dict, q: dict, view_s: float = 2.0) -> dict:
        """What reaches p's awareness about q right now. Returns the percept and model terms."""
        b = p["body"]
        d = self.dist(p, q)
        lux = self.lux(p["place"])
        lum_face = S.sky.surface_luminance_cd_m2(lux, SKIN_REFLECTANCE)
        lum_bg = S.sky.surface_luminance_cd_m2(lux, BACKGROUND_REFLECTANCE)
        coat_c = abs(COAT_REFLECTANCE[q["coat"]] - BACKGROUND_REFLECTANCE) / BACKGROUND_REFLECTANCE
        glare = self.glare_cd(p, q)
        lenses = self.lenses(p)
        common = dict(age_years=b.age_years, dist_m=d, glare_cd_m2=glare, view_s=view_s, pupil_scale=b.pupil_scale)
        det = binocular_task(b.eyes, lenses, detail_m=BODY_DETAIL_M, contrast=coat_c, lum_cd_m2=lum_bg, **common)
        app = binocular_task(b.eyes, lenses, detail_m=APPEARANCE_DETAIL_M, contrast=coat_c, lum_cd_m2=lum_bg, **common)
        face = binocular_task(b.eyes, lenses, detail_m=FACE_DETAIL_M, contrast=FACE_CONTRAST, lum_cd_m2=lum_face, **common)
        attending = 0.92
        if p["act"] and p["act"]["kind"] in ("conversation",):
            attending = 0.55
        elif p["act"] and p["act"]["kind"] in ("travel", "fetch_water"):
            attending = 0.75
        fam = p["mind"].r(q["id"])["familiarity"]
        st = self.rng(f"perc{p['id']}")
        u = [st.random() for _ in range(4)]
        self.save_rng(f"perc{p['id']}", st)
        detected = u[0] < attending and u[1] < det["p"]
        appearance = detected and u[2] < app["p"]
        identified = detected and u[3] < face["p"] * min(1.0, fam / 0.5)
        hyp = {}
        if identified:
            hyp = {q["id"]: round(min(0.97, 0.6 + 0.4 * face["p"]), 3)}
        elif appearance:
            cands = [k for k, v in p["mind"].beliefs.items() if k.startswith("coat:") and v[-1]["value"] == q["coat"]]
            ids = sorted(int(k.split(":")[1]) for k in cands)
            if ids:
                base = 0.5 / len(ids)
                for i in ids:
                    hyp[i] = round(base * (1 + p["mind"].r(i)["affection"]), 3)
        return {"dist_m": d, "lux": lux, "glare_cd_m2": glare, "lenses": bool(lenses),
                "detected": detected, "appearance": appearance, "identified": identified, "hypotheses": hyp,
                "p_detect": det["p"], "p_appearance": app["p"], "p_face": face["p"], "familiarity": fam,
                "attention": attending,
                "face_terms": {k: round(v, 4) for k, v in face.items() if isinstance(v, float)},
                "detect_terms": {k: round(v, 4) for k, v in det.items() if isinstance(v, float)}}

    def _handle_for(self, p: dict, q: dict) -> str:
        key = f"h{p['id']}-{q['id']}-{p['visit_place_since']}"
        if key not in self.figures:
            self.figures[key] = q["id"]
        return key

    def h_glance(self, pl):
        pid = pl["p"]
        p = self.people[pid]
        nxt = self.t + GLANCE_MIN
        if not p["body"].asleep and p["alive"]:
            self._glance(p)
        self.sched.schedule(nxt, PRIO_PERCEPT, "glance", {"p": pid})

    def _glance(self, p: dict):
        place = p["place"]
        # wander a little in large outdoor places (people are not statues)
        if not self.places[place]["indoor"] and (not p["act"] or p["act"]["kind"] in ("market", "idle", "work")):
            st = self.rng(f"move{p['id']}")
            if st.chance(0.3):
                h = self.places[place]["half"]
                p["pos"] = [max(-h, min(h, p["pos"][0] + st.gauss(0, 3))), max(-h, min(h, p["pos"][1] + st.gauss(0, 3)))]
            self.save_rng(f"move{p['id']}", st)
        if self.sign["place"] and place == self.sign["place"]:
            self._maybe_read_sign(p)
        for qid in self.at(place):
            if qid == p["id"]:
                continue
            q = self.people[qid]
            if not any(e.functional for e in p["body"].eyes):
                continue  # blind inhabitants learn who is present by sound (emit_sound)
            per = self.perceive(p, q)
            handle = self._handle_for(p, q)
            prev = next((w for w in reversed(p["mind"].working) if w["handle"] == handle), None)
            id_conf = max(per["hypotheses"].values()) if per["hypotheses"] else 0.0
            best = max(per["hypotheses"], key=lambda k: (per["hypotheses"][k], -k)) if per["hypotheses"] else None
            if not per["detected"]:
                continue
            w = {"t": self.t, "handle": handle, "truth_key": True, "level": "identified" if per["identified"]
                 else ("appearance" if per["appearance"] else "someone"), "id_guess": best, "id_conf": id_conf,
                 "coat": q["coat"] if per["appearance"] else None, "dist_est_m": round(per["dist_m"], 1)}
            p["mind"].working.append(w)
            p["mind"].working = p["mind"].working[-30:]
            rank = {"someone": 0, "appearance": 1, "identified": 2}
            changed = prev is None or rank[w["level"]] > rank[prev["level"]] or \
                (w["id_guess"] != prev["id_guess"] and w["id_guess"] is not None)
            if not changed:
                w["level"], w["id_guess"], w["id_conf"] = prev["level"], prev["id_guess"], max(prev["id_conf"], w["id_conf"])
                w["event"] = prev.get("event")
            if changed and place not in PUBLIC and w["level"] == "identified":
                p["last_seen"][str(best)] = self.t
                changed = False
            if (per["appearance"] or per["identified"]) and per["dist_m"] <= SC.CANE_NOTICE_M:
                self._notice_cane(p, q)
            if w["level"] != "identified" and per["appearance"] and place in PUBLIC and \
                    p["mind"].r(qid)["familiarity"] < SC.STRANGER_FAMILIARITY and per["dist_m"] <= SC.STRANGER_NOTICE_M:
                self._meet_stranger(p, q, w, per)
            if changed and w["level"] != "identified" and not (best is not None and p["mind"].r(best)["affection"] >= 0.25):
                changed = False   # unremarkable figure: stays in working memory only
            if changed:
                desc = {"identified": f"recognised {self.people[best]['name']}" if best else "",
                        "appearance": f"someone in a {q['coat']} coat", "someone": "someone, too far or dim to make out"}[w["level"]]
                eid = self.add_event("percept", [p["id"]], {
                    "handle": handle, "level": w["level"], "description": desc, "id_guess": best, "id_conf": id_conf,
                    "hypotheses": per["hypotheses"],
                    "terms": {"dist_m": round(per["dist_m"], 2), "lux": round(per["lux"], 3), "glare_cd_m2": round(per["glare_cd_m2"], 3),
                              "lenses": per["lenses"], "p_detect": round(per["p_detect"], 4), "p_appearance": round(per["p_appearance"], 4),
                              "p_face": round(per["p_face"], 4), "familiarity": per["familiarity"], "attention": per["attention"],
                              "face": {k: per["face_terms"].get(k) for k in ("mar_arcmin", "logmar", "defocus_d", "pupil_mm",
                                                                             "detail_arcmin", "p_resolution", "p_contrast")}},
                    "engine_truth": {"target": qid, "visibility": "observer only"}}, place=place)
                w["event"] = eid
                mid = p["mind"].remember(self.t, "saw", {"handle": handle, "what": desc, "place": place,
                                                         "id_guess": best, "id_conf": id_conf,
                                                         "light_lux": round(per["lux"], 3)},
                                         "observed", id_conf if best else 0.5, salience=0.2, event_id=eid,
                                         about=[best] if best else [])
                if best and w["level"] == "identified":
                    p["last_seen"][str(best)] = self.t
                    self._observe_work(p, self.people[best], eid)
                    p["mind"].believe(self.t, f"seen:{best}", {"place": place, "t": self.t}, id_conf, "observed", [eid])
                    if self.people[best]["glasses_worn"] and self.people[best]["glasses"]:
                        if not p["mind"].belief(f"eyesight:{best}"):
                            p["mind"].believe(self.t, f"eyesight:{best}", "wears glasses (short-sighted?)", 0.6,
                                              "inferred", [eid])
                if place in PUBLIC:
                    self._social_after_percept(p, q, w, per, eid)
            elif w["level"] == "identified" and place in PUBLIC:
                self._social_after_percept(p, q, w, per, w.get("event"))
        if place in PUBLIC:
            self._resolve_expectations(p)

    def believes_blind(self, p, qid) -> bool:
        return "blind" in str((p["mind"].belief(f"eyesight:{qid}") or {}).get("value", ""))

    def _notice_cane(self, p, q):
        """SOC-BLIND-01: a long cane seen is taken as a sign the person is blind or nearly so."""
        if not q["body"].mobility.uses_cane_tactile or self.believes_blind(p, q["id"]):
            return
        eid = self.add_event("noticed_cane", [p["id"], q["id"]], {"dist_m": round(self.dist(p, q), 1)}, place=p["place"])
        p["mind"].believe(self.t, f"eyesight:{q['id']}", SC.BLIND_BELIEF, 0.8, "inferred", [eid], note="saw a long cane")

    def _observe_work(self, p, q, eid):
        """Seeing someone at a craft is how others come to think of them as its maker (SOC-WORK-01)."""
        a = q["act"] or {}
        if a.get("kind") not in ("work", "harvest"):
            return
        label = SC.CRAFTS[self._craft_of(a) if a["kind"] == "work" else "gardening"]["label"]
        if (p["mind"].belief(f"role:{q['id']}") or {}).get("value") != label:
            p["mind"].believe(self.t, f"role:{q['id']}", label, 0.7, "observed", [eid], note="seen at work")

    def _maybe_read_sign(self, p):
        if p["mind"].knowledge.get("sign_gathering"):
            return
        if not any(e.functional for e in p["body"].eyes):
            return
        d = max(0.5, math.hypot(p["pos"][0] - self.sign["x"], p["pos"][1] - self.sign["y"]))
        lux = self.lux(p["place"])
        r = binocular_task(p["body"].eyes, self.lenses(p), age_years=p["body"].age_years,
                           detail_m=self.sign["letter_height_m"] / 5, dist_m=d, contrast=self.sign["contrast"],
                           lum_cd_m2=S.sky.surface_luminance_cd_m2(lux, 0.7), pupil_scale=p["body"].pupil_scale)
        if self._draw(f"perc{p['id']}", lambda s: s.chance(r["p"] * 0.3)):
            eid = self.add_event("read_sign", [p["id"]], {"dist_m": round(d, 1), "p_read": round(r["p"], 3),
                                                          "text": self.sign["text"]}, place=p["place"])
            p["mind"].knowledge["sign_gathering"] = {"how": "record", "since": self.t}
            p["mind"].remember(self.t, "read", {"text": self.sign["text"]}, "record", 0.9, event_id=eid)

    # ------------------------------------------------------------------ greetings and expectations
    def _busy(self, p) -> float:
        a = p["act"]
        if not a:
            return 0.0
        return {"fetch_water": 0.35, "travel": 0.25, "conversation": 0.6, "help_water": 0.4}.get(a["kind"], 0.1) \
            + 0.4 * p["felt"]["unwell"]

    def _greeted_recently(self, a, b) -> bool:
        t = self.greeted.get(_pair(a, b))
        return t is not None and self.t - t < 120

    def _social_after_percept(self, p, q, w, per, percept_eid):
        if p["act"] and p["act"]["kind"] in ("conversation", "sleep"):
            return
        if w["level"] == "identified" and w["id_guess"] == q["id"]:
            if self._greeted_recently(p["id"], q["id"]):
                return
            if any(e["observer"] == p["id"] and e["target"] == q["id"] for e in self.expectations):
                return
            ck = str(q["id"])
            if p.setdefault("considered", {}).get(ck) == p["visit_place_since"]:
                return
            p["considered"][ck] = p["visit_place_since"]
            r = p["mind"].r(q["id"])
            tr = p["traits"]
            lonely = p["mind"].mood["loneliness"]
            u_greet = 0.25 + r["affection"] + 0.3 * tr["extraversion"] - 0.8 * r["resentment"] - self._busy(p) + SC.W_LONELY_GREET * lonely
            blind = self.believes_blind(p, q["id"])
            u_wait = 0.35 + 0.25 * (1 - tr["extraversion"]) + 0.5 * r["resentment"] - (SC.WAIT_IF_BLIND if blind else 0.0)
            opts = [("greet", u_greet, {"affection": r["affection"], "resentment": r["resentment"], "busy": self._busy(p),
                                        "loneliness": round(lonely, 3)}),
                    ("wait_to_be_greeted", u_wait, {"shyness": 1 - tr["extraversion"], **({"they_cannot_see_me": True} if blind else {})})]
            i, rec = self.choose(p, f"recognised {self.called(p, q)} nearby", opts, {"percept_event": percept_eid}, temp=0.12)
            if opts[i][0] == "greet":
                self.greet(p, q, percept_eid, rec)
            elif r["affection"] >= 0.4 and per["dist_m"] <= 25:
                self._expect(p, q, per, percept_eid, rec)
        elif w["level"] in ("someone", "appearance") and w["id_guess"] is not None and w["id_conf"] < ID_CONFIDENCE:
            cand = self.people[w["id_guess"]]
            r = p["mind"].r(cand["id"])
            if r["affection"] < 0.25 or self._greeted_recently(p["id"], cand["id"]):
                return
            if any(x.get("handle") == w["handle"] for x in p.get("pending_checks", [])):
                return
            tr = p["traits"]
            companion = next((c for c in self.at(p["place"]) if c != p["id"] and c != q["id"] and
                              self.dist(p, self.people[c]) < 4 and p["mind"].r(c)["affection"] > 0.2), None)
            opts = [("approach", 0.2 + 0.6 * r["affection"] - self._busy(p), {"candidate_affection": r["affection"]}),
                    ("walk_past", 0.35 + self._busy(p) + 0.2 * (1 - tr["extraversion"]), {"busy": self._busy(p)})]
            if self.recall_name(p, cand["id"]):    # calling out means calling their name (SOC-NAME-01, -02)
                opts.insert(1, ("call_out", 0.05 + 0.4 * r["affection"] + 0.3 * tr["extraversion"] - 0.2,
                                {"extraversion": tr["extraversion"]}))
            if companion is not None:
                opts.append(("ask_companion", 0.45, {"companion": companion}))
            i, rec = self.choose(p, f"uncertain figure ({w['level']}), maybe {self.called(p, cand)}", opts,
                                 {"percept_event": percept_eid, "id_conf": w["id_conf"], "candidate": cand["id"]})
            act = opts[i][0]
            eid = self.add_event("uncertain_figure_choice", [p["id"]], {
                "choice": act, "candidate": cand["id"], "id_conf": w["id_conf"], "decision": rec,
                "engine_truth": {"figure_was": q["id"], "visibility": "observer only"}},
                [cause(percept_eid, "recorded", "the percept that produced the uncertainty")], place=p["place"])
            p.setdefault("pending_checks", []).append({"handle": w["handle"], "t": self.t})
            p["pending_checks"] = [x for x in p["pending_checks"] if self.t - x["t"] < 30]
            if act == "approach":
                f = 0.35
                p["pos"] = [q["pos"][0] + (p["pos"][0] - q["pos"][0]) * f, q["pos"][1] + (p["pos"][1] - q["pos"][1]) * f]
                p["pending_checks"] = [x for x in p["pending_checks"] if x["handle"] != w["handle"]]
                self.add_event("approached", [p["id"]], {"new_dist_m": round(self.dist(p, q), 1)}, [cause(eid)], place=p["place"])
            elif act == "call_out":
                self.call_out(p, q, eid)
            elif act == "ask_companion":
                self.ask_companion(p, self.people[companion], q, w, eid)
            else:
                p["mind"].remember(self.t, "walked_past", {"handle": w["handle"], "thought_maybe": cand["id"],
                                                           "conf": w["id_conf"], "place": p["place"]},
                                   "inferred", 0.6, salience=0.15, event_id=eid, about=[cand["id"]])

    def greet(self, p, q, percept_eid, rec=None) -> int:
        says_who = self.believes_blind(p, q["id"])      # SOC-BLIND-01: "hello, it's Ana"
        walked_up = says_who and p["place"] == q["place"] and self.dist(p, q) > SC.GREET_BLIND_GAP_M
        if walked_up:                                   # SOC-BLIND-01: go up to them; a wave or a call across a room is lost
            p["pos"] = self._beside(q["pos"], SC.GREET_BLIND_GAP_M, p["place"])
        eff = "normal" if self.dist(p, q) < 8 else "raised"
        self.greeted[_pair(p["id"], q["id"])] = self.t
        name_used = self.recall_name(p, q["id"])       # SOC-NAME-02: only a name that comes to mind is used
        content = {k: v for k, v in (("name_used", name_used), ("self_name", p["name"] if says_who else None)) if v}
        heard = self.emit_sound(p, "greeting", eff, content or None, to=None)
        hq = next((h for h in heard if h["listener"] == q["id"]), None)
        q_knows = bool(hq and (hq["voice_identified"] or self._sees_identity(q, p))) or \
            (any(e.functional for e in q["body"].eyes) and self.perceive(q, p)["identified"])
        if says_who and hq and hq.get("understood") and not q_knows:
            q_knows = True                               # told who it is: no need to see or know the voice
        self.greeted[_pair(p["id"], q["id"])] = self.t
        eid = self.add_event("greeted", [p["id"], q["id"]], {"by": p["id"], "to": q["id"], "effort": eff, "name_used": name_used,
                                                            "said_own_name": says_who, "walked_up": walked_up,
                                                            "recipient_noticed": q_knows,
                                                            "hearing": hq["terms"] if hq else None},
                             [cause(percept_eid, "recorded", "greeter recognised the other")] if percept_eid is not None else [],
                             place=p["place"])
        p["mind"].adjust(self.t, q["id"], "familiarity", 0.01, eid, "greeted")
        self._name_in_greeting(p, q, heard, eid, name_used)
        if says_who:
            self._hear_name(q, p["id"], p["name"], hq, eid, "self")
        if q_knows:
            for a in (p, q):                             # MIND-MOOD-01: a greeting exchanged eases loneliness a little
                a["mind"].mood["loneliness"] = round(max(0.0, a["mind"].mood["loneliness"] - SC.LONELY_GREET_RELIEF), 6)
            q["mind"].adjust(self.t, p["id"], "affection", 0.01, eid, "was greeted", saturating=True)
            self._return_greeting(q, p, eid)
            q["mind"].remember(self.t, "greeted_by", {"who": p["id"]}, "observed", 0.9, event_id=eid, about=[p["id"]])
            self.expectations = [e for e in self.expectations if not (e["observer"] == q["id"] and e["target"] == p["id"])]
            self._maybe_converse(p, q, eid)
        return eid

    def _return_greeting(self, q, p, eid):
        """SOC-BLIND-01: the person greeted greets back (unless they resent the greeter), so a greeting is an exchange;
        the first greeter warms to them if they hear it. Someone who cannot start greetings by sight still returns them."""
        if q["mind"].r(p["id"])["resentment"] >= SC.RETURN_GREETING_MAX_RESENTMENT or q["body"].asleep:
            return
        back = self.emit_sound(q, "reply", "normal", to=p["id"])
        hp = next((h for h in back if h["listener"] == p["id"]), None)
        if hp and hp["heard"]:
            reid = self.add_event("greeted_back", [q["id"], p["id"]], {}, [cause(eid)], place=q["place"])
            p["mind"].adjust(self.t, q["id"], "affection", 0.01, reid, "was greeted back", saturating=True)

    def call_out(self, p, q, cause_eid):
        heard = self.emit_sound(p, "call", "raised")
        hq = next((h for h in heard if h["listener"] == q["id"]), None)
        eid = self.add_event("called_out", [p["id"]], {"hearing_by_figure": hq}, [cause(cause_eid)], place=p["place"])
        if hq and hq["heard"] and (hq["voice_identified"] or self.perceive(q, p)["identified"]):
            # q answers; p hears q's voice: identity can come through sound even if the face stays unclear
            back = self.emit_sound(q, "reply", "raised")
            hp = next((h for h in back if h["listener"] == p["id"]), None)
            reid = self.add_event("answered_call", [q["id"]], {"hearing_by_caller": hp}, [cause(eid)], place=q["place"])
            if hp and hp["voice_identified"]:
                self.revise_identity(p, q, "voice", reid)
                self.greeted[_pair(p["id"], q["id"])] = self.t
                self._maybe_converse(p, q, reid)

    def ask_companion(self, p, c, q, w, cause_eid):
        if not any(e.functional for e in c["body"].eyes):
            return
        per = self.perceive(c, q)
        eid = self.add_event("asked_companion", [p["id"], c["id"]], {"companion_level": "identified" if per["identified"] else
                                                                   ("appearance" if per["appearance"] else "unclear")},
                             [cause(cause_eid)], place=p["place"])
        if per["identified"]:
            self.revise_identity(p, q, "told", eid, teller=c["id"])

    def revise_identity(self, p, q, how, eid, teller=None):
        handle = self._handle_for(p, q)
        old = next((w for w in reversed(p["mind"].working) if w["handle"] == handle), None)
        new = {"t": self.t, "handle": handle, "truth_key": True, "level": "identified", "id_guess": q["id"],
               "id_conf": 0.85 if how == "voice" else 0.8, "coat": q["coat"], "dist_est_m": old["dist_est_m"] if old else None,
               "revised_by": how}
        p["mind"].working.append(new)
        rev = self.add_event("identity_revised", [p["id"]], {"handle": handle, "before": {"guess": old["id_guess"], "conf": old["id_conf"],
                                                                                        "level": old["level"]} if old else None,
                                                            "after": {"guess": q["id"], "conf": new["id_conf"]}, "cue": how,
                                                            "teller": teller}, [cause(eid)], place=p["place"])
        p["mind"].remember(self.t, "recognised", {"who": q["id"], "via": how, "earlier": old["level"] if old else None},
                           "heard" if how == "voice" else "told", new["id_conf"], salience=0.3, event_id=rev, about=[q["id"]])
        p["mind"].believe(self.t, f"seen:{q['id']}", {"place": p["place"], "t": self.t}, new["id_conf"],
                          "heard" if how == "voice" else "told", [rev])
        p["last_seen"][str(q["id"])] = self.t

    def _expect(self, p, q, per, percept_eid, rec):
        """p recognised q and waits to be greeted. p estimates whether q could see p."""
        m = p["mind"]
        eyes_belief = m.belief(f"eyesight:{q['id']}")
        # Theory of mind by simulation: p imagines q's eyes as typical, unless p believes otherwise.
        refr = -2.5 if eyes_belief and "short" in str(eyes_belief["value"]) and not q["glasses_worn"] else 0.0
        imagined = [Eye(refraction_d=refr)]
        lux = per["lux"]
        est = binocular_task(imagined, None, age_years=35, detail_m=FACE_DETAIL_M, dist_m=per["dist_m"],
                             contrast=FACE_CONTRAST, lum_cd_m2=S.sky.surface_luminance_cd_m2(lux, SKIN_REFLECTANCE))
        if self.believes_blind(p, q["id"]):
            est = {"p": 0.0}        # SOC-BLIND-01: they cannot have seen me
        self.expectations.append({"observer": p["id"], "target": q["id"], "since": self.t, "place": p["place"],
                                  "p_saw_est": round(est["p"], 4), "percept_event": percept_eid,
                                  "assumed_refraction": refr, "decision": rec["id"]})

    def _resolve_expectations(self, p):
        keep = []
        for e in self.expectations:
            if e["observer"] != p["id"]:
                keep.append(e)
                continue
            q = self.people[e["target"]]
            if self._greeted_recently(p["id"], q["id"]):
                continue
            gone = q["place"] != e["place"] or p["place"] != e["place"]
            if not gone and self.t - e["since"] < 8:
                keep.append(e)
                continue
            self._interpret_missed_greeting(p, q, e)
        self.expectations = keep

    def _interpret_missed_greeting(self, p, q, e):
        r = p["mind"].r(q["id"])
        p_saw = e["p_saw_est"]
        # Hunger makes people short-tempered (BODY-FAST-01; direction from the Minnesota experiment, weight design).
        irritable = p["felt"].get("weak_from_hunger", 0.0)
        p_ign = max(0.05, min(0.9, 0.25 + 0.6 * r["resentment"] - 0.2 * r["affection"] + 0.15 * p["traits"]["neuroticism"]
                              + 0.3 * irritable))
        p_snub = p_saw * p_ign / (p_saw * p_ign + (1 - p_saw) + 1e-9)
        # Observer-only cross reference: what q actually perceived of p in that window.
        q_events = [ev["id"] for ev in self.log.for_actor(q["id"], limit=40, kinds=("percept", "uncertain_figure_choice"))
                    if ev["t"] >= e["since"] - 10 and ev["data"].get("engine_truth", {}).get("target", ev["data"].get("engine_truth", {}).get("figure_was")) == p["id"]]
        eid = self.add_event("missed_greeting_interpreted", [p["id"]], {
            "about": q["id"], "p_they_saw_me_est": p_saw, "assumed_their_refraction_d": e["assumed_refraction"],
            "p_ignore_prior": round(p_ign, 4), "p_snub": round(p_snub, 4), "irritable_from_hunger": round(irritable, 4),
            "interpretation": "probably ignored me" if p_snub > 0.5 else ("not sure" if p_snub > 0.25 else "probably did not see me"),
            "engine_truth": {"other_person_percepts": q_events, "visibility": "observer only",
                             "note": "the other person does not receive this record"}},
            [cause(e["percept_event"], "recorded", "the sighting that created the expectation")] if e["percept_event"] is not None else [],
            place=e["place"])
        m = p["mind"]
        m.remember(self.t, "missed_greeting", {"who": q["id"], "place": e["place"], "p_snub": round(p_snub, 3)},
                   "inferred", 0.6, salience=0.25 + 0.5 * p_snub, event_id=eid, about=[q["id"]])
        m.believe(self.t, f"snub:{eid}", {"who": q["id"], "p_snub": round(p_snub, 3)}, 0.6, "inferred", [eid])
        if p_snub > 0.1:
            m.add_grievance(self.t, q["id"], 0.25 * p_snub, eid, "felt ignored")
            m.adjust(self.t, q["id"], "affection", -0.05 * p_snub, eid, "felt ignored")
        if p_snub > 0.35:
            ev = self.log.get_live(eid)
            m.goals.append({"kind": "raise_grievance", "with": q["id"], "about_event": eid, "since": self.t,
                            "event_t": ev["t"], "event_place": ev["place"]})

    # ------------------------------------------------------------------ names (SOC-NAME-01)
    def known_name(self, p, qid):
        """The name p believes qid has, or None. It may be wrong (misheard or told wrongly)."""
        return (p["mind"].belief(f"name:{qid}") or {}).get("value")

    def called(self, p, q) -> str:
        """How p would refer to q: the name p believes, or a description of what p can see."""
        n = self.known_name(p, q["id"])
        return n if n else f"a stranger in a {q['coat']} coat"

    def _rehearse_name(self, p, qid, fresh=False):
        """SOC-NAME-02: hearing or recalling a name strengthens it; a newly learned name starts unrehearsed."""
        rec = p.setdefault("name_memory", {}).setdefault(str(qid), {"last": self.t, "n": 0})
        rec["n"] = 0 if fresh else rec["n"] + 1
        rec["last"] = self.t

    def name_retention(self, p, qid) -> float:
        """SOC-NAME-02: chance of recalling the name p believes qid has, now. 1 for names never at risk."""
        b = p["mind"].belief(f"name:{qid}")
        if not b:
            return 0.0
        rec = p.get("name_memory", {}).get(str(qid))
        if rec is None or b.get("note") == "seeded" or p["mind"].r(qid)["familiarity"] >= SC.NAME_SECURE_FAMILIARITY:
            return 1.0
        return math.exp(-(self.t - rec["last"]) / 1440.0 / (SC.NAME_TAU_DAYS * (1 + rec["n"])))

    def recall_name(self, p, qid):
        """SOC-NAME-02: try to recall the name of qid when it is needed. Success rehearses it; failure leaves the
        belief in place (it may come back) and is remembered for a while, so the person may ask again."""
        name = self.known_name(p, qid)
        if name is None:
            return None
        r = self.name_retention(p, qid)
        if r >= 1.0:
            return name
        if self._draw(f"names{p['id']}", lambda st: st.random()) < r:
            self._rehearse_name(p, qid)
            return name
        p.setdefault("name_blank", {})[str(qid)] = self.t
        self.add_event("could_not_recall_name", [p["id"], qid], {"retention": round(r, 4),
                                                                 "engine_truth": {"believed": name, "visibility": "observer only"}},
                       place=p["place"])
        return None

    @staticmethod
    def _near_miss(name, st) -> str:
        """A name heard but not understood: one vowel taken for another (design)."""
        vowels = "aeiou"
        pos = [i for i, ch in enumerate(name) if ch.lower() in vowels]
        if not pos:
            return name + "a"
        i = pos[st.randint(0, len(pos) - 1)]
        alt = [v for v in vowels if v != name[i].lower()]
        v = alt[st.randint(0, len(alt) - 1)]
        return name[:i] + (v.upper() if name[i].isupper() else v) + name[i + 1:]

    def _hear_name(self, li, who, said, h, eid, how):
        """li hears that person `who` is called `said`. Understood: believed with the confidence of the way it was
        heard; heard but not understood: a near miss kept with low confidence; not heard: nothing."""
        if not h or not h.get("heard") or said is None or li["id"] == who:
            return None
        conf = {"self": SC.NAME_CONF_SELF, "told": SC.NAME_CONF_TOLD, "overheard": SC.NAME_CONF_OVERHEARD}[how]
        old = li["mind"].belief(f"name:{who}")
        if h.get("understood"):
            value = said
        elif old and old["confidence"] >= SC.NAME_CONF_MISHEARD:
            return None             # a near miss would not replace what is believed: nothing to draw
        else:
            value = self._draw(f"perc{li['id']}", lambda st: self._near_miss(said, st))
            conf = SC.NAME_CONF_MISHEARD
        if old and old["value"] == value:
            self._rehearse_name(li, who)            # SOC-NAME-02: hearing it again
            if conf <= old["confidence"]:
                return None
        elif old and conf <= old["confidence"]:
            return None             # a different name needs a more certain source to replace the one believed
        ev = self.add_event("learned_name", [li["id"], who], {"heard_as": value, "how": how, "understood": bool(h.get("understood")),
                                                            "engine_truth": {"correct": value == self.people[who]["name"],
                                                                             "visibility": "observer only"}},
                            [cause(eid)], place=li["place"])
        if not (old and old["value"] == value):
            self._rehearse_name(li, who, fresh=True)
        li["mind"].believe(self.t, f"name:{who}", value, conf, "heard" if how == "overheard" else "told", [ev],
                           note={"self": "said by its owner", "told": "told by someone else", "overheard": "overheard"}[how])
        return ev

    def _name_topics(self, sp, li, c):
        """Conversation topics about names that arise for the speaker now (SOC-NAME-01)."""
        m, out, tr = sp["mind"], [], sp["traits"]
        told = sp.setdefault("introduced_to", [])
        if li["id"] not in told and m.r(li["id"])["familiarity"] < 0.3:
            out.append(("introduce_self", 0.6 + 0.3 * tr["extraversion"], {"name": sp["name"]}))
        nb = m.belief(f"name:{li['id']}")
        blank = sp.get("name_blank", {}).get(str(li["id"]))
        forgot = nb is not None and blank is not None and self.t - blank <= SC.NAME_BLANK_MIN    # SOC-NAME-02
        if (not nb or nb["confidence"] < 0.6 or forgot) and not c.setdefault("asked_name", {}).get(str(sp["id"])):
            out.append(("ask_name", 0.5 + 0.2 * tr["extraversion"] + (0.2 if nb else 0.0) - (SC.NAME_ASK_AGAIN_COST if forgot else 0.0),
                        {"again": True} if forgot else {}))
        for x in self.at(c["place"]):
            if x in (sp["id"], li["id"]) or self.known_name(sp, x):
                continue
            seen = any(self.figures.get(w["handle"]) == x and self.t - w["t"] <= 30 for w in m.working)
            if seen and str(x) not in c.setdefault("asked_who", {}):
                q = self.people[x]
                out.append(("ask_who", 0.3 + 0.2 * tr["extraversion"], {"about": f"the person in the {q['coat']} coat",
                                                                      "_x": x}))
                break
        return out

    def _name_exchange(self, sp, li, topic, content, eid, c, h):
        if topic == "introduce_self":
            sp.setdefault("introduced_to", []).append(li["id"])
            if h and h.get("heard"):
                self._hear_name(li, sp["id"], content["name"], h, eid, "self")
                for a, b in ((li, sp), (sp, li)):
                    a["mind"].adjust(self.t, b["id"], "familiarity", SC.INTRO_FAMILIARITY_GAIN, eid, "introduced")
        elif topic == "ask_name":
            c.setdefault("asked_name", {})[str(sp["id"])] = True
            if h and h.get("understood"):
                back = self.emit_sound(li, "speech", "normal", {"name": li["name"]}, to=sp["id"])
                hs = next((x for x in back if x["listener"] == sp["id"]), None)
                reid = self.add_event("told_name", [li["id"], sp["id"]], {"name": li["name"]}, [cause(eid)], place=c["place"])
                li.setdefault("introduced_to", []).append(sp["id"])
                self._hear_name(sp, li["id"], li["name"], hs, reid, "self")
                if hs and hs.get("heard"):
                    for a, b in ((li, sp), (sp, li)):
                        a["mind"].adjust(self.t, b["id"], "familiarity", SC.INTRO_FAMILIARITY_GAIN, reid, "introduced")
        elif topic == "ask_who":
            x = content.pop("_x")
            c.setdefault("asked_who", {})[str(x)] = True
            if not (h and h.get("understood")):
                return
            q = self.people[x]
            answer = self.recall_name(li, x) if self.perceive(li, q)["identified"] else None
            if answer is None:
                self.add_event("could_not_say_who", [li["id"], sp["id"]], {"about": content.get("about")}, [cause(eid)],
                               place=c["place"])
                return
            back = self.emit_sound(li, "speech", "normal", {"name": answer}, to=sp["id"])
            hs = next((y for y in back if y["listener"] == sp["id"]), None)
            reid = self.add_event("said_who", [li["id"], sp["id"], x], {"name": answer}, [cause(eid)], place=c["place"])
            self._hear_name(sp, x, answer, hs, reid, "told")

    def _name_in_greeting(self, p, q, heard, eid, used):
        """A greeting that uses a name: the person addressed corrects a wrong one, and bystanders who understood it
        and can see whom it was for learn the name (right or wrong) as overheard."""
        if not used:
            return
        hq = next((h for h in heard if h["listener"] == q["id"]), None)
        if used != q["name"] and hq and hq.get("understood"):
            back = self.emit_sound(q, "speech", "normal", {"name": q["name"]}, to=p["id"])
            hp = next((x for x in back if x["listener"] == p["id"]), None)
            ceid = self.add_event("name_corrected", [q["id"], p["id"]], {"was_called": used, "said": q["name"]}, [cause(eid)],
                                  place=q["place"])
            self._hear_name(p, q["id"], q["name"], hp, ceid, "self")
        for h in heard:
            b = self.people[h["listener"]]
            if b["id"] in (p["id"], q["id"]) or not h.get("understood"):
                continue
            if any(e.functional for e in b["body"].eyes) and self.dist(b, q) <= SC.OVERHEAR_SEE_M:
                self._hear_name(b, q["id"], used, h, eid, "overheard")

    def _meet_stranger(self, p, q, w, per):
        """Rules: SOC-NAME-01, SCEN-NEW-01. Someone p does not know is close by: p decides whether to go up and
        greet them; the other decides whether to stop and talk. Each considers a given stranger once per visit."""
        if p["act"] and p["act"]["kind"] in ("conversation", "sleep") or q["act"] and q["act"]["kind"] in ("conversation", "sleep"):
            return
        ck = f"s{q['id']}"
        if p.setdefault("considered", {}).get(ck) == p["visit_place_since"] or self._greeted_recently(p["id"], q["id"]):
            return
        p["considered"][ck] = p["visit_place_since"]
        tr = p["traits"]
        acquainted = sum(1 for k, r in p["mind"].rel.items() if r["familiarity"] >= SC.STRANGER_FAMILIARITY)
        opts = [("approach_stranger", 0.1 + 0.5 * tr["extraversion"] + 0.3 * (1 - acquainted / max(1, len(self.people) - 1))
                 - self._busy(p) + SC.W_LONELY_STRANGER * p["mind"].mood["loneliness"],
                 {"extraversion": tr["extraversion"], "people_known": acquainted, "loneliness": round(p["mind"].mood["loneliness"], 3)}),
                ("keep_to_self", 0.4 + 0.3 * (1 - tr["extraversion"]) + self._busy(p), {"busy": round(self._busy(p), 3)})]
        i, rec = self.choose(p, f"{self.called(p, q)} is nearby", opts)
        if opts[i][0] != "approach_stranger":
            return
        p["pos"] = self._beside(q["pos"], 1.2, p["place"])
        self.greeted[_pair(p["id"], q["id"])] = self.t
        heard = self.emit_sound(p, "greeting", "normal", to=q["id"])
        hq = next((h for h in heard if h["listener"] == q["id"]), None)
        eid = self.add_event("approached_stranger", [p["id"], q["id"]], {"decision": rec, "heard": bool(hq and hq["heard"])},
                             place=p["place"])
        if not (hq and hq["heard"]):
            return
        rq, tq = q["mind"].r(p["id"]), q["traits"]
        opts_q = [("stop_to_talk", 0.2 + 0.4 * tq["extraversion"] + 0.2 * tq["agreeableness"] - self._busy(q), {}),
                  ("excuse_self", 0.35 + self._busy(q) + 0.2 * (1 - tq["agreeableness"]) + 0.3 * q["felt"]["unwell"], {})]
        j, recq = self.choose(q, f"{self.called(q, p)} comes up and greets me", opts_q)
        if opts_q[j][0] == "excuse_self":
            self.add_event("declined_talk", [q["id"], p["id"]], {"decision": recq, "stranger": True}, [cause(eid)], place=p["place"])
            return
        self.start_conversation([p["id"], q["id"]], eid)

    # ------------------------------------------------------------------ conversation
    def _maybe_converse(self, p, q, cause_eid):
        if p["act"] and p["act"]["kind"] == "conversation" or q["act"] and q["act"]["kind"] == "conversation":
            return
        if q["body"].asleep or p["body"].asleep:
            return
        rp, rq = p["mind"].r(q["id"]), q["mind"].r(p["id"])
        has_agenda = any(g["kind"] == "raise_grievance" and g["with"] == q["id"] for g in p["mind"].goals) or \
            any(g["kind"] == "raise_grievance" and g["with"] == p["id"] for g in q["mind"].goals)
        mp, mq = p["mind"].mood, q["mind"].mood
        opts = [("propose_talk", 0.1 + rp["affection"] + 0.3 * p["traits"]["extraversion"] - self._busy(p) + (0.4 if has_agenda else 0)
                 + SC.W_LONELY_TALK * mp["loneliness"] + SC.W_MOOD_TALK * mp["valence"],
                 {"loneliness": round(mp["loneliness"], 3), "mood": round(mp["valence"], 3)}),
                ("move_on", 0.45 + self._busy(p), {})]
        i, rec = self.choose(p, f"after greeting {self.called(p, q)}", opts)
        if opts[i][0] != "propose_talk":
            return
        opts_q = [("accept", 0.15 + rq["affection"] + 0.2 * q["traits"]["extraversion"] - self._busy(q) - 0.6 * rq["resentment"]
                   + SC.W_LONELY_ACCEPT * mq["loneliness"], {"loneliness": round(mq["loneliness"], 3)}),
                  ("decline", 0.4 + self._busy(q) + 0.3 * q["felt"]["unwell"], {"unwell": q["felt"]["unwell"]})]
        j, recq = self.choose(q, f"{self.called(q, p)} wants to talk", opts_q)
        if opts_q[j][0] == "decline":
            eid = self.add_event("declined_talk", [q["id"], p["id"]], {"decision": recq}, [cause(cause_eid)], place=p["place"])
            p["mind"].remember(self.t, "declined", {"who": q["id"]}, "observed", 0.8, event_id=eid, about=[q["id"]])
            return
        self.start_conversation([p["id"], q["id"]], cause_eid)

    def start_conversation(self, ids, cause_eid=None, minutes=None) -> str:
        self.counters["conv"] += 1
        cid = f"c{self.counters['conv']}"
        if minutes is None:
            minutes = self._draw("conv", lambda s: s.randint(4, 14))
        for pid in ids:
            self._pause_activity(self.people[pid])
            self.people[pid]["act"] = {"kind": "conversation", "conv": cid, "start": self.t, "end": self.t + minutes,
                                       "place": self.people[pid]["place"], "data": {}, "id": self._act_id()}
        a, b = self.people[ids[0]], self.people[ids[1]]
        b["pos"] = self._beside(a["pos"], 1.2, a["place"])
        self.convs[cid] = {"id": cid, "members": list(ids), "start": self.t, "planned_end": self.t + minutes,
                           "turn": 0, "topics": [], "place": a["place"]}
        eid = self.add_event("conversation_started", list(ids), {"conv": cid, "planned_min": minutes},
                             [cause(cause_eid)] if cause_eid is not None else [], place=a["place"])
        self.convs[cid]["start_event"] = eid
        self.sched.schedule(self.t + 1, PRIO_SOCIAL, "conv_turn", {"c": cid})
        return cid

    def h_conv_turn(self, pl):
        cid = pl["c"]
        c = self.convs.get(cid)
        if not c:
            return
        members = [self.people[m] for m in c["members"]]
        if any(m["place"] != c["place"] or m["body"].asleep for m in members) or self.t >= c["planned_end"]:
            return self.end_conversation(cid, "time" if self.t >= c["planned_end"] else "apart")
        speaker = members[c["turn"] % 2]
        listener = members[(c["turn"] + 1) % 2]
        c["turn"] += 1
        # either may choose to leave at any turn: urgency or discomfort
        for m in members:
            urgent = m["felt"]["unwell"] * 0.8 + max(0.0, m["body"].water_l - 1.5) * 0.3
            if urgent > 0.6 and self._draw(f"dec{m['id']}", lambda s: s.chance(0.3)):
                return self.end_conversation(cid, f"{m['name']} left early")
        topic, content = self._choose_topic(speaker, listener, c)
        heard = self.emit_sound(speaker, "speech", "normal", content, to=listener["id"])
        h = next((x for x in heard if x["listener"] == listener["id"]), None)
        understood = bool(h and h["understood"])
        eid = self.add_event("utterance", [speaker["id"], listener["id"]], {
            "conv": cid, "topic": topic, "content": content, "understood": understood,
            "hearing": h["terms"] if h else None}, [cause(c["start_event"])], place=c["place"])
        speaker["mind"].adjust(self.t, listener["id"], "familiarity", 0.003, eid, "talked")
        if topic in NAME_TOPICS:
            self._name_exchange(speaker, listener, topic, content, eid, c, h)
        if understood and topic not in NAME_TOPICS:
            self._receive(listener, speaker, topic, content, eid, c)
        elif not understood:
            listener["mind"].remember(self.t, "missed_words", {"who": speaker["id"], "noise_db": round(self.noise(c["place"]), 1)},
                                      "heard", 0.6, event_id=eid, about=[speaker["id"]])
        for oid in self.at(c["place"]):
            if oid in c["members"]:
                continue
        self.sched.schedule(self.t + 1, PRIO_SOCIAL, "conv_turn", {"c": cid})

    def _choose_topic(self, sp, li, c):
        m = sp["mind"]
        cands = []
        for g in m.goals:
            if g["kind"] == "raise_grievance" and g["with"] == li["id"] and not g.get("done"):
                cands.append(("grievance", 0.5 + 0.5 * sp["traits"]["assertiveness"],
                              {k: g[k] for k in ("about_event", "event_t", "event_place") if k in g}))
        if (m.belief(f"health:{li['id']}") or {}).get("value") == "coughing":
            cands.append(("ask_health", 0.6, {}))
        if sp["felt"]["unwell"] > 0.3:
            cands.append(("mention_unwell", 0.5, {}))
        hh = self.households[sp["household"]]
        if sp["felt"]["unwell"] > 0.3 and hh["water_l"] < 8 and li["household"] != sp["household"]:
            cands.append(("ask_help_water", 0.3 + sp["felt"]["unwell"] - 0.3 * sp["traits"]["independence"], {}))
        u_food = self._food_wanted(sp, li)
        if u_food is not None:
            cands.append(("ask_for_food", u_food, {"store_kcal": round(hh["food_kcal"])}))
        u_item = self._item_wanted(sp, li)
        if u_item is not None:
            cands.append(("ask_for_item", u_item, {"kind": "pot"}))
        news = [mm for mm in m.memories[-60:] if mm["kind"] in ("observed_edge", "observed_well", "recognised", "missed_greeting", "read")
                and self.t - mm["t"] < 3 * 1440 and li["id"] not in mm["about"]]
        if news:
            cands.append(("news", 0.35, {"memory": news[-1]["id"], "kind": news[-1]["kind"], "content": news[-1]["content"]}))
        # Asked of someone the speaker believes can make lenses: the lens maker, or someone whose skill they trust.
        believed_maker = (m.belief(f"role:{li['id']}") or {}).get("value") == "lens maker" or \
            m.r(li["id"])["trust_skill"].get("lens_grinding", 0.0) >= SC.ORDER_SKILL_MIN
        if sp["near_struggles"] >= 3 and believed_maker and li["mind"].skills.get("lens_grinding", 0.0) > 0.0 and \
                not any(o["for"] == sp["id"] for o in self.orders.values()):
            cands.append(("request_lenses", 0.9, {}))
        u_learn = self._learn_interest(sp, li)
        if u_learn is not None:
            cands.append(("ask_to_learn", u_learn, {"craft": "lens_grinding"}))
        cands.extend(self._name_topics(sp, li, c))
        gift = self._gift_offer(sp, li)
        if gift is not None:
            cands.append(("offer_gift", gift[0], {"object": gift[1], "kind": self.objects[gift[1]]["kind"]}))
        cands.append(("small_talk", 0.3, {}))
        cands.append(("joke", 0.15 + 0.2 * sp["traits"]["extraversion"], {}))
        i, _ = self.choose(sp, f"talking with {self.called(sp, li)}", [(t, u, {}) for t, u, _ in cands], temp=0.2)
        topic = cands[i][0]
        content = {"topic": topic, **cands[i][2]}
        if topic == "grievance":
            for g in m.goals:
                if g["kind"] == "raise_grievance" and g["with"] == li["id"]:
                    g["done"] = True
        return topic, content

    def _receive(self, li, sp, topic, content, eid, c):
        lm, sm = li["mind"], sp["mind"]
        if topic == "joke":
            laugh_p = 0.3 + 0.5 * lm.r(sp["id"])["affection"]
            if self._draw(f"dec{li['id']}", lambda s: s.chance(laugh_p)):
                self.emit_sound(li, "laugh", "raised")
                self.add_event("laughed", [li["id"]], {"at_joke_by": sp["id"]}, [cause(eid)], place=c["place"])
                lm.adjust(self.t, sp["id"], "affection", 0.02, eid, "shared a laugh", saturating=True)
                sm.adjust(self.t, li["id"], "affection", 0.015, eid, "shared a laugh", saturating=True)
        elif topic == "small_talk":
            lm.adjust(self.t, sp["id"], "familiarity", 0.005, eid, "talked")
        elif topic == "news":
            lm.remember(self.t, "told", {"by": sp["id"], "about": content["kind"], "content": content["content"]},
                        "told", 0.6 * lm.r(sp["id"])["familiarity"] + 0.2, event_id=eid, about=[sp["id"]])
            if content["kind"] == "observed_edge":
                ed = content["content"]
                lm.believe(self.t, f"edge:{ed['edge']}", ed["state"], 0.6, "told", [eid], note=f"told by {self.called(li, sp)}")
            if content["kind"] == "observed_well":
                lm.believe(self.t, "well_low", content["content"]["low"], 0.6, "told", [eid])
        elif topic == "ask_health":
            if sp["id"] != li["id"]:
                honest_share = li["felt"]["unwell"] > 0.2
                reply = "not feeling well" if honest_share else "fine"
                self.add_event("health_reply", [li["id"], sp["id"]], {"reply": reply}, [cause(eid)], place=c["place"])
                if honest_share:
                    sm.believe(self.t, f"health:{li['id']}", "unwell (told)", 0.8, "told", [eid])
                    self._offer_help(sp, li, eid)
        elif topic == "mention_unwell":
            lm.believe(self.t, f"health:{sp['id']}", "unwell (told)", 0.8, "told", [eid])
            self._offer_help(li, sp, eid)
        elif topic == "ask_help_water":
            self._consider_help_request(li, sp, eid)
        elif topic == "grievance":
            self._resolve_grievance(sp, li, content, eid, c)
        elif topic == "request_lenses":
            self._lens_request(sp, li, eid)
        elif topic == "ask_to_learn":
            self._apprentice_request(sp, li, eid)
        elif topic == "ask_for_food":
            self._food_request(sp, li, eid)
        elif topic == "ask_for_item":
            self._item_request(sp, li, eid)
        elif topic == "offer_gift":
            self._gift_answer(sp, li, content, eid)


    def _offer_help(self, helper, person, cause_eid):
        hh = self.households[person["household"]]
        if hh["water_l"] >= 10:
            return
        # One open offer at a time: no repeat while help is promised or was offered in the last 3 h.
        if any(g["kind"] == "help_water" and g["for"] == person["id"] for g in helper["mind"].goals):
            return
        last = helper.setdefault("offered_help", {}).get(str(person["id"]))
        if last is not None and self.t - last < 180:
            return
        helper["offered_help"][str(person["id"])] = self.t
        ru = helper["mind"].r(person["id"])
        opts = [("offer_water_help", 0.1 + ru["affection"] + 0.2 * helper["traits"]["agreeableness"] - self._busy(helper), {}),
                ("no_offer", 0.45, {})]
        i, rec = self.choose(helper, f"{self.called(helper, person)} is unwell", opts)
        if opts[i][0] != "offer_water_help":
            return
        eid = self.add_event("help_offered", [helper["id"], person["id"]], {"task": "fetch water", "decision": rec},
                             [cause(cause_eid)], place=helper["place"])
        rp = person["mind"].r(helper["id"])
        optsp = [("accept_help", 0.2 + person["felt"]["unwell"] + 0.3 * rp["affection"] - 0.3 * person["traits"]["independence"], {}),
                 ("decline_help", 0.35 + 0.3 * person["traits"]["independence"], {})]
        j, recp = self.choose(person, f"{self.called(person, helper)} offers to fetch water", optsp)
        if optsp[j][0] == "accept_help":
            self._commit_help(helper, person, eid)
        else:
            self.add_event("help_declined", [person["id"], helper["id"]], {"decision": recp}, [cause(eid)], place=helper["place"])

    def _consider_help_request(self, helper, person, cause_eid):
        ru = helper["mind"].r(person["id"])
        opts = [("agree", 0.15 + ru["affection"] + 0.2 * helper["traits"]["agreeableness"] + 0.3 * ru["gratitude"] - self._busy(helper), {}),
                ("decline", 0.4 + self._busy(helper) + 0.3 * helper["felt"]["unwell"], {})]
        i, rec = self.choose(helper, f"{self.called(helper, person)} asks for water", opts)
        eid = self.add_event("help_request_answer", [helper["id"], person["id"]], {"answer": opts[i][0], "decision": rec},
                             [cause(cause_eid)], place=helper["place"])
        if opts[i][0] == "agree":
            self._commit_help(helper, person, eid)
        else:
            person["mind"].remember(self.t, "help_declined", {"by": helper["id"]}, "observed", 0.8, event_id=eid, about=[helper["id"]])

    def _commit_help(self, helper, person, cause_eid):
        helper["mind"].goals.append({"kind": "help_water", "for": person["id"], "since": self.t, "cause": cause_eid,
                                     "due": self.t + 6 * 60})
        helper["mind"].adjust(self.t, person["id"], "commitment", 0.05, cause_eid, "promised help")
        person["mind"].believe(self.t, f"promise:{helper['id']}:water", True, 0.8, "told", [cause_eid])

    def _resolve_grievance(self, sp, li, content, eid, c):
        """sp says li walked past them. li answers from li's own memory, not from world truth."""
        # The grievance carries when and where it happened, so no old event is looked up. Goals from
        # saves made before this field existed fall back to the in-memory log (never the disk archive).
        ev = {"t": content["event_t"], "place": content["event_place"]} if "event_t" in content \
            else self.log.get_live(content["about_event"])
        if ev is None:
            mems = []
        else:
            t0 = ev["t"]
            mems = li["mind"].recall(self.t, lambda m: m["kind"] in ("saw", "walked_past", "recognised") and abs(m["t"] - t0) <= 20
                                     and m["content"].get("place", ev["place"]) == ev["place"], min_strength=0.2)
        saw_unclear = [m for m in mems if m["kind"] in ("saw", "walked_past") and m["content"].get("id_guess") != sp["id"]
                       or (m["kind"] == "walked_past")]
        saw_clear = [m for m in mems if m["kind"] == "saw" and m["content"].get("id_guess") == sp["id"] and m["confidence"] >= ID_CONFIDENCE]
        if saw_clear:
            explanation = "saw you but I was in a hurry"
            factor = 0.6
        elif saw_unclear:
            explanation = "saw someone but could not make out who it was"
            factor = 0.15
        else:
            explanation = "did not see you at all"
            factor = 0.3
        trust = sm_trust = sp["mind"].r(li["id"])["affection"] * 0.5 + 0.4
        old = sp["mind"].belief(f"snub:{content['about_event']}")
        new_p = round(old["value"]["p_snub"] * (factor + (1 - factor) * (1 - sm_trust)), 4) if old else None
        reid = self.add_event("grievance_answered", [li["id"], sp["id"]], {
            "explanation": explanation, "based_on_memories": [m["id"] for m in mems],
            "p_snub_before": old["value"]["p_snub"] if old else None, "p_snub_after": new_p},
            [cause(eid), cause(content["about_event"], "recorded", "the interpretation being discussed")], place=c["place"])
        if old:
            sp["mind"].believe(self.t, f"snub:{content['about_event']}", {"who": li["id"], "p_snub": new_p}, 0.7, "told", [reid],
                               note=f"{self.called(sp, li)} said: {explanation}")
            delta = (old["value"]["p_snub"] - new_p) * 0.25
            if delta > 0:
                sp["mind"].adjust(self.t, li["id"], "resentment", -delta, reid, "heard an explanation")
                sp["mind"].adjust(self.t, li["id"], "affection", 0.02, reid, "talked it through", saturating=True)
        li["mind"].remember(self.t, "learned", {"that": f"{self.called(li, sp)} felt ignored", "explained": explanation},
                            "told", 0.8, salience=0.35, event_id=reid, about=[sp["id"]])
        li["mind"].believe(self.t, f"was_thought_ignoring:{sp['id']}", True, 0.8, "told", [reid])
        if explanation.startswith("saw someone") and li["glasses"]:
            li["glasses_habit"] = round(min(0.95, li["glasses_habit"] + 0.15), 3)
            self.add_event("habit_changed", [li["id"]], {"habit": "wear glasses outdoors", "now": li["glasses_habit"],
                                                        "because": "learned a friend felt ignored"}, [cause(reid)])

    def end_conversation(self, cid, reason):
        c = self.convs.pop(cid)
        eid = self.add_event("conversation_ended", c["members"], {"conv": cid, "reason": reason, "turns": c["turn"]},
                             [cause(c["start_event"])], place=c["place"])
        for m in c["members"]:
            p = self.people[m]
            other = [x for x in c["members"] if x != m][0]
            p["mind"].adjust(self.t, other, "familiarity", 0.01, eid, "spent time together")
            p["mind"].remember(self.t, "talked", {"with": other, "turns": c["turn"]}, "observed", 0.9, event_id=eid, about=[other])
            p["last_seen"][str(other)] = self.t
            if p["act"] and p["act"]["kind"] == "conversation":
                p["act"] = None
                self._resume_or_decide(p)

    # ------------------------------------------------------------------ activities
    def _act_id(self):
        self.counters["act"] += 1
        return self.counters["act"]

    def _pause_activity(self, p):
        a = p["act"]
        if a and a["kind"] != "conversation":
            a["remaining"] = max(0, a["end"] - self.t)
            a["paused_at"] = self.t
            self.sched.cancel(lambda e: e[3] in ("act_end", "arrive", "decide") and e[4].get("p") == p["id"])
            p["paused"] = a
            self.add_event("activity_paused", [p["id"]], {"activity": a["kind"], "remaining_min": a["remaining"]})
        elif a is None:
            self.sched.cancel(lambda e: e[3] == "decide" and e[4].get("p") == p["id"])

    def _resume_or_decide(self, p):
        a = p.pop("paused", None)
        if a:
            a["end"] = self.t + a["remaining"]
            a.pop("paused_at", None)
            p["act"] = a
            kind = "arrive" if a["kind"] == "travel" else "act_end"
            self.sched.schedule(a["end"], PRIO_AGENT, kind, {"p": p["id"], "act": a["id"]})
            self.add_event("activity_resumed", [p["id"]], {"activity": a["kind"], "remaining_min": a["remaining"]})
        else:
            self.sched.schedule(self.t, PRIO_AGENT, "decide", {"p": p["id"]})

    def start_activity(self, p, kind, place, minutes, data=None, decision=None):
        """Typed action entry point. Validated by actions.validate before anything changes."""
        A.validate({"type": kind, "place": place, "minutes": minutes, "data": data or {}}, self, p)
        if place != p["place"]:
            route = self.plan(p, place)
            if route is None:
                self.add_event("route_unavailable", [p["id"]], {"to": place, "for": kind})
                self.sched.schedule(self.t + 10, PRIO_AGENT, "decide", {"p": p["id"]})
                return
            then = {"kind": kind, "place": place, "minutes": minutes, "data": data or {}}
            self._travel(p, route, then, decision)
            return
        aid = self._act_id()
        p["act"] = {"kind": kind, "start": self.t, "end": self.t + minutes, "place": place, "data": data or {}, "id": aid,
                    "decision": decision["id"] if decision else None}
        if kind == "sleep":
            p["body"].asleep = True
        # The full decision record (options, utilities, terms) is kept in the durable log once, at the
        # event the decision produced, so "why did they do this?" survives saves and the per-person cap.
        full = decision if (decision and not decision.get("_logged")) else None
        aev = self.add_event("activity", [p["id"]], {"activity": kind, "minutes": minutes, "decision": decision["id"] if decision else None,
                                              **({"decision_record": full} if full else {}),
                                              **({"data": data} if data else {})}, place=place)
        self.sched.schedule(self.t + minutes, PRIO_AGENT, "act_end", {"p": p["id"], "act": aid})
        if kind == "visit":
            f = self.people[data["friend"]]
            if f["place"] == place and not f["body"].asleep and f["alive"]:
                p["pos"] = self._beside(f["pos"], 1.0, place)
                self.greeted[_pair(p["id"], f["id"])] = self.t
                eid = self.add_event("visited", [p["id"], f["id"]], {"friend_home": True}, [cause(aev)], place=place)
                f["mind"].remember(self.t, "visited_by", {"who": p["id"]}, "observed", 0.9, salience=0.3, event_id=eid, about=[p["id"]])
                f["mind"].adjust(self.t, p["id"], "affection", 0.02, eid, "came to visit", saturating=True)
                if f["act"] is None or f["act"]["kind"] != "conversation":
                    self.start_conversation([p["id"], f["id"]], eid, minutes=self._draw("conv", lambda s: s.randint(10, 30)))
            else:
                eid = self.add_event("visited", [p["id"]], {"friend_home": False, "friend": f["id"]}, [cause(aev)], place=place)
                p["mind"].remember(self.t, "not_home", {"who": f["id"]}, "observed", 0.9, event_id=eid, about=[f["id"]])
        if kind == "attend_gathering" and self.gathering is not None:
            self._take_seat(p)

    def believed_edges(self, p) -> dict:
        out = {}
        for eid, e in self.edges.items():
            b = p["mind"].belief(f"edge:{eid}")
            ev = dict(e)
            if b:
                ev["open"], ev["steps"] = b["value"]["open"], b["value"]["steps"]
            out[eid] = ev
        return out

    def plan(self, p, dest, edges=None):
        b = p["body"]
        return S.plan_route(p["place"], dest, edges or self.believed_edges(p), b.mobility.to_dict(),
                            self.env["rain_24h"] > 3.0, p["felt"]["pain"], b.fatigue_multiplier())

    def _travel(self, p, route, then, decision):
        aid = self._act_id()
        legs = route["legs"]
        p["act"] = {"kind": "travel", "start": self.t, "place": p["place"], "id": aid, "legs": legs, "leg": 0,
                    "then": then, "end": self.t + max(1, math.ceil(legs[0]["time_s"] / 60)),
                    "decision": decision["id"] if decision else None, "planned_total_s": round(route["time_s"], 1)}
        self.add_event("travel_started", [p["id"]], {"to": then["place"], "route": [l["edge"] for l in legs],
                                                    "planned_s": round(route["time_s"], 1), "steps": route["steps"],
                                                    "for": then["kind"], "decision": decision["id"] if decision else None,
                                                    **({"decision_record": decision} if decision else {})},
                       place=p["place"])
        self._begin_leg(p)

    def _begin_leg(self, p):
        a = p["act"]
        leg = a["legs"][a["leg"]]
        true_edge = self.edges[leg["edge"]]
        tr = S.edge_traverse(p["body"].mobility.to_dict(), true_edge, self.env["rain_24h"] > 3.0, p["felt"]["pain"],
                             p["body"].fatigue_multiplier())
        if tr is None:
            # The path is not as believed: the person finds out here.
            eid = self.add_event("path_not_as_expected", [p["id"]], {"edge": leg["edge"], "true_state": {"open": true_edge["open"], "steps": true_edge["steps"]}},
                                 place=p["place"])
            self._observe_edge(p, leg["edge"], eid)
            then = a["then"]
            p["act"] = None
            route = self.plan(p, then["place"])
            if route is None:
                self.add_event("route_unavailable", [p["id"]], {"to": then["place"], "for": then["kind"]}, [cause(eid)])
                self.sched.schedule(self.t + 5, PRIO_AGENT, "decide", {"p": p["id"]})
            else:
                self._travel(p, route, then, None)
            return
        a["end"] = self.t + max(1, math.ceil(tr["time_s"] / 60))
        p["steps_24h"] += tr["steps"]
        self.sched.schedule(a["end"], PRIO_AGENT, "arrive", {"p": p["id"], "act": a["id"]})

    def _observe_edge(self, p, eid_edge, cause_eid):
        e = self.edges[eid_edge]
        state = {"open": e["open"], "steps": e["steps"]}
        old = p["mind"].belief(f"edge:{eid_edge}")
        if old and old["value"] == state:
            return
        p["mind"].believe(self.t, f"edge:{eid_edge}", state, 0.95, "observed", [cause_eid] if cause_eid is not None else [])
        p["mind"].remember(self.t, "observed_edge", {"edge": eid_edge, "state": state}, "observed", 0.95,
                           salience=0.4, event_id=cause_eid)

    def h_arrive(self, pl):
        p = self.people[pl["p"]]
        a = p["act"]
        if not a or a["id"] != pl["act"]:
            return
        leg = a["legs"][a["leg"]]
        p["place"] = leg["to"]
        p["visit_place_since"] = self.t
        h = self.places[p["place"]]["half"]
        p["pos"] = list(self._draw(f"move{p['id']}", lambda s: (s.uniform(-h, h), s.uniform(-h, h))))
        for eid_edge, e in self.edges.items():
            if p["place"] in (e["a"], e["b"]):
                self._observe_edge(p, eid_edge, None)
        if p["place"] == "well":
            low = self.env["well_l"] < S.WELL_LOW_L
            if (p["mind"].belief("well_low") or {}).get("value") != low:
                eid = self.add_event("observed_well", [p["id"]], {"low": low, "well_l_true": round(self.env["well_l"])}, place="well")
                p["mind"].believe(self.t, "well_low", low, 0.9, "observed", [eid])
                p["mind"].remember(self.t, "observed_well", {"low": low}, "observed", 0.9, salience=0.3, event_id=eid)
        a["leg"] += 1
        if a["leg"] < len(a["legs"]):
            self._begin_leg(p)
            return
        then = a["then"]
        self.add_event("arrived", [p["id"]], {"place": p["place"], "elapsed_min": self.t - a["start"],
                                              "planned_s": a.get("planned_total_s")}, place=p["place"])
        p["act"] = None
        self.start_activity(p, then["kind"], then["place"], then["minutes"], then["data"],
                            {"id": a.get("decision"), "_logged": True} if a.get("decision") else None)

    def h_act_end(self, pl):
        p = self.people[pl["p"]]
        a = p["act"]
        if not a or a["id"] != pl["act"]:
            return
        self._complete(p, a)
        if p["act"] is a:
            p["act"] = None
            self.sched.schedule(self.t, PRIO_AGENT, "decide", {"p": p["id"]})

    def _complete(self, p, a):
        b = p["body"]
        hh = self.households[p["household"]]
        k = a["kind"]
        if k == "sleep":
            b.asleep = False
        elif k == "eat":
            take = min(hh["food_kcal"], 700.0)
            hh["food_kcal"] -= take
            b.energy_kcal = max(-300.0, b.energy_kcal - take)
        elif k == "drink":
            take = min(hh["water_l"], max(0.3, b.water_l))
            hh["water_l"] -= take
            b.water_l = max(0.0, b.water_l - take)
        elif k == "draw_water":
            src = a["data"]["source"]
            amount = b.mobility.carry_l * (0.6 if p["felt"]["unwell"] > 0.4 else 1.0)
            if src == "well":
                amount = min(amount, self.env["well_l"])
                self.env["well_l"] -= amount
            a["data"]["amount"] = amount
            for_hh = a["data"].get("for_household", p["household"])
            self.start_activity(p, "deliver_water", self.households[for_hh]["home"], 3,
                                {"amount": amount, "for_household": for_hh, "for_person": a["data"].get("for_person")})
            return
        elif k == "deliver_water":
            tgt = self.households[a["data"]["for_household"]]
            tgt["water_l"] += a["data"]["amount"]
            fp = a["data"].get("for_person")
            if fp:
                q = self.people[fp]
                eid = self.add_event("help_given", [p["id"], fp], {"task": "fetched water", "litres": round(a["data"]["amount"], 1)},
                                     place=p["place"])
                q["mind"].adjust(self.t, p["id"], "gratitude", 0.15, eid, "brought water")
                q["mind"].adjust(self.t, p["id"], "dependence", 0.05, eid, "relied on them")
                q["mind"].record_promise(self.t, p["id"], True, eid, "kept promise")
                q["mind"].remember(self.t, "helped_by", {"who": p["id"], "task": "water"}, "observed", 0.9, salience=0.4,
                                   event_id=eid, about=[p["id"]])
                p["mind"].goals = [g for g in p["mind"].goals if not (g["kind"] == "help_water" and g["for"] == fp)]
        elif k == "fetch_food_for":
            d = a["data"]
            take = min(float(d["kcal"]), hh["food_kcal"])
            hh["food_kcal"] -= take
            self.start_activity(p, "deliver_food", self.households[d["for_household"]]["home"], 3,
                                {"for_person": d["for_person"], "for_household": d["for_household"], "kcal": take})
            return
        elif k == "deliver_food":
            self._food_delivered(p, a["data"])
        elif k == "fetch_gift":
            d = dict(a["data"])
            o = self.objects.get(d["object"])
            if not (o and o.get("owner") == p["id"] and o["condition"] == "intact"):
                d["object"] = None      # no longer theirs to give: nothing to carry
            self.start_activity(p, "deliver_gift", self.households[d["for_household"]]["home"], 3, d)
            return
        elif k == "deliver_gift":
            self._gift_delivered(p, a["data"])
        elif k == "work":
            self._work_effects(p, a)
        elif k == "apprentice":
            self._lesson(p, a)
        elif k == "harvest":
            take = min(self.env["garden_kcal"], S.HARVEST_KCAL_PER_SESSION * b.hand_dexterity,
                       max(0.0, S.MARKET_STOCK_TARGET_KCAL - self.market_food_kcal))
            self.env["garden_kcal"] -= take
            self.market_food_kcal += take
            # A session counts as well done when there was produce to carry or the market was already full;
            # only an empty garden makes it a poor one (SOC-WORK-01, design).
            room = S.MARKET_STOCK_TARGET_KCAL - (self.market_food_kcal - take)
            self._practised(p, "gardening", 1.0 if room <= 0 or take > 0 else 0.0)
        elif k == "collect_food":
            take = min(self.market_food_kcal, 5000.0)
            self.market_food_kcal -= take
            hh["food_kcal"] += take
            # Rules: BODY-FAST-01. A fruitless trip is remembered, so the person does not keep walking to an
            # empty market; a successful one corrects the belief.
            was_empty = (p["mind"].belief("market_empty") or {}).get("value")
            if take <= 0.0:
                eid = self.add_event("found_no_food", [p["id"]], {"place": "square"}, place=p["place"])
                p["mind"].believe(self.t, "market_empty", True, 0.9, "observed", [eid])
            elif was_empty:
                eid = self.add_event("found_food", [p["id"]], {"kcal": round(take)}, place=p["place"])
                p["mind"].believe(self.t, "market_empty", False, 0.9, "observed", [eid])
        elif k == "attend_gathering":
            pass

    def _near_task(self, p, detail_m, with_lenses=True):
        return binocular_task(p["body"].eyes, self.lenses(p) if with_lenses else None,
                              age_years=p["body"].age_years, detail_m=detail_m, dist_m=0.35,
                              contrast=0.5, lum_cd_m2=S.sky.surface_luminance_cd_m2(self.lux(p["place"]), 0.5),
                              pupil_scale=p["body"].pupil_scale)

    def _beside(self, pos, gap: float, place: str) -> list:
        """A spot `gap` metres to the side of pos, inside the place's footprint (the other side if there is no
        room); used when seating a visitor or a conversation partner (OBS-MAP-01 draws people inside places)."""
        h = self.places[place]["half"]
        x = pos[0] + gap if pos[0] + gap <= h else pos[0] - gap
        return [max(-h, min(h, x)), max(-h, min(h, pos[1]))]

    def _apprentices_of(self, maker_id: int) -> list[int]:
        return [q for q in sorted(self.people) if self.people[q].get("apprentice_of") == maker_id]

    def _craft_of(self, a) -> str:
        d = a.get("data") or {}
        if "craft" in d:
            return d["craft"]
        # Older saves and records named the person's trade instead of the craft.
        return next((c for c, v in SC.CRAFTS.items() if v["label"] == d.get("role")), "storytelling")

    def _held(self, pid, kind) -> int:
        return sum(1 for o in self.objects.values() if o.get("owner") == pid and o["kind"] == kind and o["condition"] == "intact")

    def _craft_options(self, p) -> list:
        """Rules: SOC-WORK-01. Every craft the person could take up now, with the terms of its utility."""
        m, opts = p["mind"], []
        for c in sorted(SC.CRAFTS):
            spec = SC.CRAFTS[c]
            skill = m.skills.get(c, 0.0)
            if spec.get("needs_method") and (skill <= 0.0 or p.get("apprentice_of") is not None):
                continue      # nobody grinds lenses without having learned the method; apprentices go to lessons
            like = p.setdefault("liking", {}).get(c, SC.LIKING_START)
            terms = {"skill": round(skill, 4), "liking": round(like, 4)}
            u = SC.WORK_W_SKILL * skill + SC.WORK_W_LIKING * (like - SC.LIKING_START)
            if c == "gardening" and (m.belief("market_empty") or {}).get("value"):
                u += SC.NEED_FOOD_GARDEN
                terms["market_believed_empty"] = True
            if c == "lens_grinding":
                n = sum(1 for o in self.orders.values() if o["maker"] == p["id"] and not o.get("done"))
                u += SC.NEED_PER_ORDER * min(2, n)
                terms["open_orders"] = n
            if spec.get("goods"):
                held = self._held(p["id"], spec["goods"])
                u -= SC.GOODS_SATURATION * max(0, held - SC.GOODS_KEEP)
                terms["already_holding"] = held
                asked = sum(1 for q in p.get("requests", []) if q["kind"] == spec["goods"] and self.t - q["t"] < SC.REQUEST_MEMORY_MIN)
                if asked:                                    # SOC-ASK-01: people have asked me for these
                    u += SC.REQUEST_NEED * min(2, asked)
                    terms["asked_for"] = asked
            place = spec["place"] or p["home"]
            if not self.places.get(place, {}).get("indoor", False):          # BODY-THERM-01: outdoor work in cold or heat
                cold, hot = self.thermal(self.felt_temperature(place, exerting=True))
                u -= SC.W_COLD_OUT * cold + SC.W_HOT_OUT * hot
                if cold or hot:
                    terms["cold_or_heat"] = round(cold + hot, 4)
            opts.append((c, round(u, 6), terms))
        return opts

    def _choose_craft(self, p):
        opts = self._craft_options(p)
        i, rec = self.choose(p, "which work", opts)
        return opts[i][0], rec

    def _practised(self, p, craft, quality):
        """After a session of a craft: its skill grows a little, the person's liking for it moves toward how the
        session went, and the session counts toward the label others may come to use for them (SOC-WORK-01)."""
        m = p["mind"]
        s0 = m.skills.get(craft, 0.0)
        m.skills[craft] = round(s0 + SC.SKILL_PRACTICE_GAIN * (1 - s0), 5)
        company = any(q != p["id"] for q in self.at(p["place"]))
        sat = 0.5 * min(1.0, quality) + 0.3 * (1.0 if company else 0.0) + 0.2 * m.skills.get(craft, 0.0)
        like = p.setdefault("liking", {}).get(craft, SC.LIKING_START)
        p["liking"][craft] = round(like + SC.LIKING_RATE * (sat - like), 5)
        log = p.setdefault("work_log", {})
        log[craft] = round(log.get(craft, 0.0) + 1.0, 4)

    def _update_role_label(self, p):
        log = p.get("work_log") or {}
        for c in list(log):
            log[c] = round(log[c] * SC.WORK_LOG_DECAY, 4)
        if log:
            c = max(sorted(log), key=lambda k: log[k])
            if log[c] >= SC.ROLE_LABEL_MIN and SC.CRAFTS[c]["label"] != p["role"]:
                old, p["role"] = p["role"], SC.CRAFTS[c]["label"]
                self.add_event("role_label_changed", [p["id"]], {"from": old, "to": p["role"],
                                                                 "sessions_recently": {k: round(v, 1) for k, v in sorted(log.items())}})

    def _work_effects(self, p, a):
        craft = self._craft_of(a)
        spec = SC.CRAFTS[craft]
        quality = 0.7       # design: crafts without a modelled near task count as an ordinary session
        if spec.get("detail_m"):
            r = self._near_task(p, spec["detail_m"], spec.get("lenses", True))
            quality = round(r["p"], 3)
            a["data"]["near_task_quality"] = quality
            if quality < 0.6:
                p["near_struggles"] += 1
                eid = self.add_event("near_work_difficult", [p["id"]], {"quality": quality, "defocus_d": round(r.get("defocus_d", 0), 2),
                                                                       "lux": round(self.lux(p["place"]), 1)}, place=p["place"])
                p["mind"].remember(self.t, "struggled", {"task": "close work", "quality": quality}, "felt", 0.8, event_id=eid)
        if craft == "lens_grinding":
            # Teaching an apprentice in the workshop slows the maker's own orders (SKILL-LEARN-01).
            teaching = any(self.people[q]["place"] == "workshop" and (self.people[q]["act"] or {}).get("kind") == "apprentice"
                           for q in self._apprentices_of(p["id"]))
            self._advance_orders(p, quality * (SC.TEACHING_COST if teaching else 1.0))
        if spec.get("goods"):
            self._make_goods(p, craft, spec["goods"], quality)
        self._practised(p, craft, quality)

    def _make_goods(self, p, craft, kind, quality):
        skill = p["mind"].skills.get(craft, 0.0)
        prog = p.setdefault("goods_progress", {})
        prog[craft] = round(prog.get(craft, 0.0) + SC.GOODS_PROGRESS * (0.3 + 0.7 * skill) * quality * p["body"].hand_dexterity, 5)
        if prog[craft] >= 1.0:
            prog[craft] = round(prog[craft] - 1.0, 5)
            oid = self._new_object(kind, owner=p["id"], maker=p["id"], made_at=self.t,
                                   quality=round(skill * quality, 3), craft=craft)
            self.add_event("made_item", [p["id"]], {"object": oid, "kind": kind, "quality": self.objects[oid]["quality"]},
                           place=p["place"])

    # ------------------------------------------------------------------ learning a craft (SKILL-LEARN-01)
    def _learn_interest(self, sp, maker):
        """How much the speaker wants to ask this maker to teach lens making; None when it does not arise."""
        believed = (sp["mind"].belief(f"role:{maker['id']}") or {}).get("value") == "lens maker" or \
            sp["mind"].r(maker["id"])["trust_skill"].get("lens_grinding", 0.0) >= SC.ORDER_SKILL_MIN
        if not believed or maker["mind"].skills.get("lens_grinding", 0.0) < SC.ORDER_SKILL_MIN:
            return None
        if sp.get("apprentice_of") is not None or \
                sp["mind"].skills.get("lens_grinding", 0.0) >= SC.ORDER_SKILL_MIN:
            return None
        lo, hi = SC.ASK_TO_LEARN_AGE
        if not lo <= sp["body"].age_years <= hi:
            return None
        last = sp.get("asked_to_learn", {}).get(str(maker["id"]))
        if last is not None and self.t - last < SC.ASK_TO_LEARN_COOLDOWN_MIN:
            return None
        kin = 0.25 if (sp["mind"].belief(f"kin:{maker['id']}") or {}).get("value") else 0.0
        return round(0.05 + 0.35 * sp["mind"].r(maker["id"])["affection"] + 0.25 * sp["traits"]["conscientiousness"] + kin, 4)

    # ------------------------------------------------------------------ sharing food (SOC-SHARE-01)
    def _food_wanted(self, sp, li):
        """Utility of asking li for food, or None. Asked only from another household, when the asker's own store is
        low and they believe no food is to be had at the market or are already going hungry."""
        if li["household"] == sp["household"] or not li["alive"]:
            return None
        if self.households[sp["household"]]["food_kcal"] >= SC.ASK_FOOD_BELOW_KCAL:
            return None
        m = sp["mind"]
        if not ((m.belief("market_empty") or {}).get("value") or (m.belief("self:going_hungry") or {}).get("value")):
            return None
        last = sp.get("asked_food", {}).get(str(li["id"]))
        if last is not None and self.t - last < SC.ASK_FOOD_COOLDOWN_MIN:
            return None
        if any(g["kind"] == "give_food" and g["for"] == sp["id"] for g in li["mind"].goals):
            return None
        kin = 0.3 if (m.belief(f"kin:{li['id']}") or {}).get("value") else 0.0
        return 0.3 + 1.2 * sp["felt"].get("weak_from_hunger", 0.0) + 0.3 * m.r(li["id"])["affection"] + kin \
            - 0.4 * sp["traits"]["independence"]

    def _food_request(self, asker, giver, eid):
        """The giver decides from their own household's store (which they know) and how they feel about the asker."""
        asker.setdefault("asked_food", {})[str(giver["id"])] = self.t
        stock = self.households[giver["household"]]["food_kcal"]
        spare = round(min(SC.SHARE_MAX_KCAL, SC.SHARE_FRACTION * stock)) if stock >= SC.SHARE_MIN_STOCK_KCAL else 0
        rg = giver["mind"].r(asker["id"])
        kin = 0.4 if (giver["mind"].belief(f"kin:{asker['id']}") or {}).get("value") else 0.0
        own_weak = giver["felt"].get("weak_from_hunger", 0.0)
        decline = ("decline_food", 0.45 + own_weak + 0.5 * max(0.0, 1.0 - stock / 8000.0),
                   {"store_kcal": round(stock), "own_weak_from_hunger": own_weak, "nothing_to_spare": spare == 0})
        if spare > 0:
            opts = [("share_food", 0.2 + rg["affection"] + kin + 0.4 * rg["gratitude"] + 0.2 * giver["traits"]["agreeableness"],
                     {"affection": round(rg["affection"], 3), "kin": bool(kin), "gratitude": round(rg["gratitude"], 3),
                      "spare_kcal": spare}), decline]
        else:
            opts = [decline]
        i, rec = self.choose(giver, f"{self.called(giver, asker)} asks for food", opts)
        answer = opts[i][0]
        reid = self.add_event("food_request_answer", [giver["id"], asker["id"]],
                              {"answer": answer, "kcal": spare if answer == "share_food" else 0, "decision": rec}, [cause(eid)])
        if answer == "share_food":
            giver["mind"].goals.append({"kind": "give_food", "for": asker["id"], "kcal": spare, "since": self.t, "cause": reid})
            giver["mind"].adjust(self.t, asker["id"], "commitment", 0.05, reid, "promised food")
            asker["mind"].believe(self.t, f"promise:{giver['id']}:food", True, 0.8, "told", [reid])
        else:
            asker["mind"].remember(self.t, "declined", {"who": giver["id"], "asked": "for food"}, "told", 0.9,
                                   salience=0.4, event_id=reid, about=[giver["id"]])

    def _food_delivered(self, p, d):
        """SOC-SHARE-01: the food arrives (or the giver's store had run out, and the promise is not kept)."""
        fp, kcal = d["for_person"], float(d["kcal"])
        q = self.people[fp]
        p["mind"].goals = [g for g in p["mind"].goals if not (g["kind"] == "give_food" and g["for"] == fp)]
        if kcal <= 0.0:
            eid = self.add_event("food_gift_failed", [p["id"], fp], {"reason": "their own store ran out"}, place=p["place"])
            q["mind"].record_promise(self.t, p["id"], False, eid, "had no food left to bring")
            return
        self.households[d["for_household"]]["food_kcal"] += kcal
        eid = self.add_event("food_given", [p["id"], fp], {"kcal": round(kcal)}, place=p["place"])
        q["mind"].adjust(self.t, p["id"], "gratitude", 0.15, eid, "brought food")
        q["mind"].adjust(self.t, p["id"], "dependence", 0.05, eid, "relied on them")
        q["mind"].record_promise(self.t, p["id"], True, eid, "kept promise")
        q["mind"].remember(self.t, "helped_by", {"who": p["id"], "task": "food"}, "observed", 0.9, salience=0.4,
                           event_id=eid, about=[p["id"]])

    # ------------------------------------------------------------------ pots and asking for things (SOC-ASK-01)
    def _household_pots(self, hh_id) -> int:
        members = set(self.households[hh_id]["members"])
        return sum(1 for o in self.objects.values() if o["kind"] == "pot" and o["condition"] == "intact" and o.get("owner") in members)

    def _spoil_food(self):
        """SOC-ASK-01: food kept at home spoils unless pots protect it. Members see it spoil and want a pot; once
        nothing spoils they no longer do."""
        for hid in sorted(self.households):
            hh = self.households[hid]
            pots = self._household_pots(hid)
            unprotected = max(0.0, hh["food_kcal"] - SC.POT_PROTECT_KCAL * pots)
            loss = round(SC.SPOIL_RATE_PER_DAY * unprotected, 1)
            hh["food_kcal"] = round(hh["food_kcal"] - loss, 1)
            want = loss >= SC.SPOIL_NOTICE_KCAL
            eid = None
            if want:
                eid = self.add_event("food_spoiled", sorted(hh["members"]), {"kcal": loss, "pots": pots}, place=hh["home"])
            for pid in sorted(hh["members"]):
                m = self.people[pid]["mind"]
                had = (m.belief("want:pot") or {}).get("value")
                if want and not had:
                    m.believe(self.t, "want:pot", True, 0.8, "observed", [eid], note="food spoiled for want of pots")
                elif not want and had:
                    m.believe(self.t, "want:pot", False, 0.8, "observed", note="food keeps")

    def _item_wanted(self, sp, li):
        """Utility of asking li for a pot, or None: only when the speaker wants one, believes li is a potter, has
        not asked li in the last week, and li has not already promised them something."""
        m = sp["mind"]
        if li["household"] == sp["household"] or not (m.belief("want:pot") or {}).get("value"):
            return None
        if (m.belief(f"role:{li['id']}") or {}).get("value") != SC.CRAFTS["pottery"]["label"]:
            return None
        last = sp.get("asked_item", {}).get(str(li["id"]))
        if last is not None and self.t - last < SC.ASK_ITEM_COOLDOWN_MIN:
            return None
        if any(g["kind"] == "give_item" and g["for"] == sp["id"] for g in li["mind"].goals):
            return None
        return round(SC.ASK_ITEM_BASE + SC.ASK_ITEM_W_AFFECTION * m.r(li["id"])["affection"]
                     - SC.ASK_ITEM_W_INDEPENDENCE * sp["traits"]["independence"], 6)

    def _item_request(self, asker, holder, eid):
        """SOC-ASK-01: the person asked decides whether to give a pot of theirs, with the terms recorded. Keeping
        one for their own household's food weighs against it. With none to give, they remember the request, and
        it makes pottery more worth their while (see _craft_options)."""
        asker.setdefault("asked_item", {})[str(holder["id"])] = self.t
        promised = {g["object"] for g in holder["mind"].goals if g["kind"] == "give_item"}
        pots = sorted((o for o in self.objects.values() if o["kind"] == "pot" and o["condition"] == "intact"
                       and o.get("owner") == holder["id"] and o["id"] not in promised),
                      key=lambda o: (o.get("made_at", 0), o["id"]))
        own_need = bool((holder["mind"].belief("want:pot") or {}).get("value"))
        r = holder["mind"].r(asker["id"])
        decline = ("decline_request", SC.REFUSE_ASKED_BASE + SC.REFUSE_ASKED_W_RESENTMENT * r["resentment"]
                   + (SC.REFUSE_ASKED_OWN_NEED if own_need else 0.0),
                   {"resentment": round(r["resentment"], 3), "own_household_needs_pots": own_need, "pots_to_give": len(pots)})
        opts = [decline]
        if pots:
            opts.insert(0, ("give_pot", SC.GIVE_ASKED_BASE + SC.GIVE_ASKED_W_AFFECTION * r["affection"]
                            + SC.GIVE_ASKED_W_GRATITUDE * r["gratitude"] + SC.GIVE_ASKED_W_AGREEABLENESS * holder["traits"]["agreeableness"],
                            {"affection": round(r["affection"], 3), "gratitude": round(r["gratitude"], 3)}))
        i, rec = self.choose(holder, f"{self.called(holder, asker)} asks me for a pot", opts)
        answer = opts[i][0]
        oid = pots[-1]["id"] if answer == "give_pot" else None
        reid = self.add_event("item_request_answer", [holder["id"], asker["id"]],
                              {"kind": "pot", "answer": answer, "object": oid, "decision": rec}, [cause(eid)])
        if answer == "give_pot":
            holder["mind"].goals.append({"kind": "give_item", "for": asker["id"], "object": oid, "since": self.t,
                                         "cause": reid, "asked": True})
            holder["mind"].adjust(self.t, asker["id"], "commitment", 0.05, reid, "promised a pot")
            asker["mind"].believe(self.t, f"promise:{holder['id']}:gift", True, 0.8, "told", [reid])
            return
        if not pots:
            reqs = holder.setdefault("requests", [])
            reqs.append({"kind": "pot", "by": asker["id"], "t": self.t})
            del reqs[:-10]
        asker["mind"].remember(self.t, "declined", {"who": holder["id"], "asked": "for a pot"}, "told", 0.9,
                               salience=0.4, event_id=reid, about=[holder["id"]])

    # ------------------------------------------------------------------ gifts (SOC-GIFT-01)
    def _spare_item(self, p):
        """The item p would part with: of a kind they hold more than one of, the one most recently made."""
        held = [o for o in self.objects.values() if o.get("owner") == p["id"] and o["condition"] == "intact"
                and o["kind"] != "glasses"]
        promised = {g["object"] for g in p["mind"].goals if g["kind"] == "give_item"}
        by_kind = collections.Counter(o["kind"] for o in held)
        spare = [o for o in held if by_kind[o["kind"]] > 1 and o["id"] not in promised]
        return max(spare, key=lambda o: (o.get("made_at", 0), o["id"])) if spare else None

    def _gift_offer(self, sp, li):
        """Utility of offering li a spare item, and the item; None when nothing arises."""
        if li["household"] == sp["household"] or any(g["kind"] == "give_item" and g["for"] == li["id"] for g in sp["mind"].goals):
            return None
        o = self._spare_item(sp)
        if o is None or (sp["mind"].belief(f"gave:{li['id']}:{o['kind']}") or {}).get("value"):
            return None
        r = sp["mind"].r(li["id"])
        u = SC.GIFT_BASE + SC.GIFT_W_AFFECTION * r["affection"] + SC.GIFT_W_GRATITUDE * r["gratitude"] + \
            SC.GIFT_W_AGREEABLENESS * sp["traits"]["agreeableness"]
        return round(u, 6), o["id"]

    def _gift_answer(self, giver, rec_p, content, eid):
        """The person offered a gift decides whether to accept it; the choice and its terms are recorded."""
        o = self.objects[content["object"]]
        r = rec_p["mind"].r(giver["id"])
        holding = self._held(rec_p["id"], o["kind"])
        opts = [("accept_gift", SC.ACCEPT_BASE + SC.ACCEPT_W_AFFECTION * r["affection"],
                 {"affection": round(r["affection"], 3), "kind": o["kind"]}),
                ("decline_gift", SC.DECLINE_BASE + SC.DECLINE_W_RESENTMENT * r["resentment"]
                 + SC.DECLINE_W_HOLDING * max(0, holding - SC.GOODS_KEEP),
                 {"resentment": round(r["resentment"], 3), "already_holding": holding})]
        i, rec = self.choose(rec_p, f"{self.called(rec_p, giver)} offers me a {o['kind']}", opts)
        reid = self.add_event("gift_answer", [rec_p["id"], giver["id"]], {"answer": opts[i][0], "object": o["id"],
                                                                         "kind": o["kind"], "decision": rec}, [cause(eid)])
        giver["mind"].believe(self.t, f"gave:{rec_p['id']}:{o['kind']}", True, 0.9, "told", [reid])
        if opts[i][0] == "accept_gift":
            giver["mind"].goals.append({"kind": "give_item", "for": rec_p["id"], "object": o["id"], "since": self.t, "cause": reid})
            giver["mind"].adjust(self.t, rec_p["id"], "commitment", 0.05, reid, "promised a gift")
            rec_p["mind"].believe(self.t, f"promise:{giver['id']}:gift", True, 0.8, "told", [reid])
        else:
            giver["mind"].remember(self.t, "declined", {"who": rec_p["id"], "offered": o["kind"]}, "told", 0.9,
                                   salience=0.3, event_id=reid, about=[rec_p["id"]])

    def _gift_delivered(self, p, d):
        fp, oid = d["for_person"], d["object"]
        q = self.people[fp]
        p["mind"].goals = [g for g in p["mind"].goals if not (g["kind"] == "give_item" and g["for"] == fp)]
        if oid is None:
            eid = self.add_event("gift_failed", [p["id"], fp], {"reason": "the item was no longer theirs"}, place=p["place"])
            q["mind"].record_promise(self.t, p["id"], False, eid, "did not bring the promised gift")
            return
        o = self.objects[oid]
        o["owner"] = fp
        o["history"].append({"t": self.t, "from": p["id"], "to": fp, "how": "gift"})
        eid = self.add_event("gift_given", [p["id"], fp], {"object": oid, "kind": o["kind"]}, place=p["place"])
        q["mind"].adjust(self.t, p["id"], "gratitude", SC.GIFT_GRATITUDE, eid, f"gave me a {o['kind']}")
        q["mind"].adjust(self.t, p["id"], "affection", SC.GIFT_AFFECTION, eid, "gave me a gift", saturating=True)
        q["mind"].record_promise(self.t, p["id"], True, eid, "kept promise")
        q["mind"].remember(self.t, "given", {"who": p["id"], "what": o["kind"]}, "observed", 0.9, salience=0.4,
                           event_id=eid, about=[p["id"]])

    def _apprentice_request(self, learner, maker, eid):
        """The maker decides whether to teach; the choice and its terms are recorded for the observer."""
        learner.setdefault("asked_to_learn", {})[str(maker["id"])] = self.t
        rm = maker["mind"].r(learner["id"])
        already = self._apprentices_of(maker["id"])
        open_orders = sum(1 for o in self.orders.values() if o["maker"] == maker["id"] and not o.get("done"))
        kin = 0.3 if (maker["mind"].belief(f"kin:{learner['id']}") or {}).get("value") else 0.0
        opts = [("take_apprentice", 0.2 + rm["affection"] + kin + 0.2 * maker["traits"]["agreeableness"] + 0.15 * min(2, open_orders)
                 - 0.5 * maker["felt"]["fatigue"], {"affection": round(rm["affection"], 3), "kin": bool(kin), "open_orders": open_orders}),
                ("decline_apprentice", 0.45 + (1.5 if already else 0.0), {"already_teaching": already})]
        i, rec = self.choose(maker, f"{self.called(maker, learner)} asks to learn lens making", opts)
        reid = self.add_event("apprentice_answer", [maker["id"], learner["id"]],
                              {"answer": opts[i][0], "craft": "lens_grinding", "decision": rec}, [cause(eid)])
        if opts[i][0] == "take_apprentice":
            learner["apprentice_of"] = maker["id"]
            learner["mind"].skills.setdefault("lens_grinding", 0.0)
            learner["mind"].believe(self.t, f"apprentice_of:{maker['id']}", "lens_grinding", 0.95, "told", [reid])
            maker["mind"].believe(self.t, f"teaching:{learner['id']}", "lens_grinding", 0.95, "told", [reid])
            maker["mind"].adjust(self.t, learner["id"], "commitment", 0.1, reid, "agreed to teach them")
            learner["mind"].adjust(self.t, maker["id"], "gratitude", 0.1, reid, "agreed to teach me")
        else:
            learner["mind"].remember(self.t, "declined", {"who": maker["id"], "asked": "to learn lens making"}, "told", 0.9,
                                     salience=0.4, event_id=reid, about=[maker["id"]])

    def _lesson(self, p, a):
        """A taught session, or practice alone once the method is known; nothing is learned without either."""
        m, craft, t_id = p["mind"], a["data"]["craft"], a["data"]["teacher"]
        teacher = self.people[t_id]
        s0 = m.skills.get(craft, 0.0)
        # Design simplification: the teacher counts as present if working in the workshop when the session ends.
        present = teacher["alive"] and teacher["place"] == "workshop" and (teacher["act"] or {}).get("kind") == "work"
        method = f"{craft}_method"
        if present:
            tskill = teacher["mind"].skills.get("teaching", SC.TEACHING_DEFAULT)
            rate = SC.LEARN_RATE_TAUGHT * tskill / 0.5
            m.knowledge.setdefault(method, {"how": "taught", "by": t_id, "since": self.t})
            teacher["mind"].skills["teaching"] = round(tskill + SC.TEACHING_GAIN * (1 - tskill), 5)
            kind = "lesson"
        elif method in m.knowledge:
            rate, kind = SC.LEARN_RATE_PRACTICE, "practised_alone"
        else:
            rate, kind = 0.0, "could_not_practise"
        s1 = round(s0 + rate * (1 - s0), 5)
        m.skills[craft] = s1
        eid = self.add_event(kind, [p["id"]] + ([t_id] if present else []),
                             {"craft": craft, "skill_before": s0, "skill_after": s1, "teacher_present": present}, place="workshop")
        if kind == "could_not_practise":
            m.remember(self.t, "struggled", {"task": "practise " + craft, "why": "no teacher and the method not yet learned"},
                       "felt", 0.8, event_id=eid, about=[t_id])
        if s0 < SC.ORDER_SKILL_MIN <= s1:
            mid = self.add_event("skill_milestone", [p["id"], t_id], {"craft": craft, "skill": s1, "can_take_orders": True}, [cause(eid)])
            m.remember(self.t, "learned", {"craft": craft, "skill": s1}, "felt", 0.9, salience=0.6, event_id=mid)
            # The teacher and the learner's household now trust the learner's skill.
            for q in [t_id] + [q for q in sorted(self.people) if self.people[q]["household"] == p["household"] and q != p["id"]]:
                self.people[q]["mind"].r(p["id"])["trust_skill"][craft] = s1
        if s1 >= SC.ORDER_SKILL_MIN and craft == "lens_grinding":
            self._advance_orders(p, round(self._near_task(p, 0.0004)["p"], 3))

    def _lens_request(self, sp, maker, eid):
        rm = maker["mind"].r(sp["id"])
        opts = [("accept_order", 0.4 + rm["affection"] + 0.2 * maker["traits"]["agreeableness"], {"blanks": self.workshop_blanks}),
                ("decline_order", 0.3 + (1.0 if self.workshop_blanks <= 0 else 0.0), {})]
        i, rec = self.choose(maker, f"{self.called(maker, sp)} asks for lenses", opts)
        reid = self.add_event("lens_order_answer", [maker["id"], sp["id"]], {"answer": opts[i][0], "decision": rec,
                                                                              "blanks_available": self.workshop_blanks}, [cause(eid)])
        if opts[i][0] == "accept_order":
            self.counters["order"] += 1
            oid = f"order-{self.counters['order']}"
            # The maker estimates the power by trial lenses; error shrinks with skill (DESIGN).
            skill = maker["mind"].skills.get("lens_grinding", 0.5)
            true_need = [-(e.refraction_d) + (2.5 - 0.06 * max(0, 45 - min(45, sp["body"].age_years)) if sp["body"].age_years > 40 else 0) for e in sp["body"].eyes]
            err = self._draw(f"dec{maker['id']}", lambda s: s.gauss(0, 0.5 * (1 - skill)))
            self.orders[oid] = {"id": oid, "for": sp["id"], "maker": maker["id"], "progress": 0.0, "since": self.t,
                                "powers": [round(x / 0.25) * 0.25 for x in true_need], "fit_error": round(err, 3), "cause": reid}
            sp["mind"].believe(self.t, f"promise:{maker['id']}:lenses", True, 0.8, "told", [reid])

    def _advance_orders(self, maker, quality):
        for oid in sorted(self.orders):
            o = self.orders[oid]
            if o["maker"] != maker["id"] or o.get("done"):
                continue
            if self.workshop_blanks <= 0:
                continue
            o["progress"] = round(o["progress"] + 0.2 * quality * maker["body"].hand_dexterity, 4)
            if o["progress"] >= 1.0:
                self.workshop_blanks -= 1
                o["done"] = True
                gid = self._new_object("glasses", owner=o["for"], maker=maker["id"], made_at=self.t, powers=o["powers"],
                                       scratch=0.0, fit_error=o["fit_error"], material="ground glass in a wooden frame")
                q = self.people[o["for"]]
                q["glasses"] = gid
                q["glasses_worn"] = True
                q["near_struggles"] = 0
                eid = self.add_event("glasses_made", [maker["id"], o["for"]], {"object": gid, "powers": o["powers"],
                                                                                "fit_error_d": o["fit_error"]}, [cause(o["cause"])])
                q["mind"].adjust(self.t, maker["id"], "gratitude", 0.2, eid, "made glasses for me")
                q["mind"].r(maker["id"])["trust_skill"]["lens_grinding"] = 0.8
            break

    # ------------------------------------------------------------------ gatherings
    def h_gathering_start(self, _):
        self.gathering = {"start": self.t, "end": self.t + 45, "speaker": 3, "seats": {}, "front_capacity": 4,
                          "attendees": []}
        self.lamps["hall"] = S.HALL_LAMP_LUX
        self.add_event("gathering_started", [], {"place": "hall"}, place="hall")
        for k in range(1, 9):
            self.sched.schedule(self.t + 5 * k, PRIO_SOCIAL, "gathering_turn", {})
        self.sched.schedule(self.t + 46, PRIO_SOCIAL, "gathering_end", {})
        self._schedule_gathering(self.t + 1)

    def _take_seat(self, p):
        g = self.gathering
        if not g or p["id"] in g["seats"]:
            return
        front_taken = sum(1 for v in g["seats"].values() if v == "front")
        want_front = p["mind"].prefs.get("seat_front", 0.5) > 0.55
        seat = "front" if want_front and front_taken < g["front_capacity"] else "back"
        g["seats"][str(p["id"])] = seat
        p["pos"] = [0.0, -2.0 if seat == "front" else 4.0]
        g["attendees"].append(p["id"])
        self.add_event("took_seat", [p["id"]], {"seat": seat, "pref_front": p["mind"].prefs.get("seat_front")}, place="hall")

    def h_gathering_turn(self, _):
        g = self.gathering
        if not g:
            return
        spk = self.people[g["speaker"]]
        if spk["place"] != "hall":
            return
        for pid in self.at("hall"):
            if pid == spk["id"]:
                continue
            p = self.people[pid]
            if p["body"].asleep:
                continue
            self._take_seat(p)
            seat = g["seats"].get(str(pid), "back")
            d = 2.5 if seat == "front" else 7.5
            h = speech_task(p["body"].ears, effort="raised", dist_m=d, noise_db=self.noise("hall"), familiarity=0.8)
            follow = self._draw(f"perc{pid}", lambda s: s.chance(h["p_intelligible"]))
            st = p.setdefault("story_follow", [])
            st.append(1 if follow else 0)

    def h_gathering_end(self, _):
        g = self.gathering
        if not g:
            return
        for pid in sorted(g["attendees"]):
            p = self.people[pid]
            f = p.pop("story_follow", [])
            frac = sum(f) / len(f) if f else None
            seat = g["seats"].get(str(pid))
            eid = self.add_event("followed_story", [pid], {"fraction": frac, "seat": seat}, place="hall")
            if frac is not None:
                p["mind"].remember(self.t, "gathering", {"followed": round(frac, 2), "seat": seat}, "heard", 0.8, event_id=eid)
                if frac < 0.6 and seat == "back":
                    p["mind"].prefs["seat_front"] = round(min(1.0, p["mind"].prefs.get("seat_front", 0.5) + 0.2), 3)
                    self.add_event("preference_changed", [pid], {"pref": "sit near the front", "now": p["mind"].prefs["seat_front"],
                                                                 "because": "could not follow from the back"}, [cause(eid)])
        self.lamps.pop("hall", None)
        self.gathering = None
        self.add_event("gathering_ended", [], {"attendees": sorted(g["attendees"])}, place="hall")

    # ------------------------------------------------------------------ decisions
    def h_decide(self, pl):
        p = self.people[pl["p"]]
        if p["act"] is not None or not p["alive"]:
            return
        self.decide(p)

    def decide(self, p):
        b = p["body"]
        hh = self.households[p["household"]]
        hour = (self.t % 1440) / 60.0
        unwell = p["felt"]["unwell"]
        pain = p["felt"]["pain"]
        fat = p["felt"]["fatigue"]
        tr = p["traits"]
        opts = []
        infeasible = {}
        night = hour >= 21.5 or hour < 6.0
        s_minus_c = b.sleep_s - circadian_c(self.t)
        opts.append(("sleep", 3.0 * (s_minus_c - 0.45) + (1.2 if night else -0.8) + unwell, {"sleep_pressure": round(b.sleep_s, 3), "night": night}))
        if b.energy_kcal > 450 and hh["food_kcal"] > 0:
            opts.append(("eat", b.energy_kcal / 700.0, {"hunger_kcal": round(b.energy_kcal)}))
        if b.water_l > 0.5 and hh["water_l"] > 0.3:
            opts.append(("drink", b.water_l * 1.2, {"thirst_l": round(b.water_l, 2)}))
        if hh["water_l"] < 10 and not night:
            src = "river" if (p["mind"].belief("well_low") or {}).get("value") else "well"
            route = self.plan(p, src)
            if route is None and src == "river":
                route, src = self.plan(p, "well"), "well"
            if route is None:
                infeasible["fetch_water"] = "no route the person can use"
            else:
                effort = (route["effort"] * 2 + route["steps"] * 0.05) / 40.0
                cold_w = self.thermal(self.felt_temperature(src, exerting=True))[0]       # BODY-THERM-01
                u = (10 - hh["water_l"]) / 10 * 1.3 + 0.5 * p["mind"].skills.get("water_carrying", 0.0) - effort * (1 + 2 * unwell) - 0.6 * unwell \
                    - SC.W_COLD_FETCH * cold_w
                opts.append(("fetch_water", u, {"jar_l": round(hh["water_l"], 1), "felt_effort": round(effort, 3), "source": src,
                                                "unwell": unwell, **({"cold_outside": cold_w} if cold_w else {})}))
        for g in list(p["mind"].goals):
            if g["kind"] == "help_water" and not night:
                opts.append(("help_water", 0.8 + p["mind"].r(g["for"])["commitment"], {"for": g["for"]}))
                break
        for g in p["mind"].goals:
            if g["kind"] == "give_item" and not night:
                opts.append(("give_item", 0.8 + p["mind"].r(g["for"])["commitment"], {"for": g["for"], "object": g["object"]}))
                break
        for g in p["mind"].goals:
            if g["kind"] == "give_food" and not night:
                opts.append(("give_food", 0.8 + p["mind"].r(g["for"])["commitment"], {"for": g["for"], "kcal": g["kcal"]}))
                break
        if hh["food_kcal"] < 4000 and 8 <= hour < 18:
            weak = p["felt"].get("weak_from_hunger", 0.0)
            # Believing the market was empty a short while ago discourages another trip (design: 6 h).
            seen_empty = p["mind"].belief("market_empty") or {}
            empty_recent = bool(seen_empty.get("value")) and self.t - seen_empty["t"] < 6 * 60
            opts.append(("collect_food", (4000 - hh["food_kcal"]) / 4000 + 0.2 - unwell + 1.5 * weak
                         - (2.5 if empty_recent else 0.0),
                         {"store_kcal": round(hh["food_kcal"]), "weak_from_hunger": weak,
                          "market_seen_empty_recently": empty_recent}))
        workday = (self.t // 1440) % 7 != 0
        if workday and 8 <= hour < 16:
            # Rules: SOC-WORK-01. Whether to work now; which craft is a second, recorded choice (_choose_craft).
            low = max(0.0, -p["mind"].mood["valence"])          # MIND-MOOD-01
            opts.append(("work", 0.3 + 0.6 * tr["conscientiousness"] - 1.2 * unwell - 0.5 * fat - 0.05 * pain - SC.W_LOW_MOOD_WORK * low,
                         {"low_mood": round(low, 3)} if low else {}))
        if workday and 8 <= hour < 16 and p.get("apprentice_of") is not None:
            mk = p["apprentice_of"]
            opts.append(("learn_craft", 0.25 + 0.6 * tr["conscientiousness"] + 0.2 * p["mind"].r(mk)["affection"] - 1.2 * unwell - 0.5 * fat,
                         {"teacher": mk, "craft": "lens_grinding", "skill": round(p["mind"].skills.get("lens_grinding", 0.0), 4)}))
        if 9 <= hour < 19:
            lonely = p["mind"].mood["loneliness"]
            cold_out, hot_out = self.thermal(self.felt_temperature("square"))     # BODY-THERM-01: out of doors now
            opts.append(("market", 0.15 + 0.45 * tr["extraversion"] - unwell - 0.04 * pain + SC.W_LONELY_MARKET * lonely
                         - SC.W_COLD_OUT * cold_out - SC.W_HOT_OUT * hot_out,
                         {"loneliness": round(lonely, 3), **({"cold_outside": cold_out} if cold_out else {}),
                          **({"heat_outside": hot_out} if hot_out else {})}))
            best_f, best_u = None, -9
            for k in sorted(p["mind"].rel, key=int):
                r = p["mind"].rel[k]
                f = int(k)
                if r["affection"] < 0.45 or self.people[f]["household"] == p["household"]:
                    continue
                last = p["last_seen"].get(k, self.t - 3 * 1440)
                missing = min(3.0, (self.t - last) / 1440.0)
                ill = 0.5 if "unwell" in str((p["mind"].belief(f"health:{f}") or {}).get("value", "")) or \
                    (p["mind"].belief(f"health:{f}") or {}).get("value") == "coughing" else 0.0
                u = 0.2 * missing + r["affection"] * 0.4 + ill - unwell - 0.25 + SC.W_LONELY_VISIT * lonely
                if u > best_u:
                    best_f, best_u = f, u
            if best_f is not None:
                opts.append(("visit_friend", best_u, {"friend": best_f, "loneliness": round(lonely, 3)}))
        day = self.t // 1440
        # The gathering is a village custom; newcomers have none to go to (SCEN-NEW-01).
        if not self.newcomers and day % SC.GATHERING_EVERY_DAYS == 0 and 17.2 <= hour < 18.3 and not self.gathering_attended(p):
            route = self.plan(p, "hall")
            if route is None:
                infeasible["attend_gathering"] = "no usable route to the hall (as the person believes)"
            else:
                u = 0.5 + 0.4 * p["mind"].r(3)["affection"] + 0.2 * tr["extraversion"] - route["effort"] / 60 - unwell - 0.08 * pain
                opts.append(("attend_gathering", u, {"route_effort": round(route["effort"], 2), "steps": route["steps"]}))
        low = max(0.0, -p["mind"].mood["valence"])
        opts.append(("rest", 0.1 + 1.2 * fat + 1.5 * unwell + 0.06 * pain + SC.W_LOW_MOOD_REST * low,
                     {"fatigue": fat, "unwell": unwell, "pain": pain, **({"low_mood": round(low, 3)} if low else {})}))
        opts.append(("idle", 0.15, {}))
        if infeasible:
            opts_note = {"infeasible": infeasible}
        else:
            opts_note = {}
        i, rec = self.choose(p, "next activity", opts, opts_note)
        choice = opts[i][0]
        self._enact(p, choice, opts[i][2], rec)

    def gathering_attended(self, p):
        return self.gathering is not None and p["id"] in self.gathering["attendees"]

    def _enact(self, p, choice, terms, rec):
        home = p["home"]
        if choice == "sleep":
            self.start_activity(p, "sleep", home, 30 if (self.t % 1440) / 60 < 21 else 60, decision=rec)
        elif choice == "eat":
            self.start_activity(p, "eat", home, 20, decision=rec)
        elif choice == "drink":
            self.start_activity(p, "drink", home, 3, decision=rec)
        elif choice == "fetch_water":
            self.start_activity(p, "draw_water", terms["source"], 10, {"source": terms["source"]}, decision=rec)
        elif choice == "help_water":
            g = next(g for g in p["mind"].goals if g["kind"] == "help_water")
            q = self.people[g["for"]]
            src = "well"
            self.start_activity(p, "draw_water", src, 10, {"source": src, "for_household": q["household"], "for_person": q["id"]},
                                decision=rec)
        elif choice == "collect_food":
            self.start_activity(p, "collect_food", "square", 15, decision=rec)
        elif choice == "give_food":
            q = self.people[terms["for"]]
            self.start_activity(p, "fetch_food_for", home, 5, {"for_person": q["id"], "for_household": q["household"],
                                                               "kcal": terms["kcal"]}, decision=rec)
        elif choice == "work":
            craft, rec2 = self._choose_craft(p)
            if craft == "gardening":
                self.start_activity(p, "harvest", "garden", 120, {"craft": craft}, decision=rec2)
            else:
                place = SC.CRAFTS[craft]["place"] or home
                self.start_activity(p, "work", place, 90, {"craft": craft}, decision=rec2)
        elif choice == "give_item":
            q = self.people[terms["for"]]
            self.start_activity(p, "fetch_gift", home, 5, {"for_person": q["id"], "for_household": q["household"],
                                                           "object": terms["object"]}, decision=rec)
        elif choice == "learn_craft":
            self.start_activity(p, "apprentice", "workshop", 90, {"teacher": terms["teacher"], "craft": terms["craft"]}, decision=rec)
        elif choice == "market":
            self.start_activity(p, "market", "square", self._draw(f"dec{p['id']}", lambda s: s.randint(20, 60)), decision=rec)
        elif choice == "visit_friend":
            f = self.people[terms["friend"]]
            self.start_activity(p, "visit", f["home"], 40, {"friend": f["id"]}, decision=rec)
        elif choice == "attend_gathering":
            self.start_activity(p, "attend_gathering", "hall", 50, decision=rec)
        elif choice == "rest":
            self.start_activity(p, "rest", home if p["felt"]["unwell"] > 0.3 else p["place"], 45, decision=rec)
        else:
            self.start_activity(p, "idle", p["place"], 20, decision=rec)

    # ------------------------------------------------------------------ interventions (branch only)
    def apply_intervention(self, iv: dict) -> int:
        """Change a world condition. Only allowed through a named branch (engine.py)."""
        kind = iv["kind"]
        if kind == "set_edge":
            e = self.edges[iv["edge"]]
            for k in ("open", "steps"):
                if k in iv:
                    e[k] = iv[k]
        elif kind == "infect":
            return self.infect(iv["person"], source="CONTROLLED intervention")
        elif kind == "give_glasses_off":
            self.people[iv["person"]]["glasses_worn"] = False
        else:
            raise ValueError(f"unknown intervention {kind}")
        return self.add_event("intervention", [], {"visibility": "engine", **iv})

    # ------------------------------------------------------------------ persistence
    def to_dict(self) -> dict:
        """The world's state for saving. The result shares objects with the live world: to make an independent copy
        in memory, round-trip it through JSON (as saving and loading do) before World.from_dict."""
        people = {}
        for pid, p in self.people.items():
            d = dict(p)
            d["body"] = p["body"].to_dict()
            d["mind"] = p["mind"].to_dict()
            people[str(pid)] = d
        return {"schema_version": SCHEMA_VERSION, "seed": self.seed, "cfg": self.cfg, "t": self.t,
                "star": self.star.to_dict(), "places": self.places, "edges": self.edges, "env": self.env,
                "log": self.log.to_dict(), "sched": self.sched.to_dict(), "streams": self.streams,
                "people": people, "objects": self.objects, "figures": self.figures, "expectations": self.expectations,
                "convs": self.convs, "greeted": self.greeted, "lamps": self.lamps, "households": self.households,
                "market_food_kcal": self.market_food_kcal, "counters": self.counters, "orders": self.orders,
                "gathering": self.gathering, "sign": self.sign, "manifest": self.manifest,
                "workshop_blanks": self.workshop_blanks}

    @classmethod
    def from_dict(cls, d: dict) -> "World":
        w = cls.__new__(cls)
        w.cfg, w.seed, w.t = d["cfg"], d["seed"], d["t"]
        w.star = sky.StarSystem(**d["star"])
        w.places, w.edges, w.env = d["places"], d["edges"], d["env"]
        w.log = EventLog.from_dict(d["log"])
        w.sched = Scheduler.from_dict(d["sched"])
        w.streams = d["streams"]
        w.people = {}
        for k, p in d["people"].items():
            p = dict(p)
            p["body"] = Body.from_dict(p["body"])
            p["mind"] = Mind.from_dict(p["mind"])
            w.people[int(k)] = p
        for k in ("objects", "figures", "expectations", "convs", "greeted", "lamps", "households", "market_food_kcal",
                  "counters", "orders", "gathering", "sign", "manifest", "workshop_blanks"):
            setattr(w, k, d[k])
        w.newcomers = w.cfg.get("scenario") == SC.NEWCOMERS_ID
        return w


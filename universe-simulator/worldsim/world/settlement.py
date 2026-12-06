"""Settlement: places, paths, weather, light, water and food (rules ENV-*, ROUTE-*).

ENV-WEATHER-01  Daily precipitation occurrence as a first-order two-state
                Markov chain with seasonally varying transition probabilities
                (Richardson 1981 weather-generator form; the probabilities are
                DESIGN values for a temperate site, not fitted to a station).
ENV-TEMP-01     Daily mean temperature relaxes towards a linear function of
                the day's top-of-atmosphere insolation at the site, computed
                from the star system geometry (30-day time constant). DESIGN
                calibration giving a temperate seasonal cycle with a lag.
ENV-WATER-01    Well = storage bucket: rain recharge minus withdrawals minus
                slow drainage. River is a fallback source. DESIGN.
ENV-CROP-01     Garden produce grows with temperature above 5 C and soil
                moisture (bucket model; evapotranspiration rises with
                temperature). DESIGN.
ROUTE-COST-01   Route feasibility and time per person: speed, surface (mud
                after rain), slope limit, steps. The 8.33 percent ramp limit
                for unaided wheelchair use follows accessibility standards
                (ADA 2010 Standards 405.2, 1:12). Other factors are DESIGN.

People plan routes with what they *believe* about each path. The engine
executes with what is true, and they learn on arrival.
"""
from __future__ import annotations

import heapq
import math

from ..astro import sky

PLACES = {
    # id: kind, map x/y (m), indoor, half-size (m), base noise dB(A), shade fraction, label
    "home_1": {"x": -120, "y": 60, "indoor": True, "half": 4, "noise": 35, "label": "Bo and Hana's house"},
    "home_2": {"x": -60, "y": 90, "indoor": True, "half": 3, "noise": 33, "label": "Ana's house"},
    "home_3": {"x": 60, "y": 90, "indoor": True, "half": 4, "noise": 33, "label": "Cai and Eli's house"},
    "home_4": {"x": 110, "y": 40, "indoor": True, "half": 4, "noise": 34, "label": "Dara and Juno's house"},
    "home_5": {"x": -110, "y": -40, "indoor": True, "half": 4, "noise": 33, "label": "Fen and Ivo's house"},
    "square": {"x": 0, "y": 0, "indoor": False, "half": 20, "noise": 45, "label": "Market square"},
    "well": {"x": 40, "y": -50, "indoor": False, "half": 5, "noise": 38, "label": "Well"},
    "river": {"x": 0, "y": -260, "indoor": False, "half": 15, "noise": 50, "label": "River landing"},
    "garden": {"x": -200, "y": -120, "indoor": False, "half": 30, "noise": 35, "label": "Gardens"},
    "workshop": {"x": 70, "y": 10, "indoor": True, "half": 5, "noise": 45, "label": "Workshop"},
    "hall": {"x": 30, "y": 200, "indoor": True, "half": 8, "noise": 38, "label": "Meeting hall"},
    "hall_front": {"x": 10, "y": 130, "indoor": False, "half": 3, "noise": 38, "label": "Hall front stairs"},
    "hill_road": {"x": 160, "y": 150, "indoor": False, "half": 3, "noise": 34, "label": "Hill road bend"},
}
WORKSHOP_LAMP_LUX = 300.0
HOME_LAMP_LUX = 40.0
HALL_LAMP_LUX = 60.0
DAYLIGHT_FACTOR = 0.03

# id: a, b, length m, slope %, steps, surface, width m, open
EDGES = {
    "lane_1": ("home_1", "square", 135, 1, 0, "paved", 3, True),
    "lane_2": ("home_2", "square", 110, 2, 0, "paved", 3, True),
    "lane_3": ("home_3", "square", 110, 2, 0, "paved", 3, True),
    "lane_4": ("home_4", "square", 120, 1, 0, "paved", 3, True),
    "lane_5": ("home_5", "square", 120, 1, 0, "dirt", 2, True),
    "well_path": ("square", "well", 65, 2, 0, "paved", 3, True),
    "workshop_lane": ("square", "workshop", 70, 0, 0, "paved", 3, True),
    "garden_track": ("home_5", "garden", 120, 3, 0, "dirt", 2, True),
    "garden_lane": ("square", "garden", 235, 2, 0, "dirt", 2, True),
    "hall_stairs": ("square", "hall_front", 135, 9, 24, "paved", 2, True),
    "hall_front_door": ("hall_front", "hall", 70, 2, 3, "paved", 2, True),
    "hill_road": ("square", "hill_road", 220, 6, 0, "dirt", 3, True),
    "hall_side_door": ("hill_road", "hall", 140, 5, 2, "dirt", 1.2, True),  # path + 2-step threshold until levelled
    "river_steps": ("square", "river", 260, 15, 40, "paved", 2, True),
    "river_track": ("well", "river", 330, 11, 0, "dirt", 2, True),
}
# The hall's side door sits on the hill road route; with its 2-step threshold the
# hill road reaches the hall only for people who can manage steps.


def edge_view(eid, e):
    a, b, length, slope, steps, surface, width, open_ = e
    return {"id": eid, "a": a, "b": b, "length_m": length, "slope_pct": slope, "steps": steps,
            "surface": surface, "width_m": width, "open": open_}


def initial_edges() -> dict:
    return {eid: edge_view(eid, e) for eid, e in EDGES.items()}


def initial_places() -> dict:
    return {pid: dict(p) for pid, p in PLACES.items()}


def edge_traverse(person_mob: dict, edge: dict, wet: bool, pain: float, fatigue_mult: float,
                  knows_route: bool = True) -> dict | None:
    """Time (s) and effort for one person on one path, or None if infeasible for them."""
    if not edge["open"]:
        return None
    m = person_mob
    if edge["steps"] > 0 and not m["steps_ok"]:
        return None
    if edge["slope_pct"] > m["max_slope_pct"]:
        return None
    speed = m["speed_m_s"]
    mud = wet and edge["surface"] == "dirt"
    if mud:
        speed *= m["mud_factor"]
    speed *= max(0.35, 1.0 - 0.025 * edge["slope_pct"])
    speed /= max(1.0, fatigue_mult ** 0.5)
    if m.get("uses_cane_tactile") and not knows_route:
        speed *= 0.6
    t = edge["length_m"] / speed
    step_s = 0.8 * m["step_effort"] * (1.0 + 0.15 * pain)
    t += edge["steps"] * step_s
    effort = edge["length_m"] * (1 + edge["slope_pct"] / 10) * fatigue_mult / 100.0 \
        + edge["steps"] * m["step_effort"] * (1.0 + 0.3 * pain) * 0.5
    return {"time_s": t, "effort": effort, "mud": mud, "steps": edge["steps"]}


def plan_route(origin: str, dest: str, edges: dict, person_mob: dict, wet: bool, pain: float,
               fatigue_mult: float, effort_weight: float = 20.0, known_edges=None) -> dict | None:
    """Dijkstra over the person's view of the paths. Cost = time + weight x effort."""
    adj: dict[str, list] = {}
    for eid in sorted(edges):
        e = edges[eid]
        adj.setdefault(e["a"], []).append((e["b"], eid))
        adj.setdefault(e["b"], []).append((e["a"], eid))
    best = {origin: 0.0}
    prev = {}
    pq = [(0.0, origin)]
    while pq:
        c, node = heapq.heappop(pq)
        if node == dest:
            break
        if c > best.get(node, math.inf):
            continue
        for nb, eid in adj.get(node, []):
            knows = known_edges is None or eid in known_edges
            tr = edge_traverse(person_mob, edges[eid], wet, pain, fatigue_mult, knows)
            if tr is None:
                continue
            nc = c + tr["time_s"] + effort_weight * tr["effort"]
            if nc < best.get(nb, math.inf):
                best[nb] = nc
                prev[nb] = (node, eid, tr)
                heapq.heappush(pq, (nc, nb))
    if dest not in best:
        return None
    legs, node = [], dest
    while node != origin:
        p, eid, tr = prev[node]
        legs.append({"edge": eid, "from": p, "to": node, **tr})
        node = p
    legs.reverse()
    return {"legs": legs, "time_s": sum(l["time_s"] for l in legs),
            "effort": sum(l["effort"] for l in legs), "steps": sum(l["steps"] for l in legs)}


# --- environment cycle ------------------------------------------------------------

def daily_toa_insolation(sysm: sky.StarSystem, t_min: int) -> float:
    """Daily mean top-of-atmosphere insolation (W m^-2) at the site latitude."""
    pos = sky.star_position(sysm, t_min)
    S = sysm.luminosity_w() / (4 * math.pi * (pos["r_au"] * 149597870700.0) ** 2)
    phi, dec = math.radians(sysm.latitude_deg), pos["dec_rad"]
    x = -math.tan(phi) * math.tan(dec)
    h0 = math.pi if x <= -1 else (0.0 if x >= 1 else math.acos(x))
    return S / math.pi * (h0 * math.sin(phi) * math.sin(dec) + math.cos(phi) * math.cos(dec) * math.sin(h0))


def new_env(sysm: sky.StarSystem, t0: int) -> dict:
    q = daily_toa_insolation(sysm, t0)
    return {"day": t0 // 1440, "wet": False, "rain_mm": 0.0, "rain_24h": 0.0, "cloud": 0.3,
            "temp_mean_c": -6.0 + 0.055 * q, "soil_mm": 60.0, "well_l": 9000.0, "crop": 0.3,
            "garden_kcal": GRANARY_START_KCAL, "history": []}


# Food (rule ENV-CROP-01, design). Not taken from a source: sized from the settlement's own energy
# budget. Ten residents use about 2,000 kcal per person-day (the body model's resting rate plus
# activity), about 7.3 million kcal a year. Design target, checked by a test: with that constant
# consumption and no rationing or trade, fewer than 2 in 100 three-year weather sequences empty the
# granary. Yearly harvests then range about 0.7-2 times the need (weather), so the granary carries
# poor years. The 90-day smoke runs showed the earlier values (at most 600 kcal a day, a 400,000
# kcal store) starved everyone within a week.
FIELD_MAX_KCAL_DAY = 110000.0
GRANARY_CAPACITY_KCAL = 6.0e6
GRANARY_LOSS_PER_DAY = 0.001
GRANARY_START_KCAL = 3.0e6          # left in the granary in spring (start day 120): about 150 days of food
HARVEST_KCAL_PER_SESSION = 12000.0  # carried from fields and granary to the market in one 2-hour session
MARKET_STOCK_TARGET_KCAL = 60000.0   # the gardener tops the market up to about three days of food, no more

WELL_CAPACITY_L = 12000.0
WELL_LOW_L = 1500.0


# Wettest point of the rain cycle, as a fraction of the orbit after perihelion. 12 days of a
# 365.25-day year is the Earth-like design value (mid-January in the north); design, not fitted.
WET_PEAK_AFTER_PERIHELION = 12.0 / 365.25


def season_phase(sysm: sky.StarSystem, t_min: int) -> float:
    """Fraction of the planet's own orbital year since perihelion, in [0, 1).

    Rules: ENV-WEATHER-01, ORIG-BRIDGE-01. The rain season follows the orbit, so a planet taken
    from origins mode with a 200-day year has a 200-day rain cycle, not a 365-day calendar."""
    return ((t_min / 1440.0 - sysm.perihelion_day) / sysm.year_days()) % 1.0


def env_daily(env: dict, sysm: sky.StarSystem, t_min: int, rng) -> dict:
    """Advance weather and resources by one day. Returns a summary of changes."""
    season = math.cos(2 * math.pi * (season_phase(sysm, t_min) - WET_PEAK_AFTER_PERIHELION))  # +1 wet peak
    p_wd = 0.30 + 0.12 * season                                   # P(wet | dry yesterday)
    p_ww = 0.55 + 0.12 * season                                   # P(wet | wet yesterday)
    wet = rng.chance(p_ww if env["wet"] else p_wd)
    rain = rng.exponential(1 / 6.0) if wet else 0.0
    cloud = min(1.0, 0.75 + 0.25 * rng.random()) if wet else 0.6 * rng.random() ** 1.5
    q = daily_toa_insolation(sysm, t_min)
    target = -6.0 + 0.055 * q - 2.0 * cloud
    temp = env["temp_mean_c"] + (target - env["temp_mean_c"]) / 30.0 + rng.gauss(0, 0.8)
    et = max(0.0, 0.12 * temp + 0.5) * (1.0 - 0.5 * cloud)
    soil = max(0.0, min(150.0, env["soil_mm"] + rain - et))
    well = max(0.0, min(WELL_CAPACITY_L, env["well_l"] + rain * 120.0 - 25.0))
    growth = 0.0
    if temp > 5.0:
        growth = 0.012 * min(1.0, (temp - 5.0) / 12.0) * min(1.0, soil / 50.0)
    produce = FIELD_MAX_KCAL_DAY * growth / 0.012 if growth > 0 else 0.0   # kcal harvested into store per day
    garden = min(GRANARY_CAPACITY_KCAL, env["garden_kcal"] * (1.0 - GRANARY_LOSS_PER_DAY) + produce)
    env.update({"day": t_min // 1440, "wet": wet, "rain_mm": rain, "rain_24h": rain, "cloud": cloud,
                "temp_mean_c": temp, "soil_mm": soil, "well_l": well, "garden_kcal": garden,
                "toa_w_m2": q})
    rec = {"day": env["day"], "rain_mm": round(rain, 2), "temp_c": round(temp, 2), "cloud": round(cloud, 3),
           "soil_mm": round(soil, 1), "well_l": round(well), "garden_kcal": round(garden)}
    env["history"].append(rec)
    if len(env["history"]) > 400:
        env["history"].pop(0)
    return rec


def temperature_c(env: dict, t_min: int) -> float:
    h = (t_min % 1440) / 60.0
    return env["temp_mean_c"] + 4.0 * (1.0 - 0.5 * env["cloud"]) * math.cos(2 * math.pi * (h - 15.0) / 24.0)


def place_lux(places: dict, pid: str, sysm: sky.StarSystem, env: dict, t_min: int, lamps: dict) -> float:
    out = sky.outdoor_lux(sysm, t_min, env["cloud"])["lux"]
    p = places[pid]
    if p["indoor"]:
        return out * DAYLIGHT_FACTOR + lamps.get(pid, 0.0)
    return out


def place_noise_db(places: dict, pid: str, n_people: int, extra_db: float = 0.0) -> float:
    base = places[pid]["noise"]
    crowd = 10 * math.log10(10 ** (base / 10) + max(0, n_people - 1) * 10 ** (50 / 10))
    if extra_db:
        crowd = 10 * math.log10(10 ** (crowd / 10) + 10 ** (extra_db / 10))
    return crowd

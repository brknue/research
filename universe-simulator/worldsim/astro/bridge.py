"""Origins -> inhabited bridge (rule ORIG-BRIDGE-01).

The inhabited settlement can take its star and planet from an origins run instead of
the fixed Sun-and-Earth defaults:

* candidates: rocky planets in the liquid-water state, inside the climate model's calibration
  range, whose host star is still on the main sequence (the settlement's people, crops and weather are Earth-tuned, so other
  planets are refused rather than inhabited);
* choice: deterministic from a seed, over the sorted candidate list;
* star system: mass, age, semi-major axis and eccentricity come from origins; gravity is
  GM = GM_sun(IAU nominal) x M_star; luminosity then follows the stellar model in stars.py.

* rotation (rule ASTRO-TIDE-01): a planet whose spin the star's tides would already have locked under
  Barnes' (2017) middle, "Earth-like" assumptions is refused, because the settlement needs a day-night
  cycle; the locking times under all three of his assumption sets are kept in the provenance record;
* surface gravity (ASTRO-GRAV-01) is recorded; no body rule uses it yet.

Obliquity, perihelion longitude, site latitude and the length of the day of an unlocked planet are not
modelled in origins mode; they keep Earth-like design defaults and the provenance record says so.
"""
from __future__ import annotations

from ..rng import Stream
from .region import Region
from .sky import StarSystem
from . import tides

# Resource limit: origins cost grows with the number of stars (1,000 Myr took 11.6 s on the test host).
MAX_ORIGINS_MYR = 5000.0

# IAU 2015 Resolution B3 nominal solar mass parameter (Prsa et al. 2016), m^3 s^-2.
GM_SUN_NOMINAL = 1.3271244e20
LOCK_REFUSAL_SET = "earth_like"     # the middle of Barnes' three assumption sets (design choice)
DESIGN_DEFAULTS = ("obliquity_deg", "lon_perihelion_deg", "perihelion_day", "solar_day_min", "latitude_deg")


def run_origins(seed: int, myr: float, params: dict | None = None) -> Region:
    """Run an origins region to time `myr` (simulated million years)."""
    r = Region(seed, params)
    while r.t_myr < myr - 1e-9:
        r.step()
    return r


def habitable_for_settlement(r: Region, p: dict) -> bool:
    """Rocky, liquid water, living host star, and an instellation inside the climate model's
    calibration range (an extrapolated climate is not good enough for Earth-tuned crops and people)."""
    return (p["rocky"] and p["state"] == "liquid_water" and r.stars[p["star"]]["alive"]
            and p.get("validity") == "within_calibration" and not tidally_locked(r, p))


def tide_record(r: Region, p: dict) -> dict:
    """Locking time (years, None if never) and locked-by-now under each of Barnes' assumption sets."""
    st = r.stars[p["star"]]
    age_gyr = (r.t_myr - st["birth_myr"]) / 1000.0
    out = tides.lock_assessment(st["m"], p["mass_mearth"], p["a_au"], p["e"], age_gyr)
    return {k: {"lock_time_yr": (None if v["lock_time_yr"] == float("inf") else v["lock_time_yr"]),
                "locked": v["locked"]} for k, v in out.items()}


def tidally_locked(r: Region, p: dict) -> bool:
    return tide_record(r, p)[LOCK_REFUSAL_SET]["locked"]


def candidates(r: Region) -> list[dict]:
    return sorted((p for p in r.planets if habitable_for_settlement(r, p)), key=lambda p: p["id"])


def choose(r: Region, seed: int) -> dict:
    cands = candidates(r)
    if not cands:
        raise ValueError("no rocky liquid-water planet around a living star in this origins run")
    st = Stream.derive(seed, "bridge")
    return cands[st.randint(0, len(cands) - 1)]


def star_system(r: Region, planet: dict) -> tuple[StarSystem, dict]:
    """StarSystem for a chosen planet, plus a provenance record for the world manifest."""
    st = r.stars[planet["star"]]
    if not habitable_for_settlement(r, planet):
        locked = planet["rocky"] and tidally_locked(r, planet)
        raise ValueError(f"planet {planet['id']} is not an unlocked rocky liquid-water planet of a living star within "
                         f"the climate calibration range (state {planet['state']}, validity {planet.get('validity')}"
                         f"{', tidally locked' if locked else ''}); the settlement model is Earth-tuned and refuses it")
    age_gyr = (r.t_myr - st["birth_myr"]) / 1000.0
    defaults = StarSystem()
    sysm = StarSystem(star_mass_msun=st["m"], star_age_gyr=age_gyr, a_au=planet["a_au"], e=planet["e"],
                      gm_m3s2=GM_SUN_NOMINAL * st["m"],
                      **{k: getattr(defaults, k) for k in DESIGN_DEFAULTS})
    prov = {"origins_seed": r.seed, "origins_t_myr": r.t_myr, "planet": planet["id"], "star": planet["star"],
            "planet_mass_mearth": planet["mass_mearth"], "planet_t_c_origins": planet["t_c"],
            "s_rel": planet.get("s_rel"), "validity": planet.get("validity"),
            "surface_gravity_ms2": tides.surface_gravity_ms2(planet["mass_mearth"]),
            "tidal_lock": tide_record(r, planet), "tidal_lock_refusal_set": LOCK_REFUSAL_SET,
            "design_defaults_not_from_origins": list(DESIGN_DEFAULTS)}
    return sysm, prov


def world_config(origins_seed: int, myr: float, pick_seed: int) -> dict:
    """World config keys for a settlement on a planet chosen from an origins run."""
    if not (0.0 < myr <= MAX_ORIGINS_MYR):  # also rejects NaN
        raise ValueError(f"origins time must be in (0, {MAX_ORIGINS_MYR:g}] Myr")
    r = run_origins(origins_seed, myr)
    sysm, prov = star_system(r, choose(r, pick_seed))
    return {"star_system": sysm.to_dict(), "origins": prov}

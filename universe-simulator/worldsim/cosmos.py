"""What the 3D universe view draws (rules ASTRO-KIN-01, OBS-COSMOS-01, OBS-GALAXY-01, OBS-GLOBE-01, ASTRO-MR-01,
OBS-READONLY-01).

A galaxy backdrop (illustrative, built from published Milky Way structure, OBS-GALAXY-01), then three scales of
model state, all read-only:
  region   the origins region the run's planet came from: individual stars placed by the Plummer model
           (astro/kinematics.py), remnants, and an illustrative sample of the unresolved low-mass stars;
  system   the home star and its planets, with the band where the climate model is calibrated;
  planet   the planet's axial tilt, the star's direction and the settlement's place on the globe.

Nothing here draws from a world random stream or changes the world. The region is rebuilt from the run's
recorded origins seed and time; the rebuild is deterministic, so it is the same region the planet came from.
"""
from __future__ import annotations

import functools
import math

from .astro import climate, kinematics, massradius, sky, stars
from .rng import Stream, key_hash
from .units import S_EARTH

# Approximate main-sequence spectral classes by mass (Msun), used only for colour (design, illustrative).
CLASSES = [(16.0, "O", "#9bb0ff"), (2.1, "B", "#aabfff"), (1.4, "A", "#cad7ff"), (1.04, "F", "#f8f7ff"),
           (0.8, "G", "#fff4ea"), (0.45, "K", "#ffd2a1"), (0.0, "M", "#ffb56c")]
UNRESOLVED_SAMPLE = 1500

# Illustrative galaxy (OBS-GALAXY-01). Measured values: Bland-Hawthorn & Gerhard (2016), read in the full text;
# globular-cluster count: Harris (1996) catalog, 2010 revision. "design" values are not from a source.
GALAXY = {
    "r0_kpc": 8.2,                  # Sun - Galactic Centre distance, 8.2 +- 0.1 kpc
    "z0_kpc": 0.025,                # Sun's height above the plane, 25 +- 5 pc
    "theta0_kms": 238.0,            # circular speed at the Sun, 238 +- 15 km/s
    "thin_disk": {"scale_length_kpc": 2.6, "scale_height_kpc": 0.30, "mass_msun": 3.5e10},
    "thick_disk": {"scale_length_kpc": 2.0, "scale_height_kpc": 0.90, "mass_msun": 6.0e9},
    "bulge_scales_kpc": [0.70, 0.44, 0.18],      # box/peanut bulge, exponential along bar, across, vertical
    "bar": {"half_length_kpc": 5.0, "angle_deg": 30.0},    # long bar 5.0 +- 0.2 kpc at 28-33 deg to the Sun line
    "halo": {"alpha_in": -2.5, "alpha_out": -4.0, "break_kpc": 25.0},   # outer slope -3.7 to -5.0
    "globular_clusters": 157,
    "design": {"spiral_arms": 4, "arm_pitch_deg": 12.0, "open_clusters": 300, "dwarf_satellites": 12,
               "background_galaxies": 70, "long_bar_width_kpc": 0.4, "disk_truncation_kpc": 16.0},
    "sources": ["SRC-BLANDHAWTHORN-2016", "SRC-HARRIS-1996"],
    "note": "illustrative galaxy built from published Milky Way structure; the run's region has no modelled place "
            "in it, and the stars drawn are a sample, not individual stars",
}


def spectral_class(m: float) -> tuple:
    for lo, name, colour in CLASSES:
        if m >= lo:
            return name, colour
    return CLASSES[-1][1], CLASSES[-1][2]


def calibration_band_au(lum_lsun: float) -> list:
    """Orbital distances where the climate model is within its calibration range (CLIM validity), as
    [inner, outer] in AU from the stellar flux relative to Earth's: s = L / d^2."""
    lo, hi = climate.VALID_S_MIN, climate.VALID_S_MAX
    return [round(math.sqrt(lum_lsun / hi), 4), round(math.sqrt(lum_lsun / lo), 4)]


def planet_size(mass_mearth) -> dict:
    """Radius and class from the mass-radius relation (ASTRO-MR-01); empty when the mass is unknown."""
    if not mass_mearth:
        return {}
    return {"radius_rearth": round(massradius.radius_rearth(mass_mearth), 4),
            "world_class": massradius.world_class(mass_mearth)}


@functools.lru_cache(maxsize=16)
def zonal_climate(s_rel: float) -> dict:
    """Annual-mean temperature by latitude from the one-dimensional energy balance model (CLIM-EBM1-01) at the
    planet's mean stellar flux; used to place ice on the globe (OBS-GLOBE-01). Pure; cached by flux."""
    r = climate.ebm1(s_rel * S_EARTH.v)
    return {"s_rel": round(s_rel, 5), "profile_c": [round(t, 2) for t in r["profile_c"]],
            "ice_line_sinlat": round(r["ice_line_sinlat"], 5), "ice_threshold_c": climate.T_ICE_C,
            "mean_c": round(r["mean_c"], 2), "validity": climate.validity(s_rel),
            "note": "annual mean, symmetric about the equator; the settlement's daily weather is a separate model"}


def region_snapshot(r, home_star: int | None) -> dict:
    """Stars of an origins region at its current time, placed in 3D (ASTRO-KIN-01)."""
    m_total = r.mass_expected()
    a = kinematics.scale_radius(r.radius_pc)
    out = []
    for s in r.stars:
        k = kinematics.place_star(r.seed, s["id"], a, m_total)
        age = max(0.0, r.t_myr - s["birth_myr"]) / 1000.0
        rec = {"id": s["id"], "m": round(s["m"], 4), "alive": s["alive"],
               "pos": [round(c, 3) for c in k["pos_pc"]], "vel": [round(c, 3) for c in k["vel_kms"]],
               "planets": len(s["planets"]), "home": s["id"] == home_star}
        if s["alive"]:
            rec["class"], rec["colour"] = spectral_class(s["m"])
            rec["lum_lsun"] = round(stars.luminosity_lsun(s["m"], age), 5)
            rec["age_gyr"] = round(age, 4)
        else:
            rec["remnant"] = s.get("remnant")
        out.append(rec)
    n_unres = sum(c["n"] for c in r.cohorts)
    unresolved = []
    for i in range(min(n_unres, UNRESOLVED_SAMPLE)):
        k = kinematics.sample(Stream.derive(r.seed, "kinematics-unresolved", i), a, m_total)
        unresolved.append([round(c, 2) for c in k["pos_pc"]])
    return {"t_myr": r.t_myr, "seed": r.seed, "radius_pc": round(r.radius_pc, 3), "plummer_a_pc": round(a, 3),
            "mass_msun": round(m_total, 1), "gas_msun": round(r.gas, 1), "stars": out,
            "unresolved": {"count": n_unres, "sample": unresolved,
                           "note": "low-mass stars are tracked only as cohorts; these positions are an "
                                   "illustrative sample of the same distribution"},
            "rules": ["ASTRO-KIN-01", "ASTRO-SF-01", "ASTRO-IMF-01"],
            "caveats": ["positions are equilibrium draws in a static Plummer sphere; gas expulsion, relaxation "
                        "and the galactic tide are not modelled", "colour from mass class, illustrative"]}


def system_snapshot(w, r=None) -> dict:
    st = w.star
    lum = stars.luminosity_lsun(st.star_mass_msun, st.star_age_gyr)
    pos = sky.star_position(st, w.t)
    # The star's longitude seen from the planet is lambda; the planet's seen from the star is lambda + pi.
    home = {"a_au": st.a_au, "e": st.e, "home": True, "rocky": True, "state": "liquid_water",
            "lon_perihelion_rad": round((math.radians(st.lon_perihelion_deg) + math.pi) % (2 * math.pi), 6),
            "lon_now_rad": round((pos["lambda_rad"] + math.pi) % (2 * math.pi), 6), "r_now_au": round(pos["r_au"], 6),
            "year_days": st.year_days(), "phase_known": True}
    planets = [home]
    prov = w.cfg.get("origins")
    if r is not None and prov:
        for pid in r.stars[prov["star"]]["planets"]:
            p = r.planets[pid]
            if pid == prov["planet"]:
                home.update({"id": pid, "mass_mearth": round(p["mass_mearth"], 3), **planet_size(p["mass_mearth"])})
                continue
            planets.append({"id": pid, "a_au": round(p["a_au"], 5), "e": round(p["e"], 4), "home": False,
                            "rocky": p["rocky"], "state": p["state"], "mass_mearth": round(p["mass_mearth"], 3),
                            **planet_size(p["mass_mearth"]),
                            "s_rel": round(p.get("s_rel", 0.0), 4), "phase_known": False,
                            "year_days": round(365.25 * p["a_au"] ** 1.5 / math.sqrt(st.star_mass_msun), 2)})
    cls, colour = spectral_class(st.star_mass_msun)
    return {"star": {"mass_msun": st.star_mass_msun, "age_gyr": st.star_age_gyr, "lum_lsun": round(lum, 5),
                     "class": cls, "colour": colour},
            "planets": planets, "calibration_band_au": calibration_band_au(lum),
            # Conservative habitable-zone flux limits used by the climate model (Kopparapu et al. 2013, rounded).
            "hz_band_au": [round(math.sqrt(lum / climate.HZ_INNER_S), 4), round(math.sqrt(lum / climate.HZ_OUTER_S), 4)],
            "note": "orbits are drawn in one plane: inclinations are not modelled. Only the home planet's position is "
                    "simulated; other planets are drawn at an arbitrary starting phase and move at their Kepler rate. "
                    "Planet sizes are enlarged to be visible; their order follows the mass-radius relation",
            "rules": ["ASTRO-ORBIT-01", "ASTRO-KEPLER-02", "ASTRO-MLR-01", "CLIM-EBM1-01"]}


def planet_snapshot(w) -> dict:
    st = w.star
    pos = sky.star_position(st, w.t)
    frac = (w.t % st.solar_day_min) / st.solar_day_min
    light = sky.outdoor_lux(st, w.t, w.env["cloud"])
    mass = (w.cfg.get("origins") or {}).get("planet_mass_mearth")
    s_rel = stars.luminosity_lsun(st.star_mass_msun, st.star_age_gyr) / (st.a_au ** 2 * math.sqrt(1.0 - st.e ** 2))
    return {"obliquity_deg": st.obliquity_deg, "site_latitude_deg": st.latitude_deg,
            "star_declination_deg": round(math.degrees(pos["dec_rad"]), 4),
            # Hour angle of the star at the site: 0 at local noon, positive in the afternoon.
            "star_hour_angle_deg": round(360.0 * (frac - 0.5), 3), "solar_day_min": st.solar_day_min,
            "sun_elevation_deg": round(light["elev_deg"], 3), "cloud_fraction": w.env["cloud"],
            "mass_mearth": mass, **planet_size(mass),
            # From the origins provenance (ASTRO-GRAV-01, ASTRO-TIDE-01); None for runs made before they existed.
            "surface_gravity_ms2": (w.cfg.get("origins") or {}).get("surface_gravity_ms2"),
            "tidal_lock": (w.cfg.get("origins") or {}).get("tidal_lock"),
            "climate": zonal_climate(round(s_rel, 5)),
            # Seed for the illustrative terrain; a pure hash of the world seed, so no world stream is drawn from.
            "terrain_seed": key_hash(w.seed, "cosmos-terrain") & 0xFFFFFFFF,
            "note": "terrain, coastlines and the cloud pattern are illustrative (generated from the world seed); "
                    "ice follows the climate model's annual-mean temperatures and the cloud amount is today's "
                    "weather at the settlement", "rules": ["SKY-ELEV-01", "ASTRO-KEPLER-02", "CLIM-EBM1-01", "OBS-GLOBE-01"]}


def cosmos(w, region=None, region_status: str = "none", region_snap: dict | None = None) -> dict:
    prov = w.cfg.get("origins")
    return {"label": "model state", "t": w.t, "galaxy": GALAXY,
            "origins": prov,
            "region_status": region_status,
            "region": region_snap,
            "region_note": None if prov else "This run was not started from origins mode, so no region was simulated "
                                             "for its star. Start a run with --from-origins 1000 to see one.",
            "system": system_snapshot(w, region),
            "planet": planet_snapshot(w)}

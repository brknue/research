"""Tidal spin-down of a planet by its star (rule ASTRO-TIDE-01), and surface gravity (ASTRO-GRAV-01).

Spin: the constant-phase-lag ("CPL") equilibrium tide model as written by Barnes (2017, Celest. Mech. Dyn.
Astron. 129, 509; arXiv:1708.02981), Eqs. (3), (5) and the dOmega/dt line of (1), with the parameter sets of
his section 2.5. Simplifications here, all recorded in the register:

* the orbit (a, e) is held fixed and the star's own tide is ignored, so only the planet's spin evolves;
* within each band of spin rate the phase-lag signs (Eq. 5) are constant, so the CPL torque is constant and
  the spin-down is integrated exactly, band by band, down to the CPL equilibrium of Eq. (6);
* the radius comes from the Chen & Kipping mean relation (ASTRO-MR-01) instead of Barnes' Sotin et al. fit;
* the radius of gyration is 0.5, EQTIDE's default (Barnes' code; the paper does not state it). Earth's
  measured moment of inertia (0.3307 M R^2) would make every time 32 percent longer.

The initial spin and the tidal Q of an exoplanet are unknown; Barnes brackets them with three sets
(P0, obliquity, Q): "short" (10 d, 0, 12), "Earth-like" (1 d, 23.5 deg, 34) and "long" (8 h, 60 deg, 100),
with k2 = 0.3. Each set gives its own locking time; the bridge uses them as a range, not a prediction.
"""
from __future__ import annotations

import math

from ..units import G, GM_EARTH, GM_SUN, AU, GYR
from . import massradius

K2_PLANET = 0.3                     # Barnes 2017 sec. 2.5 (modern Earth; Lambeck 1977 and others)
RG_PLANET = 0.5                     # EQTIDE default radius of gyration (see module docstring)
R_EARTH_M = 6.3710e6                # mean Earth radius (IUGG); scales the Chen & Kipping radius
G_EARTH_SURFACE = GM_EARTH.v / R_EARTH_M ** 2      # 9.82 m/s^2 at the mean radius, no rotation
M_EARTH_KG = GM_EARTH.v / G.v
M_SUN_KG = GM_SUN.v / G.v
HOUR_S, DAY_S = 3600.0, 86400.0

# Barnes 2017 sec. 2.5: (initial rotation period s, obliquity deg, tidal Q)
PARAM_SETS = {
    "short": (10 * DAY_S, 0.0, 12.0),
    "earth_like": (1 * DAY_S, 23.5, 34.0),
    "long": (8 * HOUR_S, 60.0, 100.0),
}
E_SYNC_MAX = math.sqrt(1.0 / 19.0)  # Eq. (6): above this eccentricity the CPL equilibrium is 3:2


def _sign(x: float) -> int:
    return (x > 0) - (x < 0)


def surface_gravity_ms2(mass_mearth: float) -> float:
    """g = G M / R^2 with the Chen & Kipping mean radius (rule ASTRO-GRAV-01)."""
    r = massradius.radius_rearth(mass_mearth) * R_EARTH_M
    return G.v * mass_mearth * M_EARTH_KG / r ** 2


def equilibrium_spin(n: float, e: float) -> float:
    """CPL equilibrium spin rate, Eq. (6): synchronous below e = sqrt(1/19), else 3:2."""
    return n if e < E_SYNC_MAX else 1.5 * n


def spin_rate_derivative(omega: float, n: float, e: float, psi: float, zprime: float, mass_kg: float,
                         radius_m: float, rg: float = RG_PLANET) -> float:
    """dOmega/dt of the CPL model (Barnes 2017 Eq. 1, spin line), with the phase-lag signs of Eq. (5)."""
    e0, e1, e2 = _sign(2 * omega - 2 * n), _sign(2 * omega - 3 * n), _sign(2 * omega - n)
    e8, e9 = _sign(omega - 2 * n), _sign(omega)
    bracket = 4 * e0 + e * e * (-20 * e0 + 49 * e1 + e2) + 2 * math.sin(psi) ** 2 * (-2 * e0 + e8 + e9)
    return -zprime / (8 * mass_kg * rg * rg * radius_m * radius_m * n) * bracket


def lock_time_years(star_mass_msun: float, planet_mass_mearth: float, a_au: float, e: float,
                    p0_s: float, obliquity_deg: float, q: float, k2: float = K2_PLANET) -> float:
    """Years for the spin to fall from 2 pi / p0 to the CPL equilibrium; inf if the torque reverses first (it
    can between 1 and 1.5 times the mean motion, when 68 e^2 + 4 sin^2(obliquity) exceeds 4) or the spin
    starts at or below the equilibrium. The obliquity is held at its initial value."""
    ms, mp = star_mass_msun * M_SUN_KG, planet_mass_mearth * M_EARTH_KG
    rp = massradius.radius_rearth(planet_mass_mearth) * R_EARTH_M
    a = a_au * AU.v
    n = math.sqrt(G.v * (ms + mp) / a ** 3)
    zprime = 3 * G.v ** 2 * k2 * ms ** 2 * (ms + mp) * rp ** 5 / (a ** 9 * n * q)        # Eq. (3)
    psi = math.radians(obliquity_deg)
    omega, target = 2 * math.pi / p0_s, equilibrium_spin(n, e)
    if omega <= target:
        return math.inf
    t = 0.0
    for edge in sorted((x for x in (2 * n, 1.5 * n, n) if x >= target), reverse=True):
        if omega <= edge:
            continue
        rate = spin_rate_derivative(0.5 * (omega + edge), n, e, psi, zprime, mp, rp)   # constant in the band
        if rate >= 0:
            return math.inf
        t += (omega - edge) / -rate
        omega = edge
        if edge <= target:
            break
    return t / (GYR.v / 1e9)


def lock_assessment(star_mass_msun: float, planet_mass_mearth: float, a_au: float, e: float,
                    age_gyr: float) -> dict:
    """Locking time under each of Barnes' parameter sets, and whether the planet would be locked by now."""
    out = {}
    for name, (p0, obl, q) in PARAM_SETS.items():
        t = lock_time_years(star_mass_msun, planet_mass_mearth, a_au, e, p0, obl, q)
        out[name] = {"lock_time_yr": t, "locked": t <= age_gyr * 1e9}
    return out

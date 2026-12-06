"""Acceptance F: calibrated astrophysical reference case (rule ASTRO-ORBIT-01).

Process: two-body orbit of the Earth-Moon barycentre around the Sun, integrated
with kick-drift-kick leapfrog from measured gravitational parameters.

Reference (published measurement): sidereal year = 365.256363004 days
(Astronomical Almanac, J2000.0).
Inputs: GM_sun = 1.32712440018e20 m^3 s^-2, GM_earth = 3.986004418e14,
GM_moon = 4.9028000661e12 (IERS Conventions 2010); a = 1 au = 149597870700 m
(IAU 2012); e = 0.0167.
Valid range of the method: bound two-body orbits with dt << period; planetary
perturbations (which shift Earth's period by about 1e-7 relative) are outside
the model.
Tolerance: relative error <= 1e-6 against the measured value, and <= 1e-7
against the analytic Kepler period (integration error alone).
Caveat recorded with the result: a = 1 au is close to the historical Gaussian
definition of the au, so agreement with the measured year is partly built into
the unit; the Kepler comparison tests the integrator independently.

Second, independent check (rule CLIM-TEQ-01): Earth's radiative equilibrium
temperature from S = 1360.8 W m^-2 (Kopp & Lean 2011) and Bond albedo 0.30
is compared with the textbook value of about 255 K (tolerance 1 K).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from worldsim.astro.orbits import integrate_period, kepler_period_s  # noqa: E402
from worldsim.astro.climate import t_eq_k  # noqa: E402
from worldsim import units as U  # noqa: E402


def main():
    gm = U.GM_SUN.v + U.GM_EARTH.v + U.GM_MOON.v
    res = integrate_period(U.AU.v, 0.0167, gm, 600.0)
    period_d = res.period_s / 86400.0
    kepler_d = kepler_period_s(U.AU.v, gm) / 86400.0
    err_meas = (period_d - U.SIDEREAL_YEAR_DAYS) / U.SIDEREAL_YEAR_DAYS
    err_kep = (period_d - kepler_d) / kepler_d
    teq = t_eq_k(1360.8, 0.30)
    rows = [
        {"case": "sidereal year (integrated orbit vs measurement)", "expected": U.SIDEREAL_YEAR_DAYS, "computed": period_d,
         "units": "days", "relative_error": err_meas, "tolerance": 1e-6, "pass": abs(err_meas) <= 1e-6},
        {"case": "integrator vs analytic Kepler period", "expected": kepler_d, "computed": period_d, "units": "days",
         "relative_error": err_kep, "tolerance": 1e-7, "pass": abs(err_kep) <= 1e-7},
        {"case": "max relative energy error over the orbit", "expected": 0.0, "computed": res.max_rel_energy_error,
         "units": "dimensionless", "relative_error": res.max_rel_energy_error, "tolerance": 1e-8,
         "pass": res.max_rel_energy_error <= 1e-8},
        {"case": "Earth radiative equilibrium temperature", "expected": 255.0, "computed": teq, "units": "K",
         "absolute_error": teq - 255.0, "tolerance": 1.0, "pass": abs(teq - 255.0) <= 1.0},
    ]
    out = {"method": "kick-drift-kick leapfrog", "dt_s": 600.0, "steps": res.steps, "results": rows}
    print(json.dumps(out, indent=1))
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "acceptance", "F_reference_case.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    return 0 if all(r["pass"] for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())

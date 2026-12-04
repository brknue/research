"""Two-body orbital dynamics (rule ASTRO-ORBIT-01, evidence PHYS-KEPLER-01).

Kick-drift-kick leapfrog: second order and symplectic, so the energy error
stays bounded instead of drifting. This is the calibrated reference process of
release 0.1 (tools/reference_case.py): the Earth-Moon barycentre orbit
integrated from IERS gravitational parameters is compared with the measured
sidereal year.

Over long time scales the simulator does not integrate orbits; it uses Kepler's
equation for the planet's position (ASTRO-KEPLER-02, used by sky.py) and
orbit-averaged flux for climate.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class OrbitResult:
    period_s: float
    steps: int
    dt_s: float
    max_rel_energy_error: float


def kepler_period_s(a_m: float, gm: float) -> float:
    return 2.0 * math.pi * math.sqrt(a_m ** 3 / gm)


def solve_kepler(mean_anomaly: float, e: float) -> float:
    """Eccentric anomaly E from M = E - e sin E (Newton iteration, |error| < 1e-14)."""
    E = mean_anomaly if e < 0.8 else math.pi
    for _ in range(50):
        f = E - e * math.sin(E) - mean_anomaly
        d = f / (1.0 - e * math.cos(E))
        E -= d
        if abs(d) < 1e-14:
            break
    return E


def orbit_averaged_flux(lum_w: float, a_m: float, e: float = 0.0) -> float:
    return lum_w / (4.0 * math.pi * a_m * a_m * math.sqrt(1.0 - e * e))


def integrate_period(a_m: float, e: float, gm: float, dt_s: float) -> OrbitResult:
    """Integrate a relative two-body orbit from periapsis and time one revolution."""
    rp = a_m * (1.0 - e)
    vp = math.sqrt(gm * (1.0 + e) / rp)
    x, y, vx, vy = rp, 0.0, 0.0, vp

    def energy():
        return 0.5 * (vx * vx + vy * vy) - gm / math.hypot(x, y)

    e0 = energy()
    r = math.hypot(x, y)
    ax, ay = -gm * x / r ** 3, -gm * y / r ** 3
    t, steps, max_err = 0.0, 0, 0.0
    t_limit = 1.5 * kepler_period_s(a_m, gm)
    while t < t_limit:
        vx += 0.5 * dt_s * ax
        vy += 0.5 * dt_s * ay
        y_old = y
        x += dt_s * vx
        y += dt_s * vy
        r = math.hypot(x, y)
        ax, ay = -gm * x / r ** 3, -gm * y / r ** 3
        vx += 0.5 * dt_s * ax
        vy += 0.5 * dt_s * ay
        t += dt_s
        steps += 1
        max_err = max(max_err, abs((energy() - e0) / e0))
        if y_old < 0.0 <= y and x > 0:
            frac = -y_old / (y - y_old)
            return OrbitResult(t - dt_s + frac * dt_s, steps, dt_s, max_err)
    raise RuntimeError("orbit did not close")

"""Where the stars of an origins region are (rule ASTRO-KIN-01).

Model: every individual star is a test particle in a static Plummer (1911) sphere,
    potential  Phi(r) = -G M / sqrt(r^2 + a^2),
    enclosed mass M(<r) = M r^3 / (r^2 + a^2)^(3/2),  half-mass radius r_h = a / sqrt(2^(2/3) - 1) ~ 1.305 a.
Positions and velocities are drawn from the sphere's own equilibrium distribution with the method of
Aarseth, Henon & Wielen (1974): radius from the inverted mass profile, speed from
g(q) ~ q^2 (1 - q^2)^(7/2) with q = v / v_escape, directions isotropic.

Because that distribution is stationary in a static potential, a fresh draw is statistically the same
as following each star from its birth; individual trajectories are not tracked between snapshots.

Design choices (not measurements): total mass = the region's initial gas mass; half-mass radius = the
gas region's radius. Not modelled: gas expulsion (which unbinds most young clusters; Lada & Lada 2003),
two-body relaxation, mass segregation, binaries, the galaxy's tide. The positions are an illustration of
a bound young cluster, not a prediction for a real one.
"""
from __future__ import annotations

import math

from ..rng import Stream

G_PC_KMS = 4.30091e-3          # gravitational constant in pc (km/s)^2 / Msun
KMS_PC_PER_MYR = 1.0227122     # 1 km/s in pc/Myr
HALF_MASS_FACTOR = 1.0 / math.sqrt(2.0 ** (2.0 / 3.0) - 1.0)   # r_h / a


def scale_radius(half_mass_radius_pc: float) -> float:
    return half_mass_radius_pc / HALF_MASS_FACTOR


def enclosed_fraction(r: float, a: float) -> float:
    return r ** 3 / (r * r + a * a) ** 1.5


def escape_speed_kms(r: float, a: float, m_msun: float) -> float:
    return math.sqrt(2.0 * G_PC_KMS * m_msun) * (r * r + a * a) ** -0.25


def mean_square_speed_kms2(a: float, m_msun: float) -> float:
    """<v^2> over the whole sphere: 2 K / M with K = 3 pi G M^2 / (64 a)."""
    return 3.0 * math.pi * G_PC_KMS * m_msun / (32.0 * a)


def acceleration(x: float, y: float, z: float, a: float, m_msun: float) -> tuple:
    """-grad Phi in (km/s)^2 / pc."""
    k = -G_PC_KMS * m_msun * (x * x + y * y + z * z + a * a) ** -1.5
    return k * x, k * y, k * z


def _isotropic(st: Stream, length: float) -> list:
    cz = 2.0 * st.random() - 1.0
    ph = 2.0 * math.pi * st.random()
    s = math.sqrt(max(0.0, 1.0 - cz * cz))
    return [length * s * math.cos(ph), length * s * math.sin(ph), length * cz]


def sample(st: Stream, a: float, m_msun: float, r_max_factor: float = 20.0) -> dict:
    """One equilibrium position (pc) and velocity (km/s). The far tail beyond r_max_factor * a is redrawn,
    a common truncation (it holds about 0.4 percent of the mass at 20 a)."""
    while True:
        x1 = st.random()
        if x1 <= 0.0:
            continue
        r = a / math.sqrt(x1 ** (-2.0 / 3.0) - 1.0)
        if r <= r_max_factor * a:
            break
    while True:
        q, y = st.random(), 0.1 * st.random()
        if y < q * q * (1.0 - q * q) ** 3.5:
            break
    v = q * escape_speed_kms(r, a, m_msun)
    return {"pos_pc": _isotropic(st, r), "vel_kms": _isotropic(st, v)}


def place_star(seed: int, star_id: int, a: float, m_msun: float) -> dict:
    """Position and velocity of one star, from its own random stream (so nothing else in the region changes)."""
    return sample(Stream.derive(seed, "kinematics", star_id), a, m_msun)

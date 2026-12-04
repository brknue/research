"""Stellar population approximations.

* ASTRO-IMF-01   Kroupa (2001) broken power-law IMF (established empirical fit;
                 universality debated). Brown dwarfs below 0.08 Msun are out of scope.
* ASTRO-MLR-01   Piecewise mass-luminosity relation (textbook approximation;
                 real scatter at fixed mass is large; composition ignored).
* ASTRO-TMS-01   Lifetime t = 10 Gyr * M / L below 7 Msun (calibrated only on the
                 Sun); above 9 Msun, log-log interpolation of stellar-model
                 lifetimes (values awaiting numeric check, see evidence entry).
* ASTRO-LUM-01   Gough (1981) main-sequence brightening, applied in fractional
                 lifetime to other masses (design choice, validated only for the Sun).
* ASTRO-IFMR-01  White-dwarf initial-final mass relation (Kalirai et al. 2008);
                 neutron-star / black-hole masses are rough assumptions.
"""
from __future__ import annotations

import math

from ..rng import Stream

M_MIN, M_MAX = 0.08, 120.0
T_SUN_MS_GYR, T_SUN_AGE_GYR = 10.0, 4.57
_SEGMENTS = [(0.08, 0.5, 1.3), (0.5, M_MAX, 2.3)]
_KS = [1.0, 0.5 ** (-1.3) / 0.5 ** (-2.3)]
_W = [k * (hi ** (1 - a) - lo ** (1 - a)) / (1 - a) for (lo, hi, a), k in zip(_SEGMENTS, _KS)]

_MASSIVE_LIFETIMES_MYR = [(9.0, 26.0), (12.0, 16.0), (15.0, 11.6), (20.0, 8.1),
                          (25.0, 6.4), (40.0, 4.3), (60.0, 3.45), (85.0, 3.0), (120.0, 2.6)]
SN_ENERGY_J = 1.0e44


def sample_imf(rng: Stream) -> float:
    lo, hi, a = _SEGMENTS[rng.weighted_index(_W)]
    p = 1.0 - a
    return (lo ** p + rng.random() * (hi ** p - lo ** p)) ** (1.0 / p)


def imf_mean_mass() -> float:
    num = sum(_W)
    mass = sum(k * (hi ** (2 - a) - lo ** (2 - a)) / (2 - a) for (lo, hi, a), k in zip(_SEGMENTS, _KS))
    return mass / num


def luminosity_ref_lsun(m: float) -> float:
    """Main-sequence luminosity at the Sun's present evolutionary fraction (Lsun)."""
    if m < 0.43:
        return 0.23 * m ** 2.3
    if m < 2.0:
        return m ** 4.0
    if m < 55.0:
        return 1.4 * m ** 3.5
    return 32000.0 * m


def _fuel_gyr(m):
    return T_SUN_MS_GYR * m / luminosity_ref_lsun(m)


def _loglog(x, table):
    if x <= table[0][0]:
        return table[0][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            f = math.log(x / x0) / math.log(x1 / x0)
            return math.exp(math.log(y0) + f * math.log(y1 / y0))
    return table[-1][1]


def ms_lifetime_gyr(m: float) -> float:
    if m <= 7.0:
        return _fuel_gyr(m)
    if m >= 9.0:
        return _loglog(m, _MASSIVE_LIFETIMES_MYR) / 1000.0
    t7, t9 = _fuel_gyr(7.0), _MASSIVE_LIFETIMES_MYR[0][1] / 1000.0
    f = math.log(m / 7.0) / math.log(9.0 / 7.0)
    return math.exp(math.log(t7) + f * math.log(t9 / t7))


def gough_factor(frac_of_ms: float) -> float:
    t_rel = frac_of_ms * T_SUN_MS_GYR / T_SUN_AGE_GYR
    return 1.0 / (1.0 + 0.4 * (1.0 - t_rel))


def luminosity_lsun(m: float, age_gyr: float) -> float:
    t_ms = ms_lifetime_gyr(m)
    if age_gyr < 0 or age_gyr >= t_ms:
        return 0.0
    return luminosity_ref_lsun(m) * gough_factor(age_gyr / t_ms)


def remnant(m: float) -> tuple[str, float]:
    if m < 8.0:
        return "white_dwarf", min(m, 0.109 * m + 0.394)
    if m < 25.0:
        return "neutron_star", 1.4
    return "black_hole", max(5.0, 0.24 * m)

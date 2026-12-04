"""Stellar population approximations.

* ASTRO-IMF-01   Kroupa (2001) broken power-law IMF (established empirical fit;
                 universality debated). Brown dwarfs below 0.08 Msun are out of scope.
* ASTRO-MLR-01   Mass-luminosity relation: Eker et al. (2015) quadratic within
                 0.38-32 Msun (scatter 0.13 dex ignored; composition ignored);
                 power-law extrapolation outside that range.
* ASTRO-TMS-01   Lifetime t = 10 Gyr * M / L up to 5 Msun, log-log bridge to 9 Msun (calibrated only on the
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


# Eker et al. (2015) Table 4, quadratic MLR for 268 detached-binary main-sequence
# stars, 0.38 < M/Msun < 32: log L = -0.705 x^2 + 4.655 x - 0.025, x = log10 M,
# sigma = 0.130 dex. Checked against the paper text on 2026-12-04.
EKER_Q = (-0.705, 4.655, -0.025)
EKER_RANGE = (0.38, 32.0)
# Design: shift by -c (+0.025 dex) so the Sun, the one star measured directly, is 1 Lsun.
_SUN_SHIFT_DEX = -EKER_Q[2]
# Extrapolation slopes outside the calibrated range (design; not from Eker):
_LOW_SLOPE, _HIGH_SLOPE = 2.3, 1.0


def _eker_log(m: float) -> float:
    a, b, c = EKER_Q
    x = math.log10(m)
    return a * x * x + b * x + c + _SUN_SHIFT_DEX


def luminosity_ref_lsun(m: float) -> float:
    """Main-sequence luminosity at the Sun's present evolutionary fraction (Lsun).

    Rule ASTRO-MLR-01. Eker et al. (2015) quadratic within 0.38-32 Msun; outside,
    power laws (slope 2.3 below, 1.0 above) joined continuously at the range edges.
    """
    lo, hi = EKER_RANGE
    if m < lo:
        return 10 ** (_eker_log(lo) + _LOW_SLOPE * math.log10(m / lo))
    if m > hi:
        return 10 ** (_eker_log(hi) + _HIGH_SLOPE * math.log10(m / hi))
    return 10 ** _eker_log(m)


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


# Design: the fuel estimate is used up to _BRIDGE_LO; between it and the first table
# mass the two are joined log-log. With the Eker (2015) luminosities the fuel estimate
# reaches the 9 Msun table value already near 7 Msun, so the bridge starts at 5 Msun.
_BRIDGE_LO = 5.0


def ms_lifetime_gyr(m: float) -> float:
    m9 = _MASSIVE_LIFETIMES_MYR[0][0]
    if m <= _BRIDGE_LO:
        return _fuel_gyr(m)
    if m >= m9:
        return _loglog(m, _MASSIVE_LIFETIMES_MYR) / 1000.0
    t_lo, t9 = _fuel_gyr(_BRIDGE_LO), _MASSIVE_LIFETIMES_MYR[0][1] / 1000.0
    f = math.log(m / _BRIDGE_LO) / math.log(m9 / _BRIDGE_LO)
    return math.exp(math.log(t_lo) + f * math.log(t9 / t_lo))


def gough_factor(frac_of_ms: float) -> float:
    t_rel = frac_of_ms * T_SUN_MS_GYR / T_SUN_AGE_GYR
    return 1.0 / (1.0 + 0.4 * (1.0 - t_rel))


def luminosity_lsun(m: float, age_gyr: float) -> float:
    t_ms = ms_lifetime_gyr(m)
    if age_gyr < 0 or age_gyr >= t_ms:
        return 0.0
    return luminosity_ref_lsun(m) * gough_factor(age_gyr / t_ms)


# Kalirai et al. (2008) eq. in sect. 8: Mfinal = (0.109 +/- 0.007) Minitial + 0.394 +/- 0.025 Msun.
IFMR_SLOPE, IFMR_INTERCEPT_MSUN = 0.109, 0.394


def remnant(m: float) -> tuple[str, float]:
    if m < 8.0:
        return "white_dwarf", min(m, IFMR_SLOPE * m + IFMR_INTERCEPT_MSUN)
    if m < 25.0:
        return "neutron_star", 1.4
    return "black_hole", max(5.0, 0.24 * m)

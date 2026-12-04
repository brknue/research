"""Planetary energy balance at two levels of detail.

* CLIM-TEQ-01   Radiative equilibrium temperature (established physics).
* CLIM-EBM0-01  Zero-dimensional Budyko balance, OLR = A + B T (T in C), smoothed
                ice-albedo feedback. Coarse level of detail.
* CLIM-EBM1-01  One-dimensional latitude model with transport C (Tmean - T) and
                insolation distribution s(y) = 1 - 0.482 P2(y). Detailed level.

A=202 W m^-2, B=1.9 W m^-2 K^-1, C=3.04 W m^-2 K^-1, albedo 0.32 / 0.62,
T_ice = -10 C: the teaching parameter set of the Budyko-Sellers literature
(e.g. McGehee & Widiasih 2014). They describe Earth's present atmosphere;
applying them elsewhere is a design choice reported through ``validity``.
"""
from __future__ import annotations

import math

from ..units import SIGMA_SB

A_OLR, B_OLR, C_TRANSPORT = 202.0, 1.9, 3.04
ALB_WATER, ALB_ICE, T_ICE_C, S2 = 0.32, 0.62, -10.0, -0.482
HZ_INNER_S, HZ_OUTER_S = 1.04, 0.35          # rounded from Kopparapu et al. 2013
VALID_S_MIN, VALID_S_MAX = 0.80, 1.20


def t_eq_k(flux_w_m2: float, bond_albedo: float) -> float:
    return (flux_w_m2 * (1.0 - bond_albedo) / (4.0 * SIGMA_SB.v)) ** 0.25


def albedo_smooth(t_c: float) -> float:
    return ALB_WATER + (ALB_ICE - ALB_WATER) * 0.5 * (1.0 - math.tanh((t_c - T_ICE_C) / 2.0))


def validity(s_rel: float) -> str:
    if s_rel > HZ_INNER_S:
        return "beyond_runaway_limit"
    if s_rel < HZ_OUTER_S:
        return "beyond_max_greenhouse_limit"
    if VALID_S_MIN <= s_rel <= VALID_S_MAX:
        return "within_calibration"
    return "extrapolated"


def ebm0(flux_w_m2: float, t_prev_c: float = 15.0) -> float:
    q, t = flux_w_m2 / 4.0, t_prev_c
    for _ in range(2000):
        t_new = t + 0.3 * ((q * (1.0 - albedo_smooth(t)) - A_OLR) / B_OLR - t)
        if abs(t_new - t) < 1e-10:
            return t_new
        t = t_new
    return t


def ebm1(flux_w_m2: float, profile_c=None, bands: int = 30) -> dict:
    q = flux_w_m2 / 4.0
    ys = [(i + 0.5) / bands for i in range(bands)]
    sv = [1.0 + S2 * 0.5 * (3.0 * y * y - 1.0) for y in ys]
    T = list(profile_c) if profile_c and len(profile_c) == bands else [15.0] * bands
    for _ in range(4000):
        tbar = sum(T) / bands
        change = 0.0
        for i in range(bands):
            target = (q * sv[i] * (1.0 - albedo_smooth(T[i])) - A_OLR + C_TRANSPORT * tbar) / (B_OLR + C_TRANSPORT)
            new = T[i] + 0.5 * (target - T[i])
            change = max(change, abs(new - T[i]))
            T[i] = new
        if change < 1e-9:
            break
    ice = 1.0
    for y, t in zip(ys, T):
        if t < T_ICE_C:
            ice = y - 0.5 / bands
            break
    return {"mean_c": sum(T) / bands, "ice_line_sinlat": ice, "profile_c": T,
            "equator_c": T[0], "pole_c": T[-1]}

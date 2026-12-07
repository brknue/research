"""Planet radius from mass (rule ASTRO-MR-01): the mean of the probabilistic mass-radius relation of
Chen & Kipping (2017, ApJ 834, 17), Table 1.

A broken power law R = C M^S with segments that meet at the transition masses. Only the mean relation is
used; the paper's intrinsic scatter (4 % Terran, 14.6 % Neptunian, 7.4 % Jovian, fractional in radius) is
not drawn. Used for drawing planet sizes and the globe; no world rule depends on it.
"""
from __future__ import annotations

M_JUP_MEARTH = 317.83            # Jupiter's mass in Earth masses (established value)
C_TERRAN_REARTH = 1.008          # Table 1: power-law constant of Terran worlds, R in Earth radii
S_TERRAN, S_NEPTUNIAN, S_JOVIAN = 0.2790, 0.589, -0.044
T_TERRAN_NEPTUNIAN_MEARTH = 2.04
T_NEPTUNIAN_JOVIAN_MEARTH = 0.414 * M_JUP_MEARTH
# The Jovian-to-stellar transition (0.0800 solar masses) lies far above any planet the origins model makes.
MAX_MASS_MEARTH = 0.0800 * 332946.0


def _r_at_t1() -> float:
    return C_TERRAN_REARTH * T_TERRAN_NEPTUNIAN_MEARTH ** S_TERRAN


def _r_at_t2() -> float:
    return _r_at_t1() * (T_NEPTUNIAN_JOVIAN_MEARTH / T_TERRAN_NEPTUNIAN_MEARTH) ** S_NEPTUNIAN


def world_class(mass_mearth: float) -> str:
    """Chen & Kipping's class names: Terran, Neptunian or Jovian."""
    if mass_mearth < T_TERRAN_NEPTUNIAN_MEARTH:
        return "terran"
    if mass_mearth < T_NEPTUNIAN_JOVIAN_MEARTH:
        return "neptunian"
    return "jovian"


def radius_rearth(mass_mearth: float) -> float:
    """Mean radius in Earth radii for a planet of the given mass in Earth masses."""
    if not (mass_mearth > 0.0) or mass_mearth > MAX_MASS_MEARTH:
        raise ValueError(f"mass outside the planetary range of the relation: {mass_mearth}")
    if mass_mearth < T_TERRAN_NEPTUNIAN_MEARTH:
        return C_TERRAN_REARTH * mass_mearth ** S_TERRAN
    if mass_mearth < T_NEPTUNIAN_JOVIAN_MEARTH:
        return _r_at_t1() * (mass_mearth / T_TERRAN_NEPTUNIAN_MEARTH) ** S_NEPTUNIAN
    return _r_at_t2() * (mass_mearth / T_NEPTUNIAN_JOVIAN_MEARTH) ** S_JOVIAN

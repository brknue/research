"""Explicit units (rule SIM-UNITS-01).

Two conventions, both tested:

1. ``Q`` carries a dimension vector (mass, length, time, temperature) and
   refuses to add or compare quantities of different dimension. Astrophysical
   interfaces and conservation budgets use it.
2. Hot loops use floats whose names end in a unit suffix (``mass_msun``,
   ``dist_m``, ``lum_cd_m2``, ``t_min``). Conversions use only the constants
   here.

Sources for each constant are in research/evidence.toml (PHYS-CONST-01).
"""
from __future__ import annotations

import math

_DIM_NAMES = ("kg", "m", "s", "K")


class DimensionError(TypeError):
    pass


class Q:
    __slots__ = ("v", "d")

    def __init__(self, value: float, dim=(0, 0, 0, 0)):
        self.v = float(value)
        self.d = tuple(float(x) for x in dim)

    def _same(self, o):
        if not isinstance(o, Q):
            raise DimensionError(f"cannot combine Q with {type(o).__name__}")
        if self.d != o.d:
            raise DimensionError(f"dimension mismatch: {self.unit()} vs {o.unit()}")

    def __add__(self, o):
        self._same(o)
        return Q(self.v + o.v, self.d)

    def __sub__(self, o):
        self._same(o)
        return Q(self.v - o.v, self.d)

    def __mul__(self, o):
        if isinstance(o, Q):
            return Q(self.v * o.v, tuple(a + b for a, b in zip(self.d, o.d)))
        return Q(self.v * o, self.d)

    __rmul__ = __mul__

    def __truediv__(self, o):
        if isinstance(o, Q):
            return Q(self.v / o.v, tuple(a - b for a, b in zip(self.d, o.d)))
        return Q(self.v / o, self.d)

    def __pow__(self, p):
        return Q(self.v ** p, tuple(a * p for a in self.d))

    def __lt__(self, o):
        self._same(o)
        return self.v < o.v

    def __eq__(self, o):
        return isinstance(o, Q) and self.d == o.d and self.v == o.v

    def __hash__(self):
        return hash((self.v, self.d))

    def sqrt(self):
        return self ** 0.5

    def to(self, unit: "Q") -> float:
        self._same(unit)
        return self.v / unit.v

    def unit(self) -> str:
        return " ".join(f"{n}^{p:g}" for n, p in zip(_DIM_NAMES, self.d) if p) or "1"

    def __repr__(self):
        return f"Q({self.v!r}, {self.unit()})"


kg = Q(1, (1, 0, 0, 0))
m = Q(1, (0, 1, 0, 0))
s = Q(1, (0, 0, 1, 0))
K = Q(1, (0, 0, 0, 1))
J = kg * m ** 2 / s ** 2
W = J / s

G = Q(6.67430e-11, (-1, 3, -2, 0))            # CODATA 2018
C_LIGHT = Q(299792458.0, (0, 1, -1, 0))        # exact
SIGMA_SB = Q(5.670374419e-8, (1, 0, -3, -4))   # exact in the 2019 SI
AU = 149597870700.0 * m                        # exact, IAU 2012 B2
PC = 3.0856775814913673e16 * m                 # exact, IAU 2015 B2
DAY = 86400.0 * s
YEAR = 365.25 * DAY                            # Julian year
MYR = 1e6 * YEAR
GYR = 1e9 * YEAR
GM_SUN = Q(1.32712440018e20, (0, 3, -2, 0))    # IERS Conventions 2010 (TDB)
GM_EARTH = Q(3.986004418e14, (0, 3, -2, 0))    # IERS Conventions 2010
GM_MOON = Q(4.9028000661e12, (0, 3, -2, 0))    # IERS Conventions 2010
L_SUN = 3.828e26 * W                           # IAU 2015 B3 nominal
M_SUN = Q(GM_SUN.v / G.v, (1, 0, 0, 0))
S_EARTH = 1360.8 * W / m ** 2                  # Kopp & Lean 2011, solar minimum
SIDEREAL_YEAR_DAYS = 365.256363004             # Astronomical Almanac, J2000.0
M_H = 1.6735575e-27 * kg
LUMINOUS_EFFICACY_SUN_LM_W = 93.0              # approx. for the solar spectrum (design value)


def free_fall_time(rho: Q) -> Q:
    """t_ff = sqrt(3 pi / (32 G rho))."""
    return (Q(3 * math.pi / 32) / (G * rho)).sqrt()

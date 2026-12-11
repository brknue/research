"""From the star to the light on a street (rules ASTRO-KEPLER-02, SKY-ELEV-01,
SKY-ILLUM-01, SKY-CLOUD-01, SKY-TWILIGHT-01).

Chain of state updates:
  stellar luminosity (stars.py)  ->  orbital position (Kepler's equation)
  -> star-planet distance and declination (obliquity)  -> solar elevation at
  the settlement's latitude and local solar time -> horizontal illuminance
  (clear-sky attenuation by air mass, cloud reduction, twilight floor)
  -> luminance of surfaces (Lambertian) used by vision.py.

Known simplifications (docs/PHYSICS_COVERAGE.md): equation of time ignored
(local mean time = solar time); refraction ignored; moonlight not modeled;
twilight illuminance is a log-linear table of approximate values with a
recorded research gap.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict

from ..units import L_SUN, AU, LUMINOUS_EFFICACY_SUN_LM_W
from . import stars
from .orbits import solve_kepler, kepler_period_s

# Approximate clear-sky horizontal illuminance during twilight (solar elevation
# in degrees -> lux). The -6 and -12 deg rows agree with measured values (Hänel et al. 2018,
# Table 2); the others are order-of-magnitude values. See research entry SKY-TWILIGHT-01.
TWILIGHT_TABLE = [(-18.0, 0.001), (-12.0, 0.008), (-9.0, 0.3), (-6.0, 3.0),
                  (-3.0, 30.0), (0.0, 200.0)]
NIGHT_FLOOR_LUX = 0.001

# Moonlight (ASTRO-MOON-01). The planet is assumed to have one moon like Earth's (an assumption, not derived from
# origins). Its brightness by phase angle follows the magnitude law in Krisciunas & Schaefer (1991), and its light
# reaches the ground through the same atmosphere and clouds as starlight.
MOON_SYNODIC_DAYS = 29.530589          # Earth's Moon
MOON_NEW_DAY = 0.0                     # days after the calendar epoch of a new moon (design)
LUX_PER_FOOTCANDLE = 10.764


@dataclass
class StarSystem:
    star_mass_msun: float = 1.0
    star_age_gyr: float = 4.57
    a_au: float = 1.0
    e: float = 0.0167
    obliquity_deg: float = 23.44
    lon_perihelion_deg: float = 282.94   # geocentric longitude of the star at perihelion
    perihelion_day: float = 3.0          # days after the calendar epoch
    solar_day_min: int = 1440
    latitude_deg: float = 45.0
    gm_m3s2: float = 1.32712440018e20 + 3.986004418e14 + 4.9028000661e12

    def to_dict(self):
        return asdict(self)

    def luminosity_w(self) -> float:
        return stars.luminosity_lsun(self.star_mass_msun, self.star_age_gyr) * L_SUN.v

    def year_days(self) -> float:
        return kepler_period_s(self.a_au * AU.v, self.gm_m3s2) / 86400.0


def star_position(sys: StarSystem, t_min: int) -> dict:
    """Distance, ecliptic longitude and declination of the star at time t."""
    days = t_min / 1440.0
    M = 2.0 * math.pi * ((days - sys.perihelion_day) / sys.year_days() % 1.0)
    E = solve_kepler(M, sys.e)
    nu = 2.0 * math.atan2(math.sqrt(1 + sys.e) * math.sin(E / 2), math.sqrt(1 - sys.e) * math.cos(E / 2))
    r_au = sys.a_au * (1.0 - sys.e * math.cos(E))
    lam = nu + math.radians(sys.lon_perihelion_deg)
    dec = math.asin(math.sin(math.radians(sys.obliquity_deg)) * math.sin(lam))
    return {"r_au": r_au, "lambda_rad": lam % (2 * math.pi), "dec_rad": dec}


def solar_elevation_deg(sys: StarSystem, t_min: int) -> float:
    pos = star_position(sys, t_min)
    frac = (t_min % sys.solar_day_min) / sys.solar_day_min
    h = 2.0 * math.pi * (frac - 0.5)
    phi = math.radians(sys.latitude_deg)
    s = math.sin(phi) * math.sin(pos["dec_rad"]) + math.cos(phi) * math.cos(pos["dec_rad"]) * math.cos(h)
    return math.degrees(math.asin(max(-1.0, min(1.0, s))))


def moon_state(sys: StarSystem, t_min: int) -> dict:
    """ASTRO-MOON-01: the moon's elongation from the star, phase angle, elevation and the illuminance it gives on
    the ground under a clear sky. The moon is taken to move on the ecliptic (its orbital tilt is ignored)."""
    days = t_min / 1440.0
    psi = 2.0 * math.pi * (((days - MOON_NEW_DAY) / MOON_SYNODIC_DAYS) % 1.0)     # elongation, 0 at new moon
    alpha = abs(180.0 - math.degrees(psi))                                          # phase angle, 0 at full moon
    lam = star_position(sys, t_min)["lambda_rad"] + psi
    dec = math.asin(math.sin(math.radians(sys.obliquity_deg)) * math.sin(lam))
    frac = (t_min % sys.solar_day_min) / sys.solar_day_min
    h = 2.0 * math.pi * (frac - 0.5) - psi                                         # the moon lags the star by psi
    phi = math.radians(sys.latitude_deg)
    sin_el = math.sin(phi) * math.sin(dec) + math.cos(phi) * math.cos(dec) * math.cos(h)
    elev = math.degrees(math.asin(max(-1.0, min(1.0, sin_el))))
    mag = -12.73 + 0.026 * alpha + 4e-9 * alpha ** 4                                # K&S 1991, Allen's law
    e_normal = 10 ** (-0.4 * (mag + 16.57)) * LUX_PER_FOOTCANDLE                    # K&S 1991 eq. 8 (footcandles)
    lux = e_normal * math.sin(math.radians(elev)) * 0.7 ** (air_mass(elev) ** 0.678) if elev > 0 else 0.0
    return {"elongation_deg": math.degrees(psi), "phase_angle_deg": alpha,
            "illuminated_fraction": (1.0 + math.cos(math.radians(alpha))) / 2.0, "elev_deg": elev,
            "dec_deg": math.degrees(dec), "e_normal_lux": e_normal,
            "magnitude": mag, "lux": lux}


def air_mass(elev_deg: float) -> float:
    """Kasten & Young (1989) relative optical air mass."""
    z = 90.0 - elev_deg
    return 1.0 / (math.cos(math.radians(z)) + 0.50572 * (96.07995 - z) ** -1.6364)


def clear_sky_lux(lum_w: float, r_au: float, elev_deg: float) -> float:
    """Global horizontal illuminance for the sun above 2 degrees.

    Extraterrestrial flux from the star's luminosity and distance; direct-beam
    transmission 0.7^(AM^0.678) (Meinel & Meinel 1976); diffuse sky taken as
    10 percent of the beam (design value).
    """
    flux = lum_w / (4.0 * math.pi * (r_au * AU.v) ** 2)
    e0 = flux * LUMINOUS_EFFICACY_SUN_LM_W
    tau = 0.7 ** (air_mass(elev_deg) ** 0.678)
    return e0 * math.sin(math.radians(elev_deg)) * tau * 1.10


def _twilight(elev):
    if elev <= TWILIGHT_TABLE[0][0]:
        return NIGHT_FLOOR_LUX
    for (x0, y0), (x1, y1) in zip(TWILIGHT_TABLE, TWILIGHT_TABLE[1:]):
        if elev <= x1:
            f = (elev - x0) / (x1 - x0)
            return 10 ** (math.log10(y0) + f * (math.log10(y1) - math.log10(y0)))
    return TWILIGHT_TABLE[-1][1]


def cloud_factor(cloud_fraction: float) -> float:
    """Kasten & Czeplak (1980): G / G_clear = 1 - 0.75 N^3.4 (N cloud fraction 0..1)."""
    return 1.0 - 0.75 * max(0.0, min(1.0, cloud_fraction)) ** 3.4


def outdoor_lux(sys: StarSystem, t_min: int, cloud_fraction: float, lum_w: float | None = None) -> dict:
    lum = sys.luminosity_w() if lum_w is None else lum_w
    pos = star_position(sys, t_min)
    elev = solar_elevation_deg(sys, t_min)
    if elev >= 2.0:
        lux = clear_sky_lux(lum, pos["r_au"], elev)
    elif elev <= 0.0:
        lux = _twilight(elev)
    else:
        a, b = math.log10(_twilight(0.0)), math.log10(clear_sky_lux(lum, pos["r_au"], 2.0))
        lux = 10 ** (a + (b - a) * elev / 2.0)
    moon = moon_state(sys, t_min)
    lux = max(NIGHT_FLOOR_LUX, (lux + moon["lux"]) * cloud_factor(cloud_fraction))     # ASTRO-MOON-01
    return {"lux": lux, "elev_deg": elev, "r_au": pos["r_au"], "dec_deg": math.degrees(pos["dec_rad"]),
            "moon_lux": moon["lux"], "moon_phase_angle_deg": moon["phase_angle_deg"]}


def surface_luminance_cd_m2(illuminance_lux: float, reflectance: float) -> float:
    """Lambertian surface: L = E rho / pi."""
    return illuminance_lux * reflectance / math.pi


def day_length_hours(sys: StarSystem, t_min: int) -> float:
    dec = star_position(sys, t_min)["dec_rad"]
    x = -math.tan(math.radians(sys.latitude_deg)) * math.tan(dec)
    if x <= -1:
        return 24.0
    if x >= 1:
        return 0.0
    return 24.0 * math.acos(x) / math.pi


def sun_vector_enu(sys: StarSystem, t_min: int) -> tuple[float, float, float]:
    """Unit vector towards the star in local east-north-up coordinates."""
    dec = star_position(sys, t_min)["dec_rad"]
    frac = (t_min % sys.solar_day_min) / sys.solar_day_min
    h = 2.0 * math.pi * (frac - 0.5)
    phi = math.radians(sys.latitude_deg)
    e = -math.cos(dec) * math.sin(h)
    n = math.sin(dec) * math.cos(phi) - math.cos(dec) * math.cos(h) * math.sin(phi)
    u = math.sin(phi) * math.sin(dec) + math.cos(phi) * math.cos(dec) * math.cos(h)
    return e, n, u

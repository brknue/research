"""Vision: optics and task-specific visual performance (rules VIS-*).

Every quantity an inhabitant's eyes receive is computed from world state:
distance (m), target detail size (m), target contrast, surface luminance
(cd/m^2, from sky.py illuminance), viewing time and the eye's own parameters.
The result is a per-task probability with all intermediate terms exposed, so
the observatory can show *why* a face was or was not recognised.

Mechanisms and their status (research/evidence.toml):

VIS-DEFOCUS-01  Geometric optics. Accommodation demand for an object at d is
                1/d dioptres; an uncorrected spherical error R (myopia < 0)
                leaves defocus |demand + R_eff| beyond what accommodation
                covers. Blur-circle angle = pupil diameter (m) x defocus (D).
                ESTABLISHED physics; the mapping blur -> acuity loss uses a
                factor K_BLUR = 0.2 that is a DESIGN CALIBRATION to clinical
                rules of thumb (about 1 D of myopia -> roughly 6/12-6/18).
VIS-ACCOM-01    Accommodation amplitude falls with age (Duane's data; the
                Hofstetter (1947) average 18.5 - 0.30 x age, floor 0.5 D). ESTABLISHED
                average; individual scale factor per eye.
VIS-PUPIL-01    Pupil diameter vs luminance: Moon & Spencer (1945) formula as
                reviewed by Watson & Yellott (2012). ESTABLISHED average; age
                reduces it (pupil_scale, design value).
VIS-LOWLUM-01   Neural acuity worsens at low luminance: +0.3 logMAR per decade
                below 10 cd/m^2 (SIMPLIFIED approximation of classic data;
                numeric check pending).
VIS-CONTRAST-01 Contrast threshold rises at low luminance (Weber region above
                ~1 cd/m^2, square-root region below; SIMPLIFIED).
VIS-TASK-01     Task detail sizes: face identity needs ~8 cycles across the
                face width (Näsänen 1999; Costen et al. 1996), letters need
                1/5 of letter height (Snellen convention). Psychometric slopes
                are DESIGN values.
VIS-BINOC-01    Binocular performance = better eye (binocular summation ignored).

These are probabilities of success, not images. Any image the observatory
shows is labelled as a model approximation.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict

K_BLUR = 0.2
ARCMIN_PER_RAD = 180.0 * 60.0 / math.pi

# Target detail sizes (m) and typical Weber contrasts.
FACE_WIDTH_M = 0.15
FACE_DETAIL_M = FACE_WIDTH_M / 16.0       # half-period of 8 cycles per face width
FACE_CONTRAST = 0.25
BODY_DETAIL_M = 0.45
APPEARANCE_DETAIL_M = 0.20                # coat colour / lightness, gait outline


@dataclass
class Eye:
    refraction_d: float = 0.0          # spherical equivalent (myopia negative)
    base_mar_arcmin: float = 1.0       # best-corrected neural resolution
    contrast_factor: float = 1.0       # 1 = typical adult contrast sensitivity
    glare_factor: float = 1.0          # >1 = more veiling glare (e.g. lens opacity)
    accommodation_scale: float = 1.0
    field_deg: float = 90.0            # half-width of useful visual field
    color_ok: bool = True
    functional: bool = True            # False: no useful pattern vision in this eye
    light_perception: bool = True

    def to_dict(self):
        return asdict(self)


@dataclass
class Lens:
    power_d: float = 0.0               # spectacle lens power for this eye
    scratch: float = 0.0               # 0..1, scatters light -> lowers contrast
    fit_error_d: float = 0.0           # residual error from poor fit / wrong strength


def accommodation_amplitude_d(age_years: float, scale: float = 1.0) -> float:
    return max(0.5, (18.5 - 0.30 * age_years)) * scale


def pupil_diameter_mm(lum_cd_m2: float, pupil_scale: float = 1.0) -> float:
    L = max(lum_cd_m2, 1e-6)
    d = 4.9 - 3.0 * math.tanh(0.4 * math.log10(L))
    return max(1.5, min(8.0, d * pupil_scale))


def defocus_d(eye: Eye, lens: Lens | None, dist_m: float, age_years: float) -> float:
    r_eff = eye.refraction_d - (lens.power_d if lens else 0.0) + (lens.fit_error_d if lens else 0.0)
    demand = 1.0 / max(dist_m, 0.05) + r_eff       # accommodation required
    if demand < 0:
        return -demand                              # cannot relax beyond far point
    return max(0.0, demand - accommodation_amplitude_d(age_years, eye.accommodation_scale))


def neural_mar_arcmin(eye: Eye, lum_cd_m2: float) -> float:
    L = max(lum_cd_m2, 1e-6)
    dlog = 0.0 if L >= 10.0 else min(1.6, 0.3 * (1.0 - math.log10(L)))
    return eye.base_mar_arcmin * 10 ** dlog


def contrast_threshold(eye: Eye, lum_cd_m2: float) -> float:
    L = max(lum_cd_m2, 1e-6)
    ct = 0.01 * (1.0 + math.sqrt(1.0 / L))
    return ct / max(eye.contrast_factor, 1e-3)


def _logistic(x: float) -> float:
    if x > 40:
        return 1.0
    if x < -40:
        return 0.0
    return 1.0 / (1.0 + math.exp(-x))


def eye_task(eye: Eye, lens: Lens | None, *, age_years: float, detail_m: float, dist_m: float,
             contrast: float, lum_cd_m2: float, glare_cd_m2: float = 0.0, view_s: float = 2.0,
             eccentricity_deg: float = 0.0, pupil_scale: float = 1.0, needs_color: bool = False) -> dict:
    """Probability that one eye resolves a detail at a given contrast. Returns all terms."""
    out = {"p": 0.0, "reason": ""}
    if not eye.functional:
        out["reason"] = "no pattern vision in this eye"
        return out
    if eccentricity_deg > eye.field_deg:
        out["reason"] = "outside visual field"
        return out
    pupil = pupil_diameter_mm(lum_cd_m2, pupil_scale)
    dfc = defocus_d(eye, lens, dist_m, age_years)
    blur_arcmin = (pupil / 1000.0) * dfc * ARCMIN_PER_RAD
    mar_n = neural_mar_arcmin(eye, lum_cd_m2) * (1.0 + 0.02 * eccentricity_deg)
    mar = math.sqrt(mar_n ** 2 + (K_BLUR * blur_arcmin) ** 2)
    detail_arcmin = detail_m / dist_m * ARCMIN_PER_RAD
    p_res = _logistic(math.log10(detail_arcmin / mar) / 0.05)
    scatter = (lens.scratch * 0.6) if lens else 0.0
    veil = glare_cd_m2 * eye.glare_factor * 0.1
    c_eff = contrast * (1.0 - scatter) * lum_cd_m2 / (lum_cd_m2 + veil + 1e-12)
    ct = contrast_threshold(eye, lum_cd_m2)
    # Blur also lowers retinal contrast of fine detail; captured in p_res.
    p_con = _logistic(math.log10(max(c_eff, 1e-9) / ct) / 0.1)
    p_time = 1.0 - math.exp(-view_s / 0.4)
    p_col = 1.0 if not needs_color else (_logistic(math.log10(max(lum_cd_m2, 1e-9) / 0.1) / 0.2) if eye.color_ok else 0.15)
    out.update({"p": p_res * p_con * p_time * p_col, "p_resolution": p_res, "p_contrast": p_con,
                "p_time": p_time, "p_color": p_col, "pupil_mm": pupil, "defocus_d": dfc,
                "blur_arcmin": blur_arcmin, "neural_mar_arcmin": mar_n, "mar_arcmin": mar,
                "logmar": math.log10(mar), "detail_arcmin": detail_arcmin,
                "effective_contrast": c_eff, "contrast_threshold": ct})
    return out


def binocular_task(eyes: list[Eye], lenses: list[Lens | None] | None, **kw) -> dict:
    lenses = lenses or [None] * len(eyes)
    results = [eye_task(e, l, **kw) for e, l in zip(eyes, lenses)]
    best = max(range(len(results)), key=lambda i: results[i]["p"])
    r = dict(results[best])
    r["eye_used"] = best
    r["per_eye_p"] = [x["p"] for x in results]
    return r


def sign_letter_detail_m(letter_height_m: float) -> float:
    return letter_height_m / 5.0


def light_perceived(eyes: list[Eye], lum_cd_m2: float) -> bool:
    """Whether any light reaches awareness (relevant for people without pattern vision)."""
    return any((e.functional or e.light_perception) for e in eyes) and lum_cd_m2 > 0.0005

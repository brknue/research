"""Sky light, vision and hearing: the sensory chain."""
import math
import unittest

from worldsim.astro import sky
from worldsim.world import vision as V
from worldsim.world.hearing import Ears, speech_task, level_at


class TestSky(unittest.TestCase):
    def test_noon_elevation_follows_declination(self):
        """Rules: SKY-ELEV-01, ASTRO-KEPLER-02. At latitude 45 the noon elevation is
        90 - 45 + declination (within 0.6 degrees, the equation of time is not modelled)."""
        s = sky.StarSystem()
        for day in (80, 172, 266, 355):
            t = day * 1440 + 12 * 60
            dec = math.degrees(sky.star_position(s, t)["dec_rad"])
            self.assertAlmostEqual(sky.solar_elevation_deg(s, t), 45 + dec, delta=0.6)
        self.assertTrue(22.5 < math.degrees(sky.star_position(s, 172 * 1440)["dec_rad"]) < 23.5)

    def test_air_mass_and_daylight(self):
        """Rules: SKY-ILLUM-01. Kasten-Young air mass is 1 at the zenith and about 2 at 30
        degrees; clear-sky noon illuminance in midsummer lies between 60000 and 130000 lux."""
        self.assertAlmostEqual(sky.air_mass(90.0), 1.0, delta=0.002)
        self.assertAlmostEqual(sky.air_mass(30.0), 1.995, delta=0.01)
        s = sky.StarSystem()
        noon = sky.outdoor_lux(s, 172 * 1440 + 12 * 60, 0.0)["lux"]
        self.assertTrue(60000 < noon < 130000, noon)

    def test_twilight_is_monotone_and_floored(self):
        """Rules: SKY-TWILIGHT-01. Light falls monotonically from sunset into night and never
        drops below the documented night floor."""
        s = sky.StarSystem()
        day = 172
        vals = [sky.outdoor_lux(s, day * 1440 + m, 0.0)["lux"] for m in range(18 * 60, 24 * 60, 5)]
        self.assertTrue(all(a >= b for a, b in zip(vals, vals[1:])))
        self.assertGreaterEqual(min(vals), sky.NIGHT_FLOOR_LUX)

    def test_twilight_consistent_with_patat_2006(self):
        """Rules: SKY-TWILIGHT-01. Partial validation against Patat et al. (2006) Table 1, V band:
        zenith sky mu_V = 11.84 + 1.518 (z - 95) - 0.057 (z - 95)^2 mag/arcsec^2, Sun zenith
        distance z = 95-105 deg. With L = 10.8e4 * 10^(-0.4 mu) cd/m^2, pi * L is a LOWER bound on
        horizontal illuminance (the twilight sky is brighter towards the Sun than at the zenith).
        The table must lie between that bound and 10 times it, and its mean decline over 5-10 deg
        depression must be within 30 percent of Patat's 1.14 mag/deg (0.456 dex/deg)."""
        def bound(dep):
            mu = 11.84 + 1.518 * (dep - 5) - 0.057 * (dep - 5) ** 2
            return math.pi * 10.8e4 * 10 ** (-0.4 * mu)
        for dep in range(5, 16):
            e = sky._twilight(-dep)
            self.assertGreaterEqual(e, bound(dep), dep)
            self.assertLessEqual(e, 10 * bound(dep), dep)
        rate = math.log10(sky._twilight(-5.0) / sky._twilight(-10.0)) / 5.0
        self.assertLess(abs(rate - 0.456) / 0.456, 0.30)

    def test_twilight_matches_measured_horizontal_illuminance(self):
        """Rules: SKY-TWILIGHT-01. Haenel et al. (2018) Table 2, clear sky, cosine-corrected surface illuminance:
        3.4 lux at the end of civil twilight (Sun 6 deg below the horizon) and 8.1 mlux at the end of nautical
        twilight (12 deg); a natural starlit night gives 0.6-0.9 mlux. The table must be within 25 percent of the
        two twilight values, and the night floor within a factor of 2 of the starlit range; the table meets the floor without a step."""
        for elev, measured in ((-6.0, 3.4), (-12.0, 0.0081)):
            ratio = sky._twilight(elev) / measured
            self.assertLess(abs(math.log(ratio)), math.log(1.25), (elev, ratio))
        self.assertGreaterEqual(sky.NIGHT_FLOOR_LUX, 0.0006 / 2)
        self.assertLessEqual(sky.NIGHT_FLOOR_LUX, 0.0009 * 2)
        self.assertLessEqual(sky._twilight(-30.0), 0.0009 * 2)
        self.assertEqual(sky.TWILIGHT_TABLE[0][1], sky.NIGHT_FLOOR_LUX)   # no step where twilight meets night

    def test_cloud_factor(self):
        """Rules: SKY-CLOUD-01. Kasten-Czeplak: 1 - 0.75 N^3.4; overcast leaves 25 percent."""
        self.assertAlmostEqual(sky.cloud_factor(0.0), 1.0)
        self.assertAlmostEqual(sky.cloud_factor(1.0), 0.25)
        self.assertAlmostEqual(sky.cloud_factor(0.5), 1 - 0.75 * 0.5 ** 3.4)


def read_sign(eye_refr, lens_power, dist, lux, age=34):
    eyes = [V.Eye(refraction_d=eye_refr)]
    lenses = [V.Lens(power_d=lens_power)] if lens_power is not None else None
    return V.binocular_task(eyes, lenses, age_years=age, detail_m=V.sign_letter_detail_m(0.05), dist_m=dist,
                            contrast=0.7, lum_cd_m2=sky.surface_luminance_cd_m2(lux, 0.7))["p"]


class TestVision(unittest.TestCase):
    def test_sign_readability_distance_light_correction(self):
        """Rules: VIS-TASK-01, VIS-DEFOCUS-01, VIS-LOWLUM-01. A 5 cm sign: a -2.5 D myope
        reads it at 3 m in daylight, not at 20 m; glasses restore 20 m in daylight; dim light
        (2 lux) makes it harder even with glasses; the same at 20 m for a typical eye."""
        self.assertGreater(read_sign(-2.5, None, 3, 10000), 0.9)
        self.assertLess(read_sign(-2.5, None, 20, 10000), 0.05)
        self.assertGreater(read_sign(-2.5, -2.5, 20, 10000), 0.9)
        self.assertLess(read_sign(-2.5, -2.5, 20, 2), read_sign(-2.5, -2.5, 20, 10000) - 0.3)
        self.assertGreater(read_sign(0.0, None, 20, 10000), 0.9)
        # monotone in distance
        ps = [read_sign(-2.5, None, d, 10000) for d in (2, 4, 6, 8, 12, 16)]
        self.assertTrue(all(a >= b for a, b in zip(ps, ps[1:])))

    def test_louder_speech_does_not_change_acuity(self):
        """Rules: VIS-TASK-01, AUD-SPEECH-01, AUD-VOICEID-01. Vision terms take no input from
        sound: the same face task gives the same probability whatever anyone says, while a
        louder voice raises voice identification."""
        eyes = [V.Eye(refraction_d=-2.5)]
        kw = dict(age_years=34, detail_m=V.FACE_DETAIL_M, dist_m=15, contrast=V.FACE_CONTRAST, lum_cd_m2=5.0)
        p1 = V.binocular_task(eyes, None, **kw)["p"]
        quiet = speech_task(Ears(), effort="normal", dist_m=15, noise_db=50, familiarity=0.9)["p_voice_id"]
        loud = speech_task(Ears(), effort="loud", dist_m=15, noise_db=50, familiarity=0.9)["p_voice_id"]
        p2 = V.binocular_task(eyes, None, **kw)["p"]
        self.assertEqual(p1, p2)
        self.assertGreater(loud, quiet + 0.3)

    def test_moving_closer_helps_myope_not_contrast_limited_cataract(self):
        """Rules: VIS-DEFOCUS-01, VIS-CONTRAST-01. Moving from 12 m to 3 m: the blur-limited
        myope gains a lot; for an eye with reduced contrast sensitivity and glare (lens
        opacity) facing low sun, the contrast term does not depend on distance, so the gain
        is small and identification stays unlikely. Conditions: face luminance 0.5 cd/m^2
        (dusk), veiling source 30 cd/m^2 (low sun facing the observer)."""
        lum, glare = 0.5, 30.0
        my = [V.Eye(refraction_d=-2.5)]
        cat = [V.Eye(refraction_d=0.5, contrast_factor=0.45, glare_factor=2.5)]
        f = lambda eyes, d: V.binocular_task(eyes, None, age_years=68, detail_m=V.FACE_DETAIL_M, dist_m=d,
                                             contrast=V.FACE_CONTRAST, lum_cd_m2=lum, glare_cd_m2=glare)
        gain_my = f(my, 3)["p"] - f(my, 12)["p"]
        gain_cat = f(cat, 3)["p"] - f(cat, 12)["p"]
        self.assertEqual(f(cat, 3)["p_contrast"], f(cat, 12)["p_contrast"])
        self.assertLess(f(cat, 3)["p"], 0.2)
        self.assertLess(f(cat, 3)["p_contrast"], f(cat, 3)["p_resolution"])   # contrast is the limit
        self.assertGreater(gain_my, gain_cat)

    def test_presbyopia_near_task(self):
        """Rules: VIS-ACCOM-01. Validation against open data: Anderson et al. (2008,
        PMC2730890) pooled objective amplitudes, ages 3-70, sigmoid
        y = 7.083 / (1 + e^(0.2031 (age - 36.2) - 0.6109)). Hofstetter's push-up formula
        (18.5 - 0.30 age) overstates the optical amplitude (11.0 D at 25, against 6.6 D
        objective) and fails. A 25-year-old focuses 0.4 m; a 68-year-old needs a +2.5 D add."""
        for age in (10, 25, 36.2, 45, 55, 68):
            y = 7.083 / (1 + math.exp(0.2031 * (age - 36.2) - 0.6109))
            self.assertAlmostEqual(V.accommodation_amplitude_d(age), y, places=6)
        self.assertEqual(V.defocus_d(V.Eye(), None, 0.4, 25), 0.0)
        self.assertGreater(V.defocus_d(V.Eye(), None, 0.4, 68), 2.4)
        self.assertLess(V.defocus_d(V.Eye(), V.Lens(power_d=2.5), 0.4, 68), 0.05)

    def test_myopic_blur_slope_matches_cleere(self):
        """Rules: VIS-DEFOCUS-01. Validation against open data: Kleinstein et al. 2021 (CLEERE, 2,212
        children, PMC7789395) report MAR worse by about 0.5 arcmin per 0.30-0.40 D of myopia,
        i.e. 1.25-1.67 arcmin/D, on a high-contrast chart at 10-19 ft. Chart luminance is not
        stated; at an assumed 100 cd/m^2 the model slope between -1 and -3 D must lie in that
        range. K_BLUR = 0.2 gave 1.90 and fails."""
        def mar(R):
            return V.eye_task(V.Eye(refraction_d=R), None, age_years=10, detail_m=0.001,
                                   dist_m=4.0, contrast=0.9, lum_cd_m2=100.0)["mar_arcmin"]
        slope = (mar(-3.0) - mar(-1.0)) / 2.0
        self.assertGreaterEqual(slope, 1.25)
        self.assertLessEqual(slope, 1.67)

    def test_pupil_formula(self):
        """Rules: VIS-PUPIL-01. Validation against open data: Guillon et al. (2016, PMC5006796),
        304 adults aged 18-78 (mean 39.5), overall mean pupil 2.73 mm at 250 cd/m^2, 3.51 mm at
        50 cd/m^2 and 5.76 mm at 2.5 cd/m^2. The model must be within 0.1 mm of each. The
        Moon & Spencer constants (4.9, 3) gave 4.43 mm at 2.5 cd/m^2 and fail. Pupils shrink
        monotonically with luminance and stay within 1.5-8 mm outside the measured range."""
        for lum, d in ((250.0, 2.73), (50.0, 3.51), (2.5, 5.76)):
            self.assertAlmostEqual(V.pupil_diameter_mm(lum), d, delta=0.1)
        ds = [V.pupil_diameter_mm(L) for L in (0.001, 0.1, 10, 1000, 1e5)]
        self.assertTrue(all(a >= b for a, b in zip(ds, ds[1:])))
        self.assertTrue(all(1.5 <= x <= 8.0 for x in ds))

    def test_binocular_uses_better_eye(self):
        """Rules: VIS-BINOC-01. One non-functional eye does not reduce performance."""
        kw = dict(age_years=30, detail_m=V.FACE_DETAIL_M, dist_m=8, contrast=0.25, lum_cd_m2=50)
        both = V.binocular_task([V.Eye(), V.Eye()], None, **kw)["p"]
        one = V.binocular_task([V.Eye(functional=False), V.Eye()], None, **kw)
        self.assertEqual(both, one["p"])
        self.assertEqual(one["eye_used"], 1)


class TestHearing(unittest.TestCase):
    def test_inverse_square_spreading(self):
        """Rules: AUD-SPREAD-01, AUD-SPEECH-01. 6.02 dB per doubling of distance; normal
        speech is 62.35 dB at 1 m."""
        self.assertAlmostEqual(level_at("normal", 1.0), 62.35)
        self.assertAlmostEqual(level_at("normal", 2.0) - level_at("normal", 4.0), 20 * math.log10(2), places=6)

    def test_snr_threshold_and_hearing_loss(self):
        """Rules: AUD-SNR-01. Intelligibility is 0.5 at the speech reception threshold; a
        38 dB HL loss lowers intelligibility in the same noise and a hearing aid's gain does
        not restore it fully (the SNR loss remains)."""
        noise = 62.35 - 20 * math.log10(4) + 5.0
        r = speech_task(Ears(), effort="normal", dist_m=4, noise_db=noise)
        self.assertAlmostEqual(r["p_intelligible"], 0.5, delta=0.02)
        hl = speech_task(Ears(loss_db_hl=38), effort="normal", dist_m=4, noise_db=noise)
        aided = speech_task(Ears(loss_db_hl=38, aid_gain_db=20), effort="normal", dist_m=4, noise_db=noise)
        self.assertLess(hl["p_intelligible"], r["p_intelligible"] - 0.2)
        self.assertLess(aided["p_intelligible"], r["p_intelligible"])

    def test_voice_identification_needs_familiarity(self):
        """Rules: AUD-VOICEID-01. A stranger's voice is never 'recognised'; a familiar one is,
        at a lower SNR than full intelligibility."""
        a = speech_task(Ears(), effort="normal", dist_m=3, noise_db=55, familiarity=0.0)
        b = speech_task(Ears(), effort="normal", dist_m=3, noise_db=55, familiarity=0.9)
        self.assertEqual(a["p_voice_id"], 0.0)
        self.assertGreater(b["p_voice_id"] / 0.9, b["p_intelligible"])


if __name__ == "__main__":
    unittest.main()

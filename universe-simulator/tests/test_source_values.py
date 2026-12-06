"""Code constants must equal the values read from their sources (research/value_checks.json).

Each test names the rule it pins. A failure means either the code drifted from the
checked value or the record was edited without re-reading the source.
"""
import json
import math
import os
import unittest

from worldsim import units
from worldsim.astro import bridge, region, stars
from worldsim.world import body
from worldsim.world.world import World

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(ROOT, "research", "value_checks.json"), encoding="utf-8") as f:
    CHECKS = {(c["rule"], c["source"]): c["values"] for c in json.load(f)["checks"]}


class TestSourceValues(unittest.TestCase):
    def test_imf_exponents_match_kroupa(self):
        """Rules: ASTRO-IMF-01. Kroupa (2001) eq. 2 exponents."""
        v = CHECKS[("ASTRO-IMF-01", "SRC-KROUPA-2001")]
        (lo1, hi1, a1), (lo2, _, a2) = stars._SEGMENTS
        self.assertEqual((lo1, hi1, a1), (0.08, 0.5, v["alpha_0.08_0.5"]))
        self.assertEqual((lo2, a2), (0.5, v["alpha_above_0.5"]))

    def test_mlr_coefficients_match_eker(self):
        """Rules: ASTRO-MLR-01. Eker et al. (2015) Table 4 quadratic and its mass range."""
        v = CHECKS[("ASTRO-MLR-01", "SRC-EKER-2015")]
        self.assertEqual(stars.EKER_Q, (v["a"], v["b"], v["c"]))
        self.assertEqual(stars.EKER_RANGE, (v["m_lo"], v["m_hi"]))

    def test_ifmr_matches_kalirai(self):
        """Rules: ASTRO-IFMR-01. Kalirai et al. (2008) linear fit."""
        v = CHECKS[("ASTRO-IFMR-01", "SRC-KALIRAI-2008")]
        self.assertEqual((stars.IFMR_SLOPE, stars.IFMR_INTERCEPT_MSUN), (v["slope"], v["intercept_msun"]))
        self.assertAlmostEqual(stars.remnant(3.0)[1], 0.109 * 3 + 0.394)

    def test_star_formation_efficiency_matches_krumholz_tan(self):
        """Rules: ASTRO-SF-01. About 1 percent of gas per free-fall time."""
        v = CHECKS[("ASTRO-SF-01", "SRC-KRUMHOLZ-TAN-2007")]
        self.assertEqual(region.DEFAULTS["eps_ff"], v["eps_ff"])

    def test_constants_match_codata_and_iau(self):
        """Rules: PHYS-CONST-01. CODATA 2018 G; IAU 2015 B3 nominal L_sun; S_earth within IAU TSI."""
        self.assertEqual(units.G.v, CHECKS[("PHYS-CONST-01", "SRC-CODATA-2018")]["G"])
        iau = CHECKS[("PHYS-CONST-01", "SRC-PRSA-2016")]
        self.assertEqual(units.L_SUN.v, iau["L_sun_W"])
        self.assertLessEqual(abs(units.S_EARTH.v - iau["TSI_W_m2"]), iau["TSI_unc_W_m2"])

    def test_bridge_gravity_matches_iau_nominal(self):
        """Rules: ORIG-BRIDGE-01. The bridged star's GM is the IAU 2015 B3 nominal (GM)_sun times its mass."""
        self.assertEqual(bridge.GM_SUN_NOMINAL, CHECKS[("ORIG-BRIDGE-01", "SRC-PRSA-2016")]["GM_sun_m3_s2"])

    def test_incubation_matches_lessler(self):
        """Rules: ILL-RESP-01. Influenza A median and dispersion; implied 5th/95th percentiles
        agree with the printed ones to the printed precision."""
        v = CHECKS[("ILL-RESP-01", "SRC-LESSLER-2009")]
        self.assertEqual(body.RESP_INCUBATION_MEDIAN_D, v["median_d"])
        self.assertEqual(body.RESP_INCUBATION_DISPERSION, v["dispersion"])
        z = 1.6448536
        s = math.log(v["dispersion"])
        self.assertAlmostEqual(v["median_d"] * math.exp(-z * s), v["p5_d"], delta=0.05)
        self.assertAlmostEqual(v["median_d"] * math.exp(z * s), v["p95_d"], delta=0.05)

    def test_wheelchair_slope_matches_ada(self):
        """Rules: ROUTE-COST-01. ADA 2010 405.2 running slope 1:12 used as Dara's limit (design proxy)."""
        v = CHECKS[("ROUTE-COST-01", "SRC-ADA-2010")]
        dara = World(1).people[4]
        self.assertEqual(dara["name"], "Dara")
        self.assertAlmostEqual(dara["body"].mobility.max_slope_pct, v["pct"], places=1)
        self.assertAlmostEqual(100 / 12, v["pct"], places=2)

    def test_vision_constants_match_open_data(self):
        """Rules: VIS-DEFOCUS-01, VIS-PUPIL-01, VIS-ACCOM-01. K_BLUR, pupil constants and the
        accommodation sigmoid equal the values recorded from Kleinstein 2021, Guillon 2016 and
        Anderson 2008; the pupil curve reproduces the three measured means."""
        from worldsim.world import vision
        k = CHECKS[("VIS-DEFOCUS-01", "SRC-KLEINSTEIN-2021")]
        self.assertEqual(vision.K_BLUR, k["K_BLUR"])
        pu = CHECKS[("VIS-PUPIL-01", "SRC-GUILLON-2016")]
        self.assertEqual((vision.PUPIL_A_MM, vision.PUPIL_B_MM), (pu["A"], pu["B"]))
        for lum, key in ((250.0, "d_250"), (50.0, "d_50"), (2.5, "d_2_5")):
            self.assertAlmostEqual(vision.pupil_diameter_mm(lum), pu[key], delta=0.02)
        ac = CHECKS[("VIS-ACCOM-01", "SRC-ANDERSON-2008")]
        self.assertEqual((vision.ACCOM_MAX_D, vision.ACCOM_K, vision.ACCOM_AGE0, vision.ACCOM_C),
                         (ac["max_d"], ac["k"], ac["age0"], ac["c"]))


if __name__ == "__main__":
    unittest.main()

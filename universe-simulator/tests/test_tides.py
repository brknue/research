"""Tidal spin-down (Barnes 2017, CPL model) and surface gravity, and their use by the origins bridge."""
import json
import math
import unittest
from unittest import mock

from worldsim.astro import bridge, massradius, tides as T
from worldsim.units import G, GM_EARTH

DAY = 86400.0
YR = 3.15576e7


def euler_lock_time(ms, mp, a_au, e, p0, obl, q, steps=200000):
    """Integrate dOmega/dt step by step (no band shortcut) to the CPL equilibrium; years."""
    from worldsim.units import AU
    msk, mpk = ms * T.M_SUN_KG, mp * T.M_EARTH_KG
    rp = massradius.radius_rearth(mp) * T.R_EARTH_M
    a = a_au * AU.v
    n = math.sqrt(G.v * (msk + mpk) / a ** 3)
    zp = 3 * G.v ** 2 * T.K2_PLANET * msk ** 2 * (msk + mpk) * rp ** 5 / (a ** 9 * n * q)
    om, target, t = 2 * math.pi / p0, T.equilibrium_spin(n, e), 0.0
    rate0 = T.spin_rate_derivative(om, n, e, math.radians(obl), zp, mpk, rp)
    dt = (om - target) / -rate0 / steps
    for _ in range(3 * steps):
        if om <= target:
            return t / YR
        rate = T.spin_rate_derivative(om, n, e, math.radians(obl), zp, mpk, rp)
        if rate >= 0:
            return math.inf
        om += rate * dt
        t += dt
    return math.inf


class TestTides(unittest.TestCase):
    def test_reproduces_barnes_earth_example(self):
        """Rules: ASTRO-TIDE-01. Barnes (2017), abstract and sec. 3.4: an Earth with no Moon, an initial rotation
        period of 3 days and a constant Q of 12 would be synchronised after 4.5 Gyr ("within 5 Gyr") in the CPL
        model. The fixed-orbit simplification must give 4-5 Gyr."""
        t = T.lock_time_years(1.0, 1.0, 1.0, 0.0, 3 * DAY, 0.0, 12.0)
        self.assertGreater(t, 4.0e9)
        self.assertLess(t, 5.0e9)

    def test_band_integration_equals_step_by_step_integration(self):
        """Rules: ASTRO-TIDE-01. The exact band-by-band sum equals an independent Euler integration of the same
        equation, including an obliquity and eccentricity that change the torque between bands."""
        for args in ((0.65, 0.4, 0.30, 0.1, 8 * 3600.0, 60.0, 100.0), (1.0, 1.0, 1.0, 0.0, 3 * DAY, 23.5, 34.0),
                     (0.6, 1.5, 0.25, 0.23, 1 * DAY, 23.5, 34.0)):
            with self.subTest(args=args):
                exact = T.lock_time_years(*args)
                self.assertAlmostEqual(euler_lock_time(*args) / exact, 1.0, delta=2e-3)

    def test_scalings_equilibrium_and_stall(self):
        """Rules: ASTRO-TIDE-01. Time is proportional to Q and inversely proportional to k2 (Eq. 3). Above
        e = sqrt(1/19) the end state is the 3:2 rate (Eq. 6), reached sooner. With a large obliquity (60 deg, e = 0.2)
        the torque between 1.5n and n reverses, so a planet spinning there never synchronises (inf); at zero
        obliquity it does. A planet already spinning
        slower than equilibrium has nothing to lose (inf)."""
        base = T.lock_time_years(0.7, 1.0, 0.35, 0.05, DAY, 0.0, 12.0)
        self.assertAlmostEqual(T.lock_time_years(0.7, 1.0, 0.35, 0.05, DAY, 0.0, 36.0) / base, 3.0, places=9)
        self.assertAlmostEqual(T.lock_time_years(0.7, 1.0, 0.35, 0.05, DAY, 0.0, 12.0, k2=0.6) / base, 0.5,
                               places=9)
        self.assertLess(T.lock_time_years(0.7, 1.0, 0.35, 0.3, DAY, 0.0, 12.0),
                        T.lock_time_years(0.7, 1.0, 0.35, 0.2, DAY, 0.0, 12.0))
        n = math.sqrt(G.v * (0.7 * T.M_SUN_KG) / (0.35 * 1.495978707e11) ** 3)
        self.assertEqual(T.equilibrium_spin(n, 0.3), 1.5 * n)
        self.assertEqual(T.equilibrium_spin(n, 0.2), n)
        p_between = 2 * math.pi / (1.2 * n)
        self.assertEqual(T.lock_time_years(0.7, 1.0, 0.35, 0.2, p_between, 60.0, 12.0), math.inf)
        self.assertLess(T.lock_time_years(0.7, 1.0, 0.35, 0.2, p_between, 0.0, 12.0), math.inf)
        self.assertEqual(T.lock_time_years(0.7, 1.0, 0.35, 0.0, 2 * math.pi / (0.5 * n), 0.0, 12.0), math.inf)

    def test_surface_gravity(self):
        """Rules: ASTRO-GRAV-01. g = G M / R^2 with the Chen & Kipping radius: an Earth mass gives the
        IERS GM over (1.008 R_earth)^2, and g grows as M^(1 - 2 x 0.279) on the Terran branch."""
        self.assertAlmostEqual(T.surface_gravity_ms2(1.0), GM_EARTH.v / (1.008 * T.R_EARTH_M) ** 2, places=9)
        self.assertAlmostEqual(T.surface_gravity_ms2(1.5) / T.surface_gravity_ms2(0.5), 3 ** (1 - 2 * 0.279),
                               places=9)


class TestBridgeRotation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = bridge.run_origins(seed=1, myr=300)

    def test_locked_planets_are_refused_and_the_rest_recorded(self):
        """Rules: ASTRO-TIDE-01, ASTRO-GRAV-01, ORIG-BRIDGE-01. A rocky liquid-water planet that would be locked
        under the Earth-like set is not a candidate and star_system refuses it with the reason; every candidate
        is unlocked under that set; the provenance keeps all three sets (a time that never comes is None, not
        inf, so it survives JSON) and the surface gravity."""
        r = self.r
        locked = [p for p in r.planets if p["rocky"] and p["state"] == "liquid_water" and r.stars[p["star"]]["alive"]
                  and p.get("validity") == "within_calibration" and bridge.tidally_locked(r, p)]
        self.assertGreater(len(locked), 0)
        cand_ids = {p["id"] for p in bridge.candidates(r)}
        self.assertGreater(len(cand_ids), 0)
        for p in locked:
            self.assertNotIn(p["id"], cand_ids)
            with self.assertRaisesRegex(ValueError, "tidally locked"):
                bridge.star_system(r, p)
        for p in bridge.candidates(r):
            _, prov = bridge.star_system(r, p)
            self.assertEqual(set(prov["tidal_lock"]), {"short", "earth_like", "long"})
            self.assertFalse(prov["tidal_lock"]["earth_like"]["locked"])
            self.assertEqual(prov["surface_gravity_ms2"], T.surface_gravity_ms2(p["mass_mearth"]))
            json.loads(json.dumps(prov, allow_nan=False))
        never = {"short": {"lock_time_yr": math.inf, "locked": False},
                 "earth_like": {"lock_time_yr": 5.0, "locked": True}, "long": {"lock_time_yr": 50.0, "locked": True}}
        with mock.patch.object(T, "lock_assessment", return_value=never):     # a torque that never locks
            rec = bridge.tide_record(r, locked[0])
        self.assertIsNone(rec["short"]["lock_time_yr"])
        json.dumps(rec, allow_nan=False)
        st = r.stars[locked[0]["star"]]
        age = (r.t_myr - st["birth_myr"]) / 1000.0
        rec = bridge.tide_record(r, locked[0])["earth_like"]
        self.assertLessEqual(rec["lock_time_yr"], age * 1e9)


if __name__ == "__main__":
    unittest.main()

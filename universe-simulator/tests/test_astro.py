"""Astrophysics and climate: orbits, stars, energy balance, origins region."""
import math
import unittest

from worldsim import units as U
from worldsim.rng import Stream, key_hash
from worldsim.astro import orbits, stars, climate
from worldsim.astro.region import Region


class TestOrbits(unittest.TestCase):
    def test_integrator_matches_kepler_and_conserves_energy(self):
        """Rules: PHYS-KEPLER-01, ASTRO-ORBIT-01. Leapfrog period within 1e-7 of Kepler's
        third law; energy error below 1e-8 (dt = 600 s, e = 0.0167)."""
        gm = U.GM_SUN.v + U.GM_EARTH.v + U.GM_MOON.v
        r = orbits.integrate_period(U.AU.v, 0.0167, gm, 600.0)
        k = orbits.kepler_period_s(U.AU.v, gm)
        self.assertLess(abs(r.period_s - k) / k, 1e-7)
        self.assertLess(r.max_rel_energy_error, 1e-8)

    def test_kepler_equation_solver(self):
        """Rules: ASTRO-KEPLER-02. E - e sin E = M to 1e-12 across eccentricities."""
        for e in (0.0, 0.0167, 0.3, 0.9):
            for M in (0.1, 1.0, 3.0, 6.0):
                E = orbits.solve_kepler(M, e)
                self.assertAlmostEqual(E - e * math.sin(E), M % (2 * math.pi) if M > 2 * math.pi else M, places=10)


class TestStars(unittest.TestCase):
    def test_imf_sampling_matches_analytic_mean(self):
        """Rules: ASTRO-IMF-01. Statistical: the sample mean of 40000 draws lies within
        5 standard errors of the analytic mean of the broken power law."""
        s = Stream(key_hash(3, "imf"))
        xs = [stars.sample_imf(s) for _ in range(40000)]
        mean = sum(xs) / len(xs)
        sd = (sum((x - mean) ** 2 for x in xs) / len(xs)) ** 0.5
        self.assertLess(abs(mean - stars.imf_mean_mass()), 5 * sd / len(xs) ** 0.5)
        self.assertGreaterEqual(min(xs), 0.08)

    def test_sun_luminosity_lifetime_and_ordering(self):
        """Rules: ASTRO-MLR-01, ASTRO-TMS-01. The Sun: L = 1 Lsun at the reference point and
        a 10 Gyr main sequence; lifetime falls monotonically with mass (no jump at 7-9 Msun)."""
        self.assertAlmostEqual(stars.luminosity_ref_lsun(1.0), 1.0)
        self.assertAlmostEqual(stars.ms_lifetime_gyr(1.0), 10.0, places=6)
        ms = [0.5, 0.8, 1, 2, 5, 7, 8, 9, 12, 20, 40, 80]
        ts = [stars.ms_lifetime_gyr(m) for m in ms]
        self.assertTrue(all(a > b for a, b in zip(ts, ts[1:])), ts)
        self.assertTrue(0.002 < stars.ms_lifetime_gyr(40) < 0.008)

    def test_mass_luminosity_matches_eker_2015(self):
        """Rules: ASTRO-MLR-01. Within 0.38-32 Msun the relation follows Eker et al. (2015)
        Table 4 quadratic, log L = -0.705 x^2 + 4.655 x - 0.025 (x = log M, sigma 0.130 dex),
        shifted by +0.025 dex so the Sun stays at 1 Lsun. The previous textbook relation
        differed by up to 0.40 dex and fails this test. Outside the range the relation is
        continuous and monotonic."""
        import math
        for m in [0.4, 0.5, 0.7, 1.0, 1.5, 2.4, 3, 5, 7, 10, 15, 20, 30]:
            x = math.log10(m)
            eker = -0.705 * x * x + 4.655 * x - 0.025
            self.assertLess(abs(math.log10(stars.luminosity_ref_lsun(m)) - eker), 0.03, m)
        for edge in (0.38, 32.0):
            lo, hi = stars.luminosity_ref_lsun(edge * 0.9999), stars.luminosity_ref_lsun(edge * 1.0001)
            self.assertLess(abs(math.log10(hi / lo)), 0.002, edge)
        ms = [0.08, 0.1, 0.2, 0.38, 0.5, 1, 5, 32, 60, 120]
        ls = [stars.luminosity_ref_lsun(m) for m in ms]
        self.assertTrue(all(a < b for a, b in zip(ls, ls[1:])), ls)

    def test_gough_brightening(self):
        """Rules: ASTRO-LUM-01. Gough (1981): L(t) = [1 + 0.4 (1 - t/t_sun)]^-1, so the
        zero-age Sun has about 0.714 of today's luminosity."""
        frac_now = 4.57 / 10.0
        self.assertAlmostEqual(stars.gough_factor(frac_now), 1.0, places=6)
        self.assertAlmostEqual(stars.gough_factor(0.0), 1 / 1.4, places=6)

    def test_remnants(self):
        """Rules: ASTRO-IFMR-01. Kalirai et al. (2008) linear relation for white dwarfs;
        assumed neutron-star and black-hole outcomes above 8 and 25 Msun."""
        kind, m = stars.remnant(1.0)
        self.assertEqual(kind, "white_dwarf")
        self.assertAlmostEqual(m, 0.109 + 0.394)
        self.assertEqual(stars.remnant(12.0)[0], "neutron_star")
        self.assertEqual(stars.remnant(40.0)[0], "black_hole")


class TestClimate(unittest.TestCase):
    def test_equilibrium_temperature(self):
        """Rules: CLIM-TEQ-01. Earth: S = 1360.8 W m^-2, A = 0.30 gives about 255 K."""
        self.assertAlmostEqual(climate.t_eq_k(1360.8, 0.30), 254.6, delta=0.5)

    def test_energy_balance_models(self):
        """Rules: CLIM-EBM0-01, CLIM-EBM1-01. Present Earth flux gives a temperate mean
        (5..25 C) with an ice line poleward of 50 degrees; 20 percent less flux, started
        from cold, stays frozen (the classic snowball branch)."""
        e1 = climate.ebm1(1360.8)
        self.assertTrue(5 < e1["mean_c"] < 25, e1["mean_c"])
        self.assertGreater(e1["ice_line_sinlat"], math.sin(math.radians(50)))
        self.assertGreater(e1["equator_c"], e1["pole_c"])
        cold = climate.ebm1(1360.8 * 0.8, profile_c=[-40.0] * 30)
        self.assertLess(cold["mean_c"], -10)
        self.assertTrue(5 < climate.ebm0(1360.8) < 25)


class TestRegion(unittest.TestCase):
    def test_mass_budget_planets_and_life_off(self):
        """Rules: ASTRO-SF-01, ASTRO-BUDGET-01, ORIG-PLANET-01, ORIG-LIFE-HYP-01. 300 Myr:
        mass in = mass now + mass out within 1e-9 relative; stars and planets form; with the
        abiogenesis hypothesis off (rate 0), no planet ever hosts life."""
        r = Region(5)
        for _ in range(300):
            r.step()
        s = r.summary()
        self.assertLess(s["budget"]["max_rel_mass_error"], 1e-9)
        self.assertLess(abs(s["mass_now"] - s["mass_expected"]) / s["mass_expected"], 1e-9)
        self.assertGreater(s["stars_individual_alive"] + s["stars_low_mass_cohorts"], 0)
        self.assertGreater(s["planets"], 0)
        self.assertEqual(s["planets_with_life"], 0)
        self.assertEqual(Region(5).summary()["planets"], 0)


if __name__ == "__main__":
    unittest.main()


class TestKinematics(unittest.TestCase):
    def test_plummer_sample_matches_analytic_profile(self):
        """Rules: ASTRO-KIN-01. Statistical, 20,000 draws (a = 5 pc, M = 1e4 Msun): the enclosed-mass fraction at
        the sample's 10/25/50/75/90 % radii matches M(<r)/M = r^3/(r^2+a^2)^1.5 within 0.015; the median radius
        is within 2 % of the half-mass radius 1.305 a; <v^2> is within 3 % of 3 pi G M / (32 a); every star is
        bound (speed below the local escape speed)."""
        import math as m
        from worldsim.rng import Stream
        from worldsim.astro import kinematics as K
        a, M, n = 5.0, 1e4, 20000
        st = Stream.derive(11, "kin-test")
        rs, v2 = [], 0.0
        for _ in range(n):
            s = K.sample(st, a, M)
            r = m.hypot(*s["pos_pc"])
            v = m.hypot(*s["vel_kms"])
            self.assertLess(v, K.escape_speed_kms(r, a, M))
            rs.append(r)
            v2 += v * v
        rs.sort()
        for f in (0.1, 0.25, 0.5, 0.75, 0.9):
            self.assertAlmostEqual(K.enclosed_fraction(rs[int(f * n)], a), f, delta=0.015)
        self.assertAlmostEqual(rs[n // 2] / (a * K.HALF_MASS_FACTOR), 1.0, delta=0.02)
        self.assertAlmostEqual(v2 / n / K.mean_square_speed_kms2(a, M), 1.0, delta=0.03)

    def test_acceleration_is_minus_gradient_and_orbits_conserve_energy(self):
        """Rules: ASTRO-KIN-01. The acceleration equals the numerical gradient of -Phi, and a leapfrog orbit in
        the Plummer potential keeps its energy to 1e-4 over 20 orbital times."""
        import math as m
        from worldsim.astro import kinematics as K
        a, M = 4.0, 5e3
        phi = lambda x, y, z: -K.G_PC_KMS * M / m.sqrt(x * x + y * y + z * z + a * a)
        p = (1.3, -2.2, 0.7)
        acc = K.acceleration(*p, a, M)
        h = 1e-5
        for i in range(3):
            q1, q2 = list(p), list(p)
            q1[i] += h
            q2[i] -= h
            self.assertAlmostEqual(acc[i], -(phi(*q1) - phi(*q2)) / (2 * h), places=5)
        x, v = [3.0, 0.0, 0.0], [0.0, 1.2, 0.4]
        e0 = 0.5 * sum(c * c for c in v) + phi(*x)
        dt = 0.002                                            # pc / (km/s)
        for _ in range(20000):
            ac = K.acceleration(*x, a, M)
            v = [v[i] + 0.5 * dt * ac[i] for i in range(3)]
            x = [x[i] + dt * v[i] for i in range(3)]
            ac = K.acceleration(*x, a, M)
            v = [v[i] + 0.5 * dt * ac[i] for i in range(3)]
        e1 = 0.5 * sum(c * c for c in v) + phi(*x)
        self.assertLess(abs(e1 - e0) / abs(e0), 1e-4)

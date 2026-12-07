"""3D universe view: the snapshot is the run's own region, geometrically consistent, and read-only."""
import math
import shutil
import tempfile
import time
import unittest

from worldsim import cosmos, persist
from worldsim.astro import bridge, climate, massradius, sky
from worldsim.engine import Engine
from worldsim.units import S_EARTH
from worldsim.world.world import World


class TestCosmos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = bridge.world_config(1, 300, 1)
        cls.region = bridge.run_origins(1, 300)

    def test_engine_rebuilds_the_runs_own_region_without_touching_the_world(self):
        """Rules: OBS-COSMOS-01, OBS-READONLY-01. An origins run's engine rebuilds the same region in the
        background: every individual star appears once, the home star is flagged once and is the planet's
        recorded host, and the system lists exactly that star's planets with the home planet marked. Asking for
        the view while the world runs leaves its state hash equal to a world that is never viewed."""
        d = tempfile.mkdtemp()
        try:
            e = Engine(d, "o", seed=1, config=self.cfg)
            ref = World(1, self.cfg)
            for _ in range(200):
                if e.cosmos()["region_status"] == "ready":
                    break
                e.world.run_until(e.world.t + 5)
                ref.run_until(ref.t + 5)
                time.sleep(0.05)
            c = e.cosmos()
            self.assertEqual(c["region_status"], "ready")
            ids = [s["id"] for s in c["region"]["stars"]]
            self.assertEqual(ids, [s["id"] for s in self.region.stars])
            home = [s for s in c["region"]["stars"] if s["home"]]
            self.assertEqual([h["id"] for h in home], [self.cfg["origins"]["star"]])
            pl = c["system"]["planets"]
            self.assertEqual(sorted(p.get("id") for p in pl), sorted(self.region.stars[home[0]["id"]]["planets"]))
            self.assertEqual([p["id"] for p in pl if p["home"]], [self.cfg["origins"]["planet"]])
            ref.run_until(e.world.t)
            self.assertEqual(persist.state_hash(e.world), persist.state_hash(ref))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_drawn_geometry_matches_the_sky_model(self):
        """Rules: OBS-COSMOS-01, SKY-ELEV-01. The home planet is drawn opposite the star's longitude as seen from
        the planet, at the simulated distance; the globe's star declination, hour angle and site latitude give
        back the simulated solar elevation (spherical trigonometry), every 3 hours over two days; the
        calibration band edges are where the flux equals the climate model's calibrated limits."""
        w = World(1, self.cfg)
        for _ in range(16):
            w.run_until(w.t + 180)
            s = cosmos.system_snapshot(w, self.region)
            home = next(p for p in s["planets"] if p["home"])
            pos = sky.star_position(w.star, w.t)
            self.assertAlmostEqual(math.cos(home["lon_now_rad"] - pos["lambda_rad"]), -1.0, places=6)
            self.assertAlmostEqual(home["r_now_au"], pos["r_au"], places=5)
            g = cosmos.planet_snapshot(w)
            lat, dec, h = (math.radians(g[k]) for k in ("site_latitude_deg", "star_declination_deg", "star_hour_angle_deg"))
            elev = math.degrees(math.asin(math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(h)))
            self.assertAlmostEqual(elev, g["sun_elevation_deg"], places=2)
        lum = s["star"]["lum_lsun"]
        inner, outer = s["calibration_band_au"]
        self.assertAlmostEqual(lum / inner ** 2, climate.VALID_S_MAX, places=3)
        self.assertAlmostEqual(lum / outer ** 2, climate.VALID_S_MIN, places=3)

    def test_default_run_says_no_region_was_simulated(self):
        """Rules: OBS-COSMOS-01. A run not started from origins has no region and says so instead of drawing one."""
        c = cosmos.cosmos(World(1))
        self.assertEqual(c["region_status"], "none")
        self.assertIsNone(c["region"])
        self.assertIn("--from-origins", c["region_note"])
        self.assertEqual(len(c["system"]["planets"]), 1)


class TestRealism(unittest.TestCase):
    def test_mass_radius_relation_follows_the_published_table(self):
        """Rules: ASTRO-MR-01. The mean radius is Chen & Kipping's Table 1 broken power law: 1.008 Earth radii
        at one Earth mass, segments that meet at 2.04 Earth masses and 0.414 Jupiter masses, and the fitted
        exponents in between. Solar-system planets are recorded as a check, not a fit (giants come out ~25 %
        large, outside the paper's stated scatter)."""
        r = massradius.radius_rearth
        self.assertAlmostEqual(r(1.0), 1.008, places=6)
        for t in (massradius.T_TERRAN_NEPTUNIAN_MEARTH, massradius.T_NEPTUNIAN_JOVIAN_MEARTH):
            self.assertAlmostEqual(r(t * (1 - 1e-9)), r(t), delta=1e-6 * r(t))
        self.assertAlmostEqual(math.log(r(1.6) / r(0.4)) / math.log(4), 0.2790, places=6)
        self.assertAlmostEqual(math.log(r(80.0) / r(5.0)) / math.log(16), 0.589, places=6)
        self.assertAlmostEqual(math.log(r(2000.0) / r(500.0)) / math.log(4), -0.044, places=6)
        self.assertEqual([massradius.world_class(m) for m in (1, 17, 318)], ["terran", "neptunian", "jovian"])
        # Venus 0.815 Earth masses, 0.949 Earth radii; Neptune 17.15, 3.88; Jupiter 317.8, 11.21 (established values).
        self.assertLess(abs(r(0.815) / 0.949 - 1), 0.02)
        self.assertLess(abs(r(17.15) / 3.88 - 1), 0.12)
        self.assertLess(abs(r(317.8) / 11.21 - 1), 0.25)
        with self.assertRaises(ValueError):
            r(0.0)

    def test_globe_climate_is_the_energy_balance_model(self):
        """Rules: OBS-GLOBE-01, CLIM-EBM1-01. The globe's temperatures are the one-dimensional energy balance
        model at the planet's orbit-averaged flux; a dimmer star moves the ice line toward the equator; the
        terrain seed is a pure function of the world seed and viewing does not change the world."""
        z = cosmos.zonal_climate(0.92)
        ref = climate.ebm1(0.92 * S_EARTH.v)
        self.assertEqual(z["profile_c"], [round(t, 2) for t in ref["profile_c"]])
        self.assertAlmostEqual(z["ice_line_sinlat"], ref["ice_line_sinlat"], places=5)
        lines = [cosmos.zonal_climate(s)["ice_line_sinlat"] for s in (0.9, 0.95, 1.0)]
        self.assertLess(lines[0], lines[1])
        self.assertLessEqual(lines[1], lines[2])
        w = World(1)
        st = w.star
        s_rel = cosmos.stars.luminosity_lsun(st.star_mass_msun, st.star_age_gyr) / (st.a_au ** 2 * math.sqrt(1 - st.e ** 2))
        before = persist.state_hash(w)
        g = cosmos.planet_snapshot(w)
        self.assertAlmostEqual(g["climate"]["s_rel"], s_rel, places=4)
        self.assertEqual(g["terrain_seed"], cosmos.planet_snapshot(World(1))["terrain_seed"])
        self.assertNotEqual(g["terrain_seed"], cosmos.planet_snapshot(World(2))["terrain_seed"])
        self.assertEqual(persist.state_hash(w), before)

    def test_galaxy_values_are_the_published_ones_and_design_values_are_marked(self):
        """Rules: OBS-GALAXY-01. The illustrative galaxy carries the values read in Bland-Hawthorn & Gerhard
        (2016) and the Harris catalog count; spiral-arm and other unsourced choices sit under 'design'."""
        G = cosmos.cosmos(World(1))["galaxy"]
        self.assertEqual((G["r0_kpc"], G["theta0_kms"]), (8.2, 238.0))
        self.assertEqual((G["thin_disk"]["scale_length_kpc"], G["thin_disk"]["scale_height_kpc"]), (2.6, 0.30))
        self.assertEqual((G["thick_disk"]["scale_length_kpc"], G["thick_disk"]["scale_height_kpc"]), (2.0, 0.90))
        self.assertEqual(G["bulge_scales_kpc"], [0.70, 0.44, 0.18])
        self.assertEqual(G["bar"]["half_length_kpc"], 5.0)
        self.assertTrue(28.0 <= G["bar"]["angle_deg"] <= 33.0)
        self.assertTrue(3.7 <= -G["halo"]["alpha_out"] <= 5.0)
        self.assertEqual(G["globular_clusters"], 157)
        self.assertEqual(set(G["design"]), {"spiral_arms", "arm_pitch_deg", "open_clusters", "dwarf_satellites",
                                            "background_galaxies", "long_bar_width_kpc", "disk_truncation_kpc"})
        self.assertIn("illustrative", G["note"])


if __name__ == "__main__":
    unittest.main()

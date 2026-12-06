"""3D universe view: the snapshot is the run's own region, geometrically consistent, and read-only."""
import math
import shutil
import tempfile
import time
import unittest

from worldsim import cosmos, persist
from worldsim.astro import bridge, climate, sky
from worldsim.engine import Engine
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


if __name__ == "__main__":
    unittest.main()

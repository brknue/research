"""Origins -> inhabited bridge: the settlement's star and planet come from an origins run."""
import math
import os
import unittest

from worldsim import persist
from worldsim.astro import bridge, sky, stars
from worldsim.astro.orbits import kepler_period_s
from worldsim.units import AU
from worldsim.world import settlement as S
from worldsim.world.world import World

_REGION = None


def region():
    global _REGION
    if _REGION is None:
        _REGION = bridge.run_origins(seed=1, myr=300)
    return _REGION


class TestBridge(unittest.TestCase):
    def test_candidates_are_rocky_liquid_water_planets_of_living_stars(self):
        """Rules: ORIG-BRIDGE-01. Only rocky planets in the liquid-water state around a star
        still on the main sequence are offered; the list is sorted and non-empty for seed 1."""
        r = region()
        cands = bridge.candidates(r)
        self.assertGreater(len(cands), 0)
        self.assertEqual([p["id"] for p in cands], sorted(p["id"] for p in cands))
        for p in cands:
            self.assertTrue(p["rocky"])
            self.assertEqual(p["state"], "liquid_water")
            self.assertTrue(r.stars[p["star"]]["alive"])
            self.assertEqual(p["validity"], "within_calibration")

    def test_star_system_carries_the_origins_star_and_orbit(self):
        """Rules: ORIG-BRIDGE-01. Mass, age, orbit and gravity come from origins: the
        luminosity equals the stellar model at that age, and the year is Kepler's period
        for G M_star at the planet's semi-major axis."""
        r = region()
        pl = bridge.choose(r, seed=7)
        st = r.stars[pl["star"]]
        sysm, prov = bridge.star_system(r, pl)
        self.assertEqual((sysm.star_mass_msun, sysm.a_au, sysm.e), (st["m"], pl["a_au"], pl["e"]))
        age = (r.t_myr - st["birth_myr"]) / 1000.0
        self.assertAlmostEqual(sysm.star_age_gyr, age)
        self.assertAlmostEqual(sysm.luminosity_w() / stars.luminosity_lsun(st["m"], age), 3.828e26, delta=1e18)
        gm = bridge.GM_SUN_NOMINAL * st["m"]
        self.assertAlmostEqual(sysm.year_days(), kepler_period_s(pl["a_au"] * AU.v, gm) / 86400.0, places=6)
        self.assertEqual(prov["planet"], pl["id"])
        self.assertEqual(bridge.choose(r, seed=7)["id"], pl["id"])

    def test_refuses_a_planet_without_liquid_water(self):
        """Rules: ORIG-BRIDGE-01. The settlement's people, crops and weather are Earth-tuned, so
        the bridge refuses planets outside the liquid-water state instead of placing them there."""
        r = region()
        dry = next(p for p in r.planets if p["state"] != "liquid_water")
        with self.assertRaises(ValueError):
            bridge.star_system(r, dry)
        for bad in (0.0, -5.0, float("nan"), float("inf"), bridge.MAX_ORIGINS_MYR + 1):
            with self.assertRaises(ValueError):
                bridge.world_config(1, bad, 1)

    def test_world_uses_the_bridged_system_and_its_own_year(self):
        """Rules: ORIG-BRIDGE-01, ENV-WEATHER-01. A world built from origins uses that star and
        orbit; the weather season follows the planet's own orbital year, not 365 days; the system
        survives save and restore; the manifest records where it came from."""
        r = region()
        sysm, prov = bridge.star_system(r, bridge.choose(r, seed=7))
        w = World(3, {"star_system": sysm.to_dict(), "origins": prov})
        self.assertEqual(w.star.to_dict(), sysm.to_dict())
        self.assertEqual(w.manifest["config"]["origins"]["planet"], prov["planet"])
        self.assertIn("derived from origins", w.manifest["mode"])
        yd = sysm.year_days()
        t1 = 10 * 1440
        self.assertAlmostEqual(S.season_phase(sysm, t1), S.season_phase(sysm, t1 + int(round(yd * 1440))), places=2)
        w.run_until(w.t + 1440)
        import os, tempfile
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "bridged.json.gz")
            persist.save(w.to_dict(), path)
            w2 = persist.load_world(path)
        self.assertEqual(w2.star.to_dict(), sysm.to_dict())
        self.assertEqual(persist.state_hash(w2), persist.state_hash(w))

    def test_engine_resumes_a_bridged_run_and_refuses_a_different_star(self):
        """Rules: ORIG-BRIDGE-01. A saved run keeps its star; asking for a different star under the
        same run name is refused instead of overwriting the run's history, also when the run is recovered
        from a keyframe after stopping without a save."""
        import tempfile
        from worldsim.engine import Engine
        r = region()
        cands = bridge.candidates(r)
        a = bridge.star_system(r, cands[0])
        b = bridge.star_system(r, cands[1])
        with tempfile.TemporaryDirectory() as d:
            e = Engine(d, "o", seed=3, config={"star_system": a[0].to_dict(), "origins": a[1]})
            e.world.run_until(e.world.t + 60)
            e.save_checkpoint("autosave")
            self.assertEqual(Engine(d, "o", seed=3).world.star.to_dict(), a[0].to_dict())
            with self.assertRaises(ValueError):
                Engine(d, "o", seed=3, config={"star_system": b[0].to_dict(), "origins": b[1]})
            # A run that stopped without saving is not silently replaced by a new world: it resumes from its own
            # keyframe, keeps its star, refuses a different one, and is refused outright if no keyframe is usable.
            u = Engine(d, "u", seed=3, config={"star_system": a[0].to_dict(), "origins": a[1]})
            u.world.run_until(u.world.t + 30)
            del u
            with self.assertRaises(ValueError):
                Engine(d, "u", seed=3, config={"star_system": b[0].to_dict(), "origins": b[1]})
            v = Engine(d, "u", seed=3)
            self.assertIsNotNone(v.recovered)
            self.assertEqual(v.world.star.to_dict(), a[0].to_dict())
            del v
            Engine(d, "k", seed=3)
            kdir = os.path.join(d, "k", "branches", "main", "keyframes")
            for n in os.listdir(kdir):
                os.remove(os.path.join(kdir, n))
            with self.assertRaises(ValueError):
                Engine(d, "k", seed=3)

    def test_insolation_scales_with_luminosity_and_distance(self):
        """Rules: ORIG-BRIDGE-01. Daily insolation at the site scales as L / a^2 (same
        geometry otherwise), so a dimmer or farther star gives a colder settlement."""
        base = sky.StarSystem()
        dim = sky.StarSystem(star_mass_msun=0.9, a_au=0.8)
        t = 100 * 1440
        ratio = S.daily_toa_insolation(dim, t) / S.daily_toa_insolation(base, t)
        expect = (dim.luminosity_w() / base.luminosity_w()) / (0.8 ** 2)
        # Same day number falls at a different orbital phase, so compare annual means instead.
        def annual(sysm):
            n = int(sysm.year_days())
            return sum(S.daily_toa_insolation(sysm, d * 1440) for d in range(n)) / n
        self.assertAlmostEqual(annual(dim) / annual(base), expect, delta=0.02 * expect)
        self.assertGreater(ratio, 0)


if __name__ == "__main__":
    unittest.main()

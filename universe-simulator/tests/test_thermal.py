"""Cold and heat: the temperature a person feels, and how cold and heat change choices and mood."""
import math
import unittest

from worldsim.world import scenarios as SC
from worldsim.world import settlement as S
from worldsim.world.world import World, BODY_TICK_MIN


def world_at(temp_mean, wet=False, hour=10):
    w = World(1)
    w.t = (w.t // 1440) * 1440 + hour * 60
    w.env["temp_mean_c"], w.env["wet"], w.env["cloud"] = temp_mean, wet, 0.0
    return w


class TestThermal(unittest.TestCase):
    def test_felt_temperature_and_comfort(self):
        """Rules: BODY-THERM-01. Felt temperature is the air temperature, +THERM_INDOOR_C indoors, -THERM_WET_C
        outdoors in rain, +THERM_EXERT_C while exerting. Cold rises linearly below COMFORT_LOW_C to 1 at
        COLD_SPAN_C below it; heat above COMFORT_HIGH_C to 1 at HOT_SPAN_C above; both are clipped to [0, 1]."""
        w = world_at(10.0)
        air = S.temperature_c(w.env, w.t)
        self.assertAlmostEqual(w.felt_temperature("square"), air)
        self.assertAlmostEqual(w.felt_temperature("home_2"), air + SC.THERM_INDOOR_C)
        self.assertAlmostEqual(w.felt_temperature("square", exerting=True), air + SC.THERM_EXERT_C)
        w.env["wet"] = True
        self.assertAlmostEqual(w.felt_temperature("square"), air - SC.THERM_WET_C)
        self.assertAlmostEqual(w.felt_temperature("home_2"), air + SC.THERM_INDOOR_C)      # dry indoors
        self.assertEqual(World.thermal(SC.COMFORT_LOW_C), (0.0, 0.0))
        self.assertEqual(World.thermal(SC.COMFORT_LOW_C - SC.COLD_SPAN_C / 2), (0.5, 0.0))
        self.assertEqual(World.thermal(SC.COMFORT_LOW_C - 3 * SC.COLD_SPAN_C), (1.0, 0.0))
        self.assertEqual(World.thermal(SC.COMFORT_HIGH_C + SC.HOT_SPAN_C / 2), (0.0, 0.5))
        self.assertEqual(World.thermal(SC.COMFORT_HIGH_C + 3 * SC.HOT_SPAN_C), (0.0, 1.0))

    def test_what_is_felt_and_the_mood(self):
        """Rules: BODY-THERM-01, MIND-MOOD-01. Awake in the square on a cold morning a person feels cold, and
        their mood's baseline falls by MOOD_W_THERMAL x (cold + heat); asleep indoors under bedding they feel
        neither."""
        w = world_at(4.0)
        p = w.people[1]
        p["place"], p["act"], p["body"].asleep = "square", None, False
        w.h_body({"p": 1})
        cold = p["felt"]["cold"]
        self.assertAlmostEqual(cold, World.thermal(w.felt_temperature("square"))[0], places=4)
        self.assertGreater(cold, 0.5)
        p["act"] = {"kind": "harvest", "data": {}}                       # working: exertion warms
        w.h_body({"p": 1})
        self.assertAlmostEqual(p["felt"]["cold"], World.thermal(w.felt_temperature("square", exerting=True))[0], places=4)
        self.assertLess(p["felt"]["cold"], cold)
        p["act"] = None
        p["mind"].mood["valence"] = 0.0
        for k in ("unwell", "pain", "weak_from_hunger", "hot"):
            p["felt"][k] = 0.0
        w._mood_tick(p)
        k = 1 - math.exp(-BODY_TICK_MIN / SC.MOOD_TAU_MIN)
        self.assertAlmostEqual(p["mind"].mood["valence"], -SC.MOOD_W_THERMAL * p["felt"]["cold"] * k, places=5)
        p["place"], p["body"].asleep = "home_2", True
        w.h_body({"p": 1})
        self.assertEqual((p["felt"]["cold"], p["felt"]["hot"]), (0.0, 0.0))

    def test_cold_and_heat_change_outdoor_choices(self):
        """Rules: BODY-THERM-01. Cold or heat out of doors lowers the market by W_COLD_OUT x cold (W_HOT_OUT x heat)
        and outdoor crafts by the same weights at their place while working; fetching water by W_COLD_FETCH x the
        cold felt at the source while carrying. Indoor crafts are unaffected. Each appears in the terms."""
        mild, cold = world_at(20.0), world_at(2.0)
        for w in (mild, cold):
            p = w.people[1]
            p["act"] = None
            w.households[p["household"]]["water_l"] = 2.0
            w.decide(p)
        opt = {}
        for name, w in (("mild", mild), ("cold", cold)):
            rec = next(d for d in reversed(w.people[1]["decisions"]) if d["situation"] == "next activity")
            opt[name] = {o["action"]: o for o in rec["options"]}
        c_out = World.thermal(cold.felt_temperature("square"))[0]
        self.assertEqual(World.thermal(mild.felt_temperature("square"))[0], 0.0)
        self.assertAlmostEqual(opt["mild"]["market"]["utility"] - opt["cold"]["market"]["utility"], SC.W_COLD_OUT * c_out, places=3)
        self.assertEqual(opt["cold"]["market"]["terms"]["cold_outside"], c_out)
        c_well = World.thermal(cold.felt_temperature("well", exerting=True))[0]
        self.assertAlmostEqual(opt["mild"]["fetch_water"]["utility"] - opt["cold"]["fetch_water"]["utility"],
                               SC.W_COLD_FETCH * c_well, places=3)
        crafts = {n: {c: (u, t) for c, u, t in w._craft_options(w.people[1])} for n, w in (("mild", mild), ("cold", cold))}
        c_garden = World.thermal(cold.felt_temperature("garden", exerting=True))[0]
        self.assertAlmostEqual(crafts["mild"]["gardening"][0] - crafts["cold"]["gardening"][0], SC.W_COLD_OUT * c_garden, places=4)
        self.assertEqual(crafts["cold"]["gardening"][1]["cold_or_heat"], c_garden)
        self.assertEqual(crafts["mild"]["pottery"][0], crafts["cold"]["pottery"][0])        # made at home, indoors
        hot = world_at(36.0, hour=15)
        h_out = World.thermal(hot.felt_temperature("garden", exerting=True))[1]
        self.assertGreater(h_out, 0)
        hc = {c: u for c, u, _ in hot._craft_options(hot.people[1])}
        self.assertAlmostEqual(crafts["mild"]["gardening"][0] - hc["gardening"], SC.W_HOT_OUT * h_out, places=4)

    def test_in_a_running_world_cold_is_felt_out_of_doors(self):
        """Rules: BODY-THERM-01. Over two weeks of seed 1, cold is felt, mostly out of doors, and every value stays
        in [0, 1]."""
        w = World(1)
        where = {"in": 0, "out": 0}
        for _ in range(14 * 24):
            w.run_until(w.t + 60)
            for p in w.people.values():
                f = p["felt"]
                self.assertTrue(0 <= f["cold"] <= 1 and 0 <= f["hot"] <= 1)
                if f["cold"] > 0:
                    where["in" if w.places[p["place"]]["indoor"] else "out"] += 1
        self.assertGreater(where["out"], where["in"])


if __name__ == "__main__":
    unittest.main()

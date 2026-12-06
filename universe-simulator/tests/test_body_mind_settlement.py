"""Body, illness, mind and settlement: unit and integration checks."""
import collections
import math
import statistics
import unittest

from worldsim.rng import Stream, key_hash
from worldsim.astro import sky
from worldsim.world import body as B
from worldsim.world import settlement as S
from worldsim.world.mind import Mind
from worldsim.world.world import World


class TestBody(unittest.TestCase):
    def test_sleep_pressure_rises_awake_and_falls_asleep(self):
        """Rules: BODY-SLEEP-01. Process S rises toward 1 with tau 18.2 h awake and decays
        with tau 4.2 h asleep (two-process model form)."""
        b = World(1).people[2]["body"]
        b.sleep_s, b.asleep = 0.2, False
        b.update_sleep(16 * 60)
        awake = b.sleep_s
        self.assertAlmostEqual(awake, 1 - 0.8 * 2.718281828 ** (-16 / 18.2), places=4)
        b.asleep = True
        b.update_sleep(8 * 60)
        self.assertAlmostEqual(b.sleep_s, awake * 2.718281828 ** (-8 / 4.2), places=4)

    def test_respiratory_incubation_distribution(self):
        """Rules: ILL-RESP-01. Statistical: the median of 4000 sampled incubation periods is
        within 5 percent of 1.4 days, and the ratio of 75th to 50th percentile matches a
        lognormal with dispersion 1.51 within 8 percent."""
        s = Stream(key_hash(9, "inc"))
        inc = sorted((B.new_infection(s, 0, "test")["onset_at"]) / 1440.0 for _ in range(4000))
        med = statistics.median(inc)
        self.assertAlmostEqual(med, 1.4, delta=0.07)
        q75 = inc[3000]
        self.assertAlmostEqual(q75 / med, 1.51 ** 0.6745, delta=0.08 * 1.51 ** 0.6745)

    def test_body_record_separate_from_felt_and_observed(self):
        """Rules: BODY-SEP-01, ILL-RESP-01. After a controlled infection the body record holds
        the condition from the start; the person feels nothing before onset; nobody else holds
        a belief about it until they observe a sign."""
        w = World(3)
        w.infect(3, "test")
        c = w.people[3]["body"].condition("respiratory_infection")
        self.assertIsNotNone(c)
        w.run_until(c["onset_at"] - 5)
        self.assertLess(w.people[3]["felt"]["unwell"], 0.05)
        for pid, p in w.people.items():
            if pid != 3:
                self.assertIsNone(p["mind"].belief("health:3"))

    def test_knee_pain_weather_hypothesis_off_by_default(self):
        """Rules: ILL-KNEE-01. The contested weather link changes pain only when the
        hypothesis is switched on; load from steps raises pain either way."""
        c = {"baseline": 2.5, "fluct": 0.0, "weather_gain": 1.0}
        self.assertEqual(B.knee_pain(c, 0, True, False), B.knee_pain(c, 0, False, False))
        self.assertGreater(B.knee_pain(c, 0, True, True), B.knee_pain(c, 0, False, True))
        self.assertGreater(B.knee_pain(c, 60, False, False), B.knee_pain(c, 0, False, False))
        self.assertFalse(World(1).cfg["weather_pain_hypothesis"])


class TestMind(unittest.TestCase):
    def test_power_law_forgetting_and_capacity(self):
        """Rules: MIND-MEM-01. Strength follows (1 + days)^-d, salient memories decay more
        slowly, and the weakest memory is dropped at capacity."""
        m = Mind(capacity=3)
        a = m.remember(0, "x", {}, "observed", 0.9, salience=0.0)
        b = m.remember(0, "y", {}, "observed", 0.9, salience=0.9)
        now = 30 * 1440
        sa, sb = m.strength(m.memories[0], now), m.strength(m.memories[1], now)
        self.assertAlmostEqual(sa, 31 ** -0.35, places=6)
        self.assertGreater(sb, sa)
        m.remember(now, "z", {}, "observed", 0.9)
        m.remember(now, "w", {}, "observed", 0.9)
        self.assertNotIn(a, [x["id"] for x in m.memories])
        self.assertIn(b, [x["id"] for x in m.memories])

    def test_belief_revision_keeps_history(self):
        """Rules: MIND-BELIEF-01. A revised belief keeps earlier versions (up to the limit) with its
        source and evidence."""
        m = Mind()
        m.believe(10, "who:fig1", 6, 0.3, "inferred", [4])
        m.believe(40, "who:fig1", 9, 0.8, "told", [7], note="told by Eli")
        h = m.beliefs["who:fig1"]
        self.assertEqual([v["value"] for v in h], [6, 9])
        self.assertEqual(m.belief("who:fig1")["source"], "told")
        with self.assertRaises(ValueError):
            m.remember(0, "x", {}, "telepathy", 1.0)

    def test_relationship_changes_logged_and_promise_counts(self):
        """Rules: MIND-REL-01. Every change is logged with its cause; trust in promises is a
        count pair that adjust() refuses to treat as a number."""
        m = Mind()
        m.adjust(5, 2, "affection", 0.3, 11, "helped")
        m.adjust(6, 2, "affection", 2.0, 12, "clamped")
        self.assertEqual(m.r(2)["affection"], 1.0)
        self.assertEqual([h["event"] for h in m.rel_history["2"]], [11, 12])
        with self.assertRaises(TypeError):
            m.adjust(7, 2, "trust_promises", 0.1)
        m.record_promise(8, 2, True, 13)
        m.record_promise(9, 2, False, 14)
        self.assertEqual(m.r(2)["trust_promises"], [2.0, 2.0])

    def test_histories_stay_bounded_and_keep_net_change(self):
        """Rules: MIND-REL-01, MIND-BELIEF-01. Daily fading is merged into one entry per run of days,
        so the logged net change equals the real change; beyond the limits the oldest relationship
        entries and belief versions are dropped and counted; the latest belief is unchanged."""
        from worldsim.world import mind as M
        m = Mind()
        m.adjust(0, 2, "resentment", 0.6, 1, "felt ignored")
        start = m.r(2)["resentment"]
        for d in range(1, 31):
            m.relax_resentment(d * 1440, 1.0)
        hist = m.rel_history["2"]
        net = sum(h["to"] - h["from"] for h in hist if h["field"] == "resentment")
        self.assertAlmostEqual(net, m.r(2)["resentment"], places=9)
        self.assertEqual(sum(1 for h in hist if h["why"] == "time passed" and h["field"] == "resentment"), 1)
        self.assertLess(m.r(2)["resentment"], start)
        for i in range(M.REL_HISTORY_KEEP + 30):
            m.adjust(i, 3, "familiarity", 0.0001, i, "met")
        self.assertEqual(len(m.rel_history["3"]), M.REL_HISTORY_KEEP)
        self.assertEqual(m.history_dropped["rel:3"], 30)
        for i in range(M.BELIEF_VERSIONS_KEEP + 7):
            m.believe(i, "well_low", i % 2 == 0, 0.6, "observed")
        self.assertEqual(len(m.beliefs["well_low"]), M.BELIEF_VERSIONS_KEEP)
        self.assertEqual(m.history_dropped["belief:well_low"], 7)
        self.assertEqual(m.belief("well_low")["t"], M.BELIEF_VERSIONS_KEEP + 6)
        self.assertEqual(Mind.from_dict(m.to_dict()).history_dropped, m.history_dropped)

    def test_affection_fades_without_contact(self):
        """Rules: MIND-REL-01. Like resentment, affection relaxes towards zero (tau 90 days), so
        frequent contact settles below the ceiling instead of reaching 0.99+ (found in 90-day runs)."""
        from worldsim.world import mind as M
        m = Mind()
        m.adjust(0, 2, "affection", 0.8, None, "seed")
        m.relax_resentment(1440, 90.0)
        self.assertAlmostEqual(m.r(2)["affection"], 0.8 * math.exp(-1), places=4)
        a = 0.0
        for _ in range(365):          # ten saturating increments of 0.02 a day, then a day's fading
            for _ in range(10):
                a += 0.02 * (1.0 - a)
            a *= math.exp(-1 / M.AFFECTION_TAU_DAYS)
        self.assertLess(a, 0.99)

    def test_resentment_fades_and_increments_diminish(self):
        """Rules: MIND-REL-01. Without new grievances resentment relaxes with time constant
        RESENTMENT_TAU_DAYS, and each relaxation is logged. Grievance increments shrink as
        resentment nears its ceiling, so repeated snubs do not pin it at 1.0. Found after
        acceptance G showed 3 of 5 ordinary runs reaching the cap within 14 days."""
        import math
        from worldsim.world.mind import RESENTMENT_TAU_DAYS
        m = Mind()
        m.adjust(0, 3, "resentment", 0.8, 1, "felt ignored")
        for day in range(1, 8):
            m.relax_resentment(day * 1440, 1.0)
        expect = 0.8 * math.exp(-7 / RESENTMENT_TAU_DAYS)
        self.assertAlmostEqual(m.r(3)["resentment"], expect, places=4)
        self.assertEqual(m.rel_history["3"][-1]["why"], "time passed")
        # Diminishing increments: twenty strong grievances in a row stay below the ceiling.
        m2 = Mind()
        for i in range(20):
            m2.add_grievance(i, 5, 0.25, i, "felt ignored")
        self.assertLess(m2.r(5)["resentment"], 1.0)
        self.assertGreater(m2.r(5)["resentment"], 0.9)
        # Positive affection from repeated small pleasant moments saturates too (G found
        # Eli->Juno pinned at 1.0 by 78 small increments in 14 days).
        m3 = Mind()
        m3.adjust(0, 6, "affection", 0.3, 0, "seeded")
        for i in range(80):
            m3.adjust(i + 1, 6, "affection", 0.02, i, "shared a laugh", saturating=True)
        self.assertLess(m3.r(6)["affection"], 0.9)
        self.assertGreater(m3.r(6)["affection"], 0.6)
        m3.adjust(100, 6, "affection", -0.1, 99, "felt ignored", saturating=True)
        self.assertAlmostEqual(m3.rel_history["6"][-1]["from"] - m3.r(6)["affection"], 0.1, places=5)


class TestSettlement(unittest.TestCase):
    def setUp(self):
        self.w = World(1)
        self.dara = self.w.people[4]["body"].mobility.to_dict()
        self.bo = self.w.people[2]["body"].mobility.to_dict()

    def test_level_entrance_makes_hall_reachable_for_wheelchair(self):
        """Rules: ROUTE-COST-01. Before: every route to the hall has steps, so none is feasible
        for Dara; levelling the side door creates one via the hill road (5-6 percent slopes,
        within the 8.33 percent ramp limit). A walker's route is unaffected in feasibility."""
        e = {k: dict(v) for k, v in self.w.edges.items()}
        self.assertIsNone(S.plan_route("home_4", "hall", e, self.dara, False, 0, 1.0))
        self.assertIsNotNone(S.plan_route("home_1", "hall", e, self.bo, False, 0, 1.0))
        e["hall_side_door"]["steps"] = 0
        r = S.plan_route("home_4", "hall", e, self.dara, False, 0, 1.0)
        self.assertEqual([l["edge"] for l in r["legs"]], ["lane_4", "hill_road", "hall_side_door"])
        e["hill_road"]["slope_pct"] = 9.0
        self.assertIsNone(S.plan_route("home_4", "hall", e, self.dara, False, 0, 1.0))

    def test_mud_slows_dirt_paths_only(self):
        """Rules: ROUTE-COST-01. Rain makes dirt paths slower (mud factor); paved paths are
        unchanged."""
        dirt, paved = self.w.edges["hill_road"], self.w.edges["lane_1"]
        self.assertGreater(S.edge_traverse(self.bo, dirt, True, 0, 1)["time_s"], S.edge_traverse(self.bo, dirt, False, 0, 1)["time_s"])
        self.assertEqual(S.edge_traverse(self.bo, paved, True, 0, 1)["time_s"], S.edge_traverse(self.bo, paved, False, 0, 1)["time_s"])

    def test_weather_season_water_and_crops(self):
        """Rules: ENV-WEATHER-01, ENV-TEMP-01, ENV-WATER-01, ENV-CROP-01. Two simulated years:
        midsummer is warmer than midwinter by more than 10 C; the wet-day fraction lies in
        0.25..0.65; the well never leaves [0, capacity]; gardens grow only above 5 C."""
        s = sky.StarSystem()
        env = S.new_env(s, 0)
        rng = Stream(key_hash(2, "env"))
        recs = [S.env_daily(env, s, d * 1440, rng) for d in range(730)]
        summer = statistics.mean(r["temp_c"] for r in recs[365 + 190:365 + 220])
        winter = statistics.mean(r["temp_c"] for r in recs[365 + 10:365 + 40])
        self.assertGreater(summer - winter, 10)
        wet = sum(1 for r in recs if r["rain_mm"] > 0) / len(recs)
        self.assertTrue(0.25 < wet < 0.65, wet)
        self.assertTrue(all(0 <= r["well_l"] <= S.WELL_CAPACITY_L for r in recs))
        for a, b in zip(recs, recs[1:]):
            if b["temp_c"] <= 5.0:
                self.assertLessEqual(b["garden_kcal"], a["garden_kcal"] + 1)

    def test_food_supply_feeds_the_settlement_through_winters(self):
        """Rules: ENV-CROP-01. Design check of the food budget, which the 90-day smoke runs showed
        was about 30 times too small (everyone stopped eating after a week). Ten residents draw
        20,000 kcal a day from the spring start for three years with no rationing or trade: the
        median yearly harvest exceeds the need by at least 10 percent, and at most 1 of 40 weather
        sequences empties the granary (design target: fewer than 2 in 100)."""
        need_day = 10 * 2000.0
        s = sky.StarSystem()
        ratios, empty = [], 0
        for seed in range(2, 42):
            env = S.new_env(s, 120 * 1440)
            rng = Stream(key_hash(seed, "env"))
            produced, lowest = 0.0, env["garden_kcal"]
            for d in range(120, 120 + 3 * 365):
                before = env["garden_kcal"]
                S.env_daily(env, s, d * 1440, rng)
                produced += env["garden_kcal"] - before * (1.0 - S.GRANARY_LOSS_PER_DAY)
                env["garden_kcal"] -= need_day
                lowest = min(lowest, env["garden_kcal"])
                if (d - 120) % 365 == 364:
                    ratios.append(produced / (need_day * 365))
                    produced = 0.0
            empty += lowest < 0
        self.assertGreaterEqual(statistics.median(ratios), 1.1)
        self.assertLessEqual(empty, 1)


if __name__ == "__main__":
    unittest.main()

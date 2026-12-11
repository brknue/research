"""Mood and loneliness: what moves them, how they relax, and how they change choices."""
import math
import unittest

from worldsim.world import mind as M
from worldsim.world import scenarios as SC
from worldsim.world.world import World, BODY_TICK_MIN


def options(p, situation):
    rec = next(d for d in reversed(p["decisions"]) if d["situation"].startswith(situation))
    return {o["action"]: o for o in rec["options"]}


def decide_at(lonely, low_mood=0.0, hour=10):
    w = World(1)
    w.t = (w.t // 1440) * 1440 + hour * 60
    p = w.people[1]
    p["act"] = None
    p["mind"].mood["loneliness"] = lonely
    p["mind"].mood["valence"] = -low_mood
    p["mind"].r(2)["affection"] = 0.8                      # someone to visit
    p["last_seen"]["2"] = w.t - 3 * 1440
    w.decide(p)
    return options(p, "next activity")


class TestMood(unittest.TestCase):
    def test_feelings_toward_people_move_the_mood(self):
        """Rules: MIND-MOOD-01. More warmth or gratitude toward someone lifts the mood by MOOD_W_WARM x the change;
        more resentment lowers it by MOOD_W_RESENT x the change; fading with time does neither. Each change is
        logged with its cause, the log is bounded, and mood survives a save."""
        m = M.Mind()
        m.adjust(0, 2, "gratitude", 0.15, 7, "brought water")
        self.assertAlmostEqual(m.mood["valence"], M.MOOD_W_WARM * 0.15, places=6)
        self.assertEqual(m.mood_history[-1]["why"], "brought water")
        m.adjust(1, 3, "resentment", 0.2, 8, "snubbed")
        self.assertAlmostEqual(m.mood["valence"], M.MOOD_W_WARM * 0.15 - M.MOOD_W_RESENT * 0.2, places=6)
        v = m.mood["valence"]
        m.adjust(2, 2, "affection", 0.1, None, "time passed")
        m.adjust(2, 2, "affection", -0.05, None, "argued")
        self.assertEqual(m.mood["valence"], v)
        for i in range(M.MOOD_HISTORY_KEEP + 10):
            m.mood_impulse(i, 0.001, "x")
        self.assertEqual(len(m.mood_history), M.MOOD_HISTORY_KEEP)
        m2 = M.Mind.from_dict(m.to_dict())
        self.assertEqual((m2.mood, m2.mood_history), (m.mood, m.mood_history))

    def test_mood_relaxes_toward_the_body_and_loneliness_follows_company(self):
        """Rules: MIND-MOOD-01. Each body tick the mood moves toward -(0.4 unwell + 0.03 pain + 0.3 weakness) by the
        share 1 - exp(-tick / MOOD_TAU_MIN). Out of conversation loneliness closes 1 - exp(-tick / tau) of the gap
        to 1, tau = LONELY_TAU_MIN x (1.5 - extraversion); in conversation it falls by exp(-tick / LONELY_RELIEF_MIN);
        asleep it does not change."""
        w = World(1)
        p = w.people[1]
        p["felt"].update({"unwell": 0.5, "pain": 2.0, "weak_from_hunger": 0.0})
        p["mind"].mood["valence"] = 0.3
        p["act"], p["body"].asleep = None, False
        p["mind"].mood["loneliness"] = 0.2
        w._mood_tick(p)
        target = -(SC.MOOD_W_UNWELL * 0.5 + SC.MOOD_W_PAIN * 2.0)
        k = 1 - math.exp(-BODY_TICK_MIN / SC.MOOD_TAU_MIN)
        self.assertAlmostEqual(p["mind"].mood["valence"], 0.3 + (target - 0.3) * k, places=5)
        tau = SC.LONELY_TAU_MIN * (1.5 - p["traits"]["extraversion"])
        self.assertAlmostEqual(p["mind"].mood["loneliness"], 0.2 + 0.8 * (1 - math.exp(-BODY_TICK_MIN / tau)), places=5)
        p["act"] = {"kind": "conversation"}
        L = p["mind"].mood["loneliness"]
        w._mood_tick(p)
        self.assertAlmostEqual(p["mind"].mood["loneliness"], L * math.exp(-BODY_TICK_MIN / SC.LONELY_RELIEF_MIN), places=5)
        p["act"], p["body"].asleep = None, True
        L = p["mind"].mood["loneliness"]
        w._mood_tick(p)
        self.assertEqual(p["mind"].mood["loneliness"], L)

    def test_loneliness_and_low_mood_change_daily_choices(self):
        """Rules: MIND-MOOD-01. Loneliness L raises visiting a friend by W_LONELY_VISIT x L and going to the market by
        W_LONELY_MARKET x L; a low mood (valence -v) raises resting by W_LOW_MOOD_REST x v and lowers working by
        W_LOW_MOOD_WORK x v. Each appears among the option's terms."""
        a, b = decide_at(0.0), decide_at(0.5)
        self.assertAlmostEqual(b["visit_friend"]["utility"] - a["visit_friend"]["utility"], SC.W_LONELY_VISIT * 0.5, places=3)
        self.assertAlmostEqual(b["market"]["utility"] - a["market"]["utility"], SC.W_LONELY_MARKET * 0.5, places=3)
        self.assertEqual(b["market"]["terms"]["loneliness"], 0.5)
        c = decide_at(0.0, low_mood=0.5)
        self.assertAlmostEqual(c["rest"]["utility"] - a["rest"]["utility"], SC.W_LOW_MOOD_REST * 0.5, places=3)
        self.assertAlmostEqual(a["work"]["utility"] - c["work"]["utility"], SC.W_LOW_MOOD_WORK * 0.5, places=3)
        self.assertEqual(c["rest"]["terms"]["low_mood"], 0.5)

    def test_loneliness_and_mood_change_social_choices(self):
        """Rules: MIND-MOOD-01. After a greeting, proposing to talk gains W_LONELY_TALK x loneliness + W_MOOD_TALK x
        mood and accepting gains W_LONELY_ACCEPT x the other's loneliness; going up to a stranger gains
        W_LONELY_STRANGER x loneliness; greeting someone recognised gains W_LONELY_GREET x loneliness. A greeting
        that is noticed eases both people's loneliness by LONELY_GREET_RELIEF."""
        res = {}
        for L in (0.0, 0.5):
            w = World(1)
            p, q = w.people[1], w.people[2]
            for x in (p, q):
                x["place"], x["pos"], x["act"] = "square", [0.0, 0.0], None
                x["mind"].mood["loneliness"] = L
            p["mind"].mood["valence"] = L
            w._maybe_converse(p, q, 0)
            res[L] = options(p, "after greeting")["propose_talk"]["utility"]
            if any(d["situation"].endswith("wants to talk") for d in q["decisions"]):
                res[(L, "q")] = options(q, w.called(q, p) + " wants to talk")["accept"]["utility"]
        self.assertAlmostEqual(res[0.5] - res[0.0], SC.W_LONELY_TALK * 0.5 + SC.W_MOOD_TALK * 0.5, places=3)
        if (0.0, "q") in res and (0.5, "q") in res:
            self.assertAlmostEqual(res[(0.5, "q")] - res[(0.0, "q")], SC.W_LONELY_ACCEPT * 0.5, places=3)
        st = {}
        for L in (0.0, 0.5):
            n = World(1, {"scenario": SC.NEWCOMERS_ID})
            p, q = n.people[1], n.people[2]
            for x in (p, q):
                x["place"], x["pos"], x["act"] = "square", [0.0, 0.0], None
            p["mind"].mood["loneliness"] = L
            n._meet_stranger(p, q, {}, {"dist_m": 5.0})
            st[L] = options(p, "a stranger")["approach_stranger"]["utility"]
        self.assertAlmostEqual(st[0.5] - st[0.0], SC.W_LONELY_STRANGER * 0.5, places=3)
        gr = {}
        for L in (0.0, 0.5):
            w = World(1)
            p, q = w.people[1], w.people[2]
            for x in (p, q):
                x["place"], x["pos"], x["act"] = "square", [0.0, 0.0], None
            p["mind"].mood["loneliness"] = L
            w._social_after_percept(p, q, {"level": "identified", "id_guess": 2, "id_conf": 0.9}, {"dist_m": 3.0}, None)
            gr[L] = options(p, "recognised")["greet"]["utility"]
        self.assertAlmostEqual(gr[0.5] - gr[0.0], SC.W_LONELY_GREET * 0.5, places=3)
        w = World(1)
        p, q = w.people[1], w.people[2]
        for x in (p, q):
            x["place"], x["pos"], x["act"] = "home_2", [0.0, 0.0], None
            x["mind"].mood["loneliness"] = 0.5
        ev = w.log.get_live(w.greet(p, q, None))
        self.assertTrue(ev["data"]["recipient_noticed"])
        self.assertAlmostEqual(q["mind"].mood["loneliness"], 0.5 - SC.LONELY_GREET_RELIEF, places=6)

    def test_in_a_running_world_moods_stay_in_range_and_have_causes(self):
        """Rules: MIND-MOOD-01. Over two weeks of seed 1 every mood stays in [-1, 1] and loneliness in [0, 1]; both
        move; every logged mood change names its cause; and the state survives a save."""
        w = World(1)
        w.run_until(w.t + 14 * 1440)
        for p in w.people.values():
            m = p["mind"].mood
            self.assertTrue(-1 <= m["valence"] <= 1 and 0 <= m["loneliness"] <= 1)
            self.assertTrue(all(h["why"] for h in p["mind"].mood_history))
        self.assertTrue(any(p["mind"].mood["loneliness"] > 0.05 for p in w.people.values()))
        self.assertTrue(any(p["mind"].mood_history for p in w.people.values()))
        w2 = World.from_dict(w.to_dict())
        self.assertEqual(w2.people[3]["mind"].mood, w.people[3]["mind"].mood)


if __name__ == "__main__":
    unittest.main()

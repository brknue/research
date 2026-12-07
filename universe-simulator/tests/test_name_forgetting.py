"""Forgetting names: names heard but rarely used fade; failing to recall one leaves it out and may lead to asking again."""
import math
import unittest

from worldsim.world import scenarios as SC
from worldsim.world.world import World

HEARD = {"heard": True, "understood": True}
DAY = 1440


def newcomers():
    return World(1, {"scenario": SC.NEWCOMERS_ID})


class TestNameForgetting(unittest.TestCase):
    def test_retention_fades_and_rehearsal_slows_it(self):
        """Rules: SOC-NAME-02. A newly learned name is recalled with probability exp(-days / NAME_TAU_DAYS); each
        time it is heard again the time constant grows by one NAME_TAU_DAYS. Names of people one has lived with
        and of people one knows well do not fade."""
        w = newcomers()
        ana = w.people[1]
        self.assertEqual(w.name_retention(ana, 2), 0.0)                   # no name believed
        w._hear_name(ana, 2, "Bo", HEARD, 0, "self")
        self.assertEqual(ana["name_memory"]["2"]["n"], 0)
        t0 = w.t
        w.t = t0 + 3 * DAY
        self.assertAlmostEqual(w.name_retention(ana, 2), math.exp(-3 / SC.NAME_TAU_DAYS), places=6)
        w._hear_name(ana, 2, "Bo", HEARD, 0, "self")                      # heard again: rehearsed
        self.assertEqual(ana["name_memory"]["2"]["n"], 1)
        w.t += 3 * DAY
        self.assertAlmostEqual(w.name_retention(ana, 2), math.exp(-3 / (2 * SC.NAME_TAU_DAYS)), places=6)
        ana["mind"].r(2)["familiarity"] = SC.NAME_SECURE_FAMILIARITY
        self.assertEqual(w.name_retention(ana, 2), 1.0)
        self.assertEqual(w.name_retention(w.people[6], 9), 1.0)            # family (Fen and Ivo): seeded, never fades
        v = World(1)
        self.assertTrue(all(v.name_retention(p, q) == 1.0 for p in v.people.values() for q in v.people
                            if q != p["id"] and v.known_name(p, q)))

    def test_recalling_or_drawing_a_blank(self):
        """Rules: SOC-NAME-02. A name that comes to mind is rehearsed; one that does not is recorded as a blank,
        stays believed, and is left out of a greeting."""
        w = newcomers()
        ana, bo = w.people[1], w.people[2]
        w._hear_name(ana, 2, "Bo", HEARD, 0, "self")
        w.t += 1                                                           # a minute later: retention just below 1
        self.assertEqual(w.recall_name(ana, 2), "Bo")
        self.assertEqual(ana["name_memory"]["2"]["n"], 1)
        ana["name_memory"]["2"]["last"] = w.t - 100 * DAY                  # long unused: retention ~ 0
        self.assertIsNone(w.recall_name(ana, 2))
        self.assertEqual(w.known_name(ana, 2), "Bo")                       # still believed; it may come back
        self.assertEqual(ana["name_blank"]["2"], w.t)
        self.assertEqual(w.log.kind_counts.get("could_not_recall_name"), 1)
        for p in (ana, bo):
            p["place"], p["pos"], p["act"] = "home_2", [0.0, 0.0], None
        ev = w.log.get_live(w.greet(ana, bo, None))
        self.assertIsNone(ev["data"]["name_used"])

    def test_asking_again_after_a_blank(self):
        """Rules: SOC-NAME-02, SOC-NAME-01. Within NAME_BLANK_MIN of failing to recall someone's name a person may
        ask it again, at NAME_ASK_AGAIN_COST less utility than asking a name they never knew; later they do not."""
        w = newcomers()
        ana, bo = w.people[1], w.people[2]
        w._hear_name(ana, 2, "Bo", HEARD, 0, "self")
        c = {"place": "square"}
        self.assertNotIn("ask_name", [t for t, _, _ in w._name_topics(ana, bo, c)])   # known, confident
        ana["name_blank"] = {"2": w.t}
        opts = {t: (u, k) for t, u, k in w._name_topics(ana, bo, c)}
        self.assertTrue(opts["ask_name"][1]["again"])
        base = 0.5 + 0.2 * ana["traits"]["extraversion"] + 0.2
        self.assertAlmostEqual(opts["ask_name"][0], base - SC.NAME_ASK_AGAIN_COST, places=6)
        w.t += SC.NAME_BLANK_MIN + 1
        self.assertNotIn("ask_name", [t for t, _, _ in w._name_topics(ana, bo, {"place": "square"})])

    def test_names_from_living_together_survive_disuse_and_a_forgotten_name_is_not_called(self):
        """Rules: SOC-NAME-02, SOC-NAME-01. A name known from living together stays at retention 1 even after it
        has been heard again and gone unused, and even with low familiarity. Calling out to an uncertain figure
        needs a name that comes to mind now, not only one once learned."""
        v = World(1)
        ana = v.people[1]
        v._hear_name(ana, 2, "Bo", HEARD, 0, "self")                      # heard again: now has a memory record
        ana["name_memory"]["2"]["last"] = v.t - 100 * DAY
        ana["mind"].r(2)["familiarity"] = 0.3
        self.assertEqual(v.name_retention(ana, 2), 1.0)
        for forgotten in (False, True):
            w = newcomers()
            ana, bo = w.people[1], w.people[2]
            ana["place"] = bo["place"] = "square"
            w._hear_name(ana, 2, "Bo", HEARD, 0, "self")
            ana["mind"].r(2)["affection"] = 0.5
            w.t += 1
            if forgotten:
                ana["name_memory"]["2"]["last"] = w.t - 100 * DAY
            wm = {"t": w.t, "handle": "h", "level": "appearance", "id_guess": 2, "id_conf": 0.3}
            w._social_after_percept(ana, bo, wm, {"dist_m": 10.0}, None)
            rec = ana["decisions"][-1]
            self.assertTrue(rec["situation"].startswith("uncertain figure"))
            self.assertEqual("call_out" in {o["action"] for o in rec["options"]}, not forgotten)

    def test_in_a_running_world_newcomers_forget_and_villagers_do_not(self):
        """Rules: SOC-NAME-02. In two weeks of the newcomers scenario people sometimes cannot recall a name they
        learned; in the village, where everyone has lived together, nobody does. Name memory survives a save."""
        w = newcomers()
        w.run_until(w.t + 14 * DAY)
        self.assertGreater(w.log.kind_counts.get("could_not_recall_name", 0), 0)
        w2 = World.from_dict(w.to_dict())
        self.assertEqual(w2.people[1].get("name_memory"), w.people[1].get("name_memory"))
        v = World(1)
        v.run_until(v.t + 14 * DAY)
        self.assertEqual(v.log.kind_counts.get("could_not_recall_name", 0), 0)


if __name__ == "__main__":
    unittest.main()

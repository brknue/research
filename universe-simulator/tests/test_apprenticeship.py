"""Learning a craft: asking, the maker's recorded choice, lessons, practice alone, and apprentice-made lenses."""
import unittest

from worldsim.world import scenarios as SC
from worldsim.world.world import World

ACT = {"data": {"craft": "lens_grinding", "teacher": 4}}


def at_work(w, pid):
    p = w.people[pid]
    p["place"] = "workshop"
    p["act"] = {"id": -1, "kind": "work", "data": {"craft": "lens_grinding"}}


def apprentice(w, learner=10, maker=4):
    w.people[learner]["apprentice_of"] = maker
    w.people[learner]["mind"].skills.setdefault("lens_grinding", 0.0)
    return w.people[learner], w.people[maker]


class TestApprenticeship(unittest.TestCase):
    def test_skill_closes_a_fixed_share_of_the_gap_and_needs_a_teacher_or_the_method(self):
        """Rules: SKILL-LEARN-01. Without the teacher and before the method is known nothing is learned and the
        learner remembers the struggle. A taught session closes LEARN_RATE_TAUGHT x teaching/0.5 of the gap to full
        skill and teaches the method; practice alone then closes LEARN_RATE_PRACTICE of the gap. The teacher's
        teaching skill grows by its own rule."""
        w = World(1)
        learner, maker = apprentice(w)
        maker["place"] = "home_4"
        w._lesson(learner, ACT)
        self.assertEqual(learner["mind"].skills["lens_grinding"], 0.0)
        self.assertEqual(w.log.kind_counts.get("could_not_practise"), 1)
        self.assertEqual(learner["mind"].memories[-1]["kind"], "struggled")
        at_work(w, 4)
        learner["mind"].skills["lens_grinding"] = 0.6        # mid-way, where a fixed step and a share of the gap differ
        for _ in range(3):
            s0 = learner["mind"].skills["lens_grinding"]
            t0 = maker["mind"].skills.get("teaching", SC.TEACHING_DEFAULT)
            w._lesson(learner, ACT)
            s1 = learner["mind"].skills["lens_grinding"]
            self.assertAlmostEqual((1 - s1) / (1 - s0), 1 - SC.LEARN_RATE_TAUGHT * t0 / 0.5, places=4)
            self.assertAlmostEqual(maker["mind"].skills["teaching"], t0 + SC.TEACHING_GAIN * (1 - t0), places=5)
        self.assertEqual(learner["mind"].knowledge["lens_grinding_method"]["by"], 4)
        maker["place"] = "home_4"
        s0 = learner["mind"].skills["lens_grinding"]
        w._lesson(learner, ACT)
        self.assertAlmostEqual((1 - learner["mind"].skills["lens_grinding"]) / (1 - s0), 1 - SC.LEARN_RATE_PRACTICE, places=4)
        self.assertEqual(w.log.kind_counts.get("lesson"), 3)
        self.assertEqual(w.log.kind_counts.get("practised_alone"), 1)

    def test_teaching_slows_the_makers_orders_and_own_work_does_not_teach_the_craft(self):
        """Rules: SKILL-LEARN-01. With an apprentice at a lesson in the workshop, the maker's progress on an order
        is TEACHING_COST times what it is without one. An apprentice cannot choose to grind lenses as work (they
        go to lessons); work at another craft raises that craft only, not the one they are learning."""
        progress = []
        for with_apprentice in (False, True):
            w = World(1)
            learner, maker = apprentice(w)
            w.orders["order-x"] = {"id": "order-x", "for": 1, "maker": 4, "progress": 0.0, "since": w.t,
                                   "powers": [-2.5, -2.5], "fit_error": 0.0, "cause": 0}
            at_work(w, 4)
            if with_apprentice:
                learner["place"] = "workshop"
                learner["act"] = {"id": -2, "kind": "apprentice", "data": dict(ACT["data"])}
            w._work_effects(maker, maker["act"])
            progress.append(w.orders["order-x"]["progress"])
        self.assertGreater(progress[0], 0.0)
        self.assertAlmostEqual(progress[1] / progress[0], SC.TEACHING_COST, places=2)
        w = World(1)
        learner, _ = apprentice(w)
        learner["mind"].skills["lens_grinding"] = 0.2
        carry = learner["mind"].skills["water_carrying"]
        self.assertNotIn("lens_grinding", [c for c, _, _ in w._craft_options(learner)])
        trade0 = learner["mind"].skills.get("trading", 0.0)
        w._work_effects(learner, {"kind": "work", "data": {"craft": "trading"}})
        self.assertEqual(learner["mind"].skills["lens_grinding"], 0.2)
        self.assertEqual(learner["mind"].skills["water_carrying"], carry)
        self.assertGreater(learner["mind"].skills["trading"], trade0)

    def test_asking_records_the_makers_choice_and_the_apprenticeship_survives_a_save(self):
        """Rules: SKILL-LEARN-01. Only someone of the asking age who is not a maker or child asks; the maker's
        answer is a recorded decision with every option and term; after asking, the same request waits out the
        cool-down; an accepted apprenticeship, the skill and the method survive saving and loading."""
        w = World(1)
        learner, maker = w.people[10], w.people[4]
        self.assertIsNotNone(w._learn_interest(learner, maker))
        self.assertIsNone(w._learn_interest(w.people[7], maker))        # a child
        self.assertIsNone(w._learn_interest(maker, maker))             # the maker herself
        self.assertIsNone(w._learn_interest(learner, w.people[1]))     # a potter does not teach lens making
        maker["mind"].r(10)["affection"] = 3.0                         # make acceptance near certain
        eid = w.add_event("utterance", [10, 4], {"topic": "ask_to_learn"})
        w._apprentice_request(learner, maker, eid)
        self.assertEqual(learner.get("apprentice_of"), 4)
        rec = maker["decisions"][-1]
        self.assertEqual([o["action"] for o in rec["options"]], ["take_apprentice", "decline_apprentice"])
        self.assertEqual(rec["chosen"], "take_apprentice")
        self.assertIn("kin", rec["options"][0]["terms"])
        self.assertIsNone(w._learn_interest(learner, maker))
        at_work(w, 4)
        w._lesson(learner, ACT)
        w2 = World.from_dict(w.to_dict())
        q = w2.people[10]
        self.assertEqual(q["apprentice_of"], 4)
        self.assertEqual(q["mind"].skills["lens_grinding"], learner["mind"].skills["lens_grinding"])
        self.assertIn("lens_grinding_method", q["mind"].knowledge)
        wd = World(1)
        wd.people[4]["mind"].r(10)["affection"] = -3.0                  # make a refusal near certain
        wd._apprentice_request(wd.people[10], wd.people[4], wd.add_event("utterance", [10, 4], {"topic": "ask_to_learn"}))
        self.assertIsNone(wd.people[10].get("apprentice_of"))
        self.assertEqual(wd.people[10]["mind"].memories[-1]["kind"], "declined")
        self.assertIsNone(wd._learn_interest(wd.people[10], wd.people[4]))   # refused: waits out the cool-down
        w3 = World(1)
        w3.people[10]["asked_to_learn"] = {"4": w3.t - SC.ASK_TO_LEARN_COOLDOWN_MIN + 1}
        self.assertIsNone(w3._learn_interest(w3.people[10], w3.people[4]))
        w3.people[10]["asked_to_learn"] = {"4": w3.t - SC.ASK_TO_LEARN_COOLDOWN_MIN}
        self.assertIsNotNone(w3._learn_interest(w3.people[10], w3.people[4]))

    def test_crossing_the_threshold_is_known_and_lets_the_apprentice_make_lenses(self):
        """Rules: SKILL-LEARN-01. Below ORDER_SKILL_MIN an apprentice's sessions do not advance orders. The lesson
        that crosses it is a recorded milestone; the teacher and the learner's household then trust the skill, and
        later sessions advance the apprentice's own orders."""
        w = World(1)
        learner, maker = apprentice(w)
        w.orders["order-a"] = {"id": "order-a", "for": 1, "maker": 10, "progress": 0.0, "since": w.t,
                               "powers": [-2.5, -2.5], "fit_error": 0.0, "cause": 0}
        at_work(w, 4)
        learner["place"] = "workshop"
        learner["mind"].skills["lens_grinding"] = SC.ORDER_SKILL_MIN - 0.02
        w._lesson(learner, ACT)
        self.assertLess(learner["mind"].skills["lens_grinding"], SC.ORDER_SKILL_MIN)
        self.assertEqual(w.orders["order-a"]["progress"], 0.0)
        self.assertNotIn("lens_grinding", maker["mind"].r(10)["trust_skill"])
        learner["mind"].skills["lens_grinding"] = SC.ORDER_SKILL_MIN - 0.0005
        w._lesson(learner, ACT)
        self.assertEqual(w.log.kind_counts.get("skill_milestone"), 1)
        self.assertGreaterEqual(maker["mind"].r(10)["trust_skill"]["lens_grinding"], SC.ORDER_SKILL_MIN)
        self.assertGreater(w.orders["order-a"]["progress"], 0.0)


if __name__ == "__main__":
    unittest.main()

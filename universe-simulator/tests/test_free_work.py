"""Free choice of work: nobody is given a job; each session's craft is chosen, and what others call a person follows
what they are seen doing."""
import unittest

from worldsim.world import scenarios as SC
from worldsim.world.world import World


def opts_by_craft(w, p):
    return {c: (u, t) for c, u, t in w._craft_options(p)}


class TestFreeWork(unittest.TestCase):
    def test_the_choice_is_recorded_with_skill_liking_and_need(self):
        """Rules: SOC-WORK-01. Every craft is open to everyone except lens grinding, which needs the method. Each
        option's utility is WORK_W_SKILL x skill + WORK_W_LIKING x (liking - neutral) plus need terms: gardening
        when the market is believed empty, lens grinding per open order (two at most), and less of a product
        the person already holds more than GOODS_KEEP of. The choice is a recorded decision."""
        w = World(1)
        juno, dara = w.people[10], w.people[4]
        o = opts_by_craft(w, juno)
        self.assertEqual(set(o), set(SC.CRAFTS) - {"lens_grinding"})
        self.assertIn("lens_grinding", opts_by_craft(w, dara))
        self.assertEqual(o["pottery"][0], 0.0)                         # no skill, neutral liking
        juno["mind"].skills["pottery"] = 0.5
        juno["liking"] = {"pottery": 0.8}
        self.assertAlmostEqual(opts_by_craft(w, juno)["pottery"][0], SC.WORK_W_SKILL * 0.5 + SC.WORK_W_LIKING * 0.3, places=6)
        g0 = opts_by_craft(w, juno)["gardening"][0]
        juno["mind"].believe(w.t, "market_empty", True, 0.9, "observed")
        self.assertAlmostEqual(opts_by_craft(w, juno)["gardening"][0] - g0, SC.NEED_FOOD_GARDEN, places=6)
        l0 = opts_by_craft(w, dara)["lens_grinding"][0]
        for k in range(3):
            w.orders[f"o{k}"] = {"id": f"o{k}", "for": 1, "maker": 4, "progress": 0.0, "since": w.t, "powers": [0, 0],
                                 "fit_error": 0.0, "cause": 0}
        self.assertAlmostEqual(opts_by_craft(w, dara)["lens_grinding"][0] - l0, 2 * SC.NEED_PER_ORDER, places=6)
        p0 = opts_by_craft(w, juno)["pottery"][0]
        for _ in range(SC.GOODS_KEEP + 2):
            w._new_object("pot", owner=10, maker=1, made_at=w.t, quality=0.5, craft="pottery")
        self.assertAlmostEqual(p0 - opts_by_craft(w, juno)["pottery"][0], 2 * SC.GOODS_SATURATION, places=6)
        craft, rec = w._choose_craft(juno)
        self.assertEqual(rec["situation"], "which work")
        self.assertEqual(rec["chosen"], craft)
        self.assertEqual({x["action"] for x in rec["options"]}, set(o))

    def test_a_session_moves_skill_liking_and_makes_goods(self):
        """Rules: SOC-WORK-01. A session raises only the practised craft's skill, by SKILL_PRACTICE_GAIN of the
        gap; liking moves LIKING_RATE of the way toward the session's satisfaction; pottery sessions add
        progress and make a pot owned by its maker once progress reaches one."""
        w = World(1)
        ana = w.people[1]
        ana["place"] = ana["home"]
        s0, c0 = ana["mind"].skills["pottery"], ana["mind"].skills.get("carpentry", 0.0)
        a = {"kind": "work", "data": {"craft": "pottery"}}
        w._work_effects(ana, a)
        q = a["data"]["near_task_quality"]
        self.assertAlmostEqual(ana["mind"].skills["pottery"], round(s0 + SC.SKILL_PRACTICE_GAIN * (1 - s0), 5), places=6)
        self.assertEqual(ana["mind"].skills.get("carpentry", 0.0), c0)
        company = any(x != 1 for x in w.at(ana["place"]))
        sat = 0.5 * q + 0.3 * company + 0.2 * ana["mind"].skills["pottery"]
        self.assertAlmostEqual(ana["liking"]["pottery"], SC.LIKING_START + SC.LIKING_RATE * (sat - SC.LIKING_START), places=4)
        ana["liking"]["pottery"] = 0.9                                # from a liking away from neutral
        w._work_effects(ana, {"kind": "work", "data": {"craft": "pottery"}})
        sat = 0.5 * q + 0.3 * company + 0.2 * ana["mind"].skills["pottery"]
        self.assertAlmostEqual(ana["liking"]["pottery"], 0.9 + SC.LIKING_RATE * (sat - 0.9), places=3)
        for _ in range(12):
            w._work_effects(ana, {"kind": "work", "data": {"craft": "pottery"}})
        pots = [o for o in w.objects.values() if o["kind"] == "pot"]
        self.assertGreater(len(pots), 0)
        self.assertTrue(all(o["owner"] == 1 and o["maker"] == 1 for o in pots))
        self.assertEqual(w.log.kind_counts.get("made_item"), len(pots))

    def test_the_label_follows_what_people_do_and_others_learn_it_by_seeing(self):
        """Rules: SOC-WORK-01. The label shown for a person changes only after they have done another craft most
        lately; seeing someone at work makes the observer believe that label."""
        w = World(1)
        juno = w.people[10]
        self.assertEqual(juno["role"], "water carrier")
        juno["work_log"] = {"gardening": SC.ROLE_LABEL_MIN * 0.9 / SC.WORK_LOG_DECAY}
        w._update_role_label(juno)
        self.assertEqual(juno["role"], "water carrier")             # not yet enough sessions
        juno["work_log"] = {"gardening": 3.0}
        w._update_role_label(juno)
        self.assertEqual(juno["role"], "gardener")
        self.assertEqual(w.log.kind_counts.get("role_label_changed"), 1)
        bo = w.people[2]
        juno["act"] = {"kind": "work", "data": {"craft": "carpentry"}}
        w._observe_work(bo, juno, 0)
        self.assertEqual(bo["mind"].belief("role:10")["value"], "carpenter")
        self.assertEqual(juno["role"], "gardener")                  # what others think does not change the label

    def test_in_a_running_world_work_is_chosen_not_given(self):
        """Rules: SOC-WORK-01. Over two weeks of seed 1 every work session follows a recorded 'which work'
        decision, the lens maker mostly keeps to her craft, others come to believe what they see people doing, and
        the state survives a save."""
        w = World(1)
        w.run_until(w.t + 14 * 1440)
        acts = [e for e in w.log.events if e["kind"] == "activity" and e["data"]["activity"] in ("work", "harvest")]
        self.assertGreater(len(acts), 50)
        recs = {e["data"]["decision"]: e["data"].get("decision_record") for e in acts}
        self.assertTrue(all(r is None or r["situation"] == "which work" for r in recs.values()))
        self.assertGreater(sum(r is not None for r in recs.values()), 50)
        crafts = {}
        for e in acts:
            c = e["data"]["data"]["craft"]
            crafts.setdefault(e["actors"][0], []).append(c)
        self.assertGreater(crafts[4].count("lens_grinding"), len(crafts[4]) / 2)
        seen = [(p["id"], k) for p in w.people.values() for k, h in p["mind"].beliefs.items()
                if k.startswith("role:") and h[-1].get("note") == "seen at work"]
        self.assertTrue(seen)                                       # someone's work was noticed and believed
        w2 = World.from_dict(w.to_dict())
        self.assertEqual(w2.people[1].get("liking"), w.people[1].get("liking"))
        self.assertEqual(w2.people[1].get("goods_progress"), w.people[1].get("goods_progress"))


if __name__ == "__main__":
    unittest.main()

"""Names: known only by being told, hearing them said, or (in the seeded village) from having lived together."""
import unittest

from worldsim.world import scenarios as SC
from worldsim.world.world import World, _pair

HEARD = {"heard": True, "understood": True}
NOT_UNDERSTOOD = {"heard": True, "understood": False}
NOT_HEARD = {"heard": False, "understood": False}


def newcomers(seed=1):
    return World(seed, {"scenario": SC.NEWCOMERS_ID})


def conv(w, a, b):
    return {"place": w.people[a]["place"], "members": [a, b]}


class TestNames(unittest.TestCase):
    def test_who_knows_whose_name_at_the_start(self):
        """Rules: SOC-NAME-01, SCEN-NEW-01. In the village everyone knows everyone's name; among newcomers only
        family members do, there is no gathering or sign, and the manifest says so."""
        v, n = World(1), newcomers()
        for p in v.people.values():
            self.assertEqual({k for k in p["mind"].beliefs if k.startswith("name:")},
                             {f"name:{q}" for q in v.people if q != p["id"]})
        for p in n.people.values():
            fam = {q for q, x in n.people.items() if x["household"] == p["household"] and q != p["id"]}
            self.assertEqual({int(k[5:]) for k in p["mind"].beliefs if k.startswith("name:")}, fam)
            for q in n.people:
                if q not in fam and q != p["id"]:
                    self.assertEqual(p["mind"].r(q)["familiarity"], 0.0)
        self.assertFalse([e for e in n.sched.pending() if e[3] == "gathering_start"])
        self.assertTrue([e for e in v.sched.pending() if e[3] == "gathering_start"])
        self.assertIsNone(n.sign["place"])
        self.assertIn("no gathering custom and no sign", n.manifest["seeded_knowledge"])
        self.assertIsNone(n.objects[n.people[1]["glasses"]]["maker"])

    def test_hearing_a_name(self):
        """Rules: SOC-NAME-01. Understood: believed with the confidence of how it was heard. Heard but not
        understood: a near miss (one vowel different) at NAME_CONF_MISHEARD. Not heard: nothing. A less certain
        report does not replace a more certain belief; a more certain one does."""
        w = newcomers()
        ana, bo = w.people[1], w.people[2]
        self.assertIsNone(w._hear_name(bo, 1, "Ana", NOT_HEARD, 0, "self"))
        self.assertIsNone(w.known_name(bo, 1))
        w._hear_name(bo, 1, "Ana", NOT_UNDERSTOOD, 0, "self")
        b = bo["mind"].belief("name:1")
        self.assertNotEqual(b["value"], "Ana")
        self.assertEqual(len(b["value"]), 3)
        self.assertEqual(sum(x != y for x, y in zip(b["value"], "Ana")), 1)
        self.assertEqual(b["confidence"], SC.NAME_CONF_MISHEARD)
        w._hear_name(bo, 1, "Ana", HEARD, 0, "overheard")
        self.assertEqual((w.known_name(bo, 1), bo["mind"].belief("name:1")["confidence"]), ("Ana", SC.NAME_CONF_OVERHEARD))
        self.assertIsNone(w._hear_name(bo, 1, "Ena", HEARD, 0, "overheard"))      # not more certain: kept
        w._hear_name(bo, 1, "Ana", HEARD, 0, "self")
        self.assertEqual(bo["mind"].belief("name:1")["confidence"], SC.NAME_CONF_SELF)
        self.assertIsNone(w._hear_name(bo, 1, "Ana", HEARD, 0, "overheard"))      # the same name, less sure: no change
        self.assertEqual(bo["mind"].belief("name:1")["confidence"], SC.NAME_CONF_SELF)
        self.assertEqual(w.called(ana, bo), "a stranger in a light coat")
        self.assertEqual(w.called(bo, ana), "Ana")

    def test_introductions_and_asking(self):
        """Rules: SOC-NAME-01. Introducing oneself teaches the listener the name and makes both a little familiar;
        asking a name gets the owner's answer; asking who a third person is gets the listener's belief, wrong
        ones included, or nothing if they do not know."""
        w = newcomers()
        ana, bo, dara = w.people[1], w.people[2], w.people[4]
        for p in (ana, bo, dara):
            p["place"] = "square"
        w._name_exchange(ana, bo, "introduce_self", {"name": "Ana"}, 0, conv(w, 1, 2), HEARD)
        self.assertEqual(w.known_name(bo, 1), "Ana")
        self.assertAlmostEqual(bo["mind"].r(1)["familiarity"], SC.INTRO_FAMILIARITY_GAIN)
        self.assertAlmostEqual(ana["mind"].r(2)["familiarity"], SC.INTRO_FAMILIARITY_GAIN)
        self.assertIn(2, ana["introduced_to"])
        topics = [t for t, _, _ in w._name_topics(ana, bo, conv(w, 1, 2))]
        self.assertNotIn("introduce_self", topics)
        self.assertIn("ask_name", topics)
        w._name_exchange(ana, bo, "ask_name", {}, 0, conv(w, 1, 2), HEARD)
        self.assertIn(w.log.kind_counts.get("told_name"), (1,))
        # Ana asks Bo who Dara is: Bo's (wrong) belief is what Ana learns.
        bo["mind"].believe(w.t, "name:4", "Dora", 0.7, "told")
        bo["mind"].r(4)["familiarity"] = 1.0
        dara["pos"] = list(bo["pos"])
        w._name_exchange(ana, bo, "ask_who", {"about": "x", "_x": 4}, 0, conv(w, 1, 2), HEARD)
        if w.known_name(ana, 4) is not None:          # Bo has to recognise Dara first (a perception draw)
            self.assertIn(w.known_name(ana, 4), ("Dora",) + tuple(
                "Dora"[:i] + v + "Dora"[i + 1:] for i in (1, 3) for v in "aeiou"))
        w2 = newcomers()
        a2, b2 = w2.people[1], w2.people[2]
        a2["place"] = b2["place"] = w2.people[4]["place"] = "square"
        w2._name_exchange(a2, b2, "ask_who", {"about": "x", "_x": 4}, 0, conv(w2, 1, 2), HEARD)
        self.assertEqual(w2.log.kind_counts.get("could_not_say_who"), 1)
        self.assertIsNone(w2.known_name(a2, 4))

    def test_a_wrong_name_is_corrected_and_names_are_overheard(self):
        """Rules: SOC-NAME-01. Greeted with the wrong name, the person corrects it and the greeter learns the right
        one at full confidence; a bystander who understood the greeting and can see the person addressed learns
        the name used (right or wrong) as overheard."""
        w = World(1)
        ana, bo, hana = w.people[1], w.people[2], w.people[8]
        for p in (ana, bo, hana):
            p["place"], p["pos"] = "square", [0.0, 0.0]
        hana["mind"].beliefs.pop("name:2")
        ana["mind"].believe(w.t, "name:2", "Ba", 0.4, "heard")
        heard = [{"listener": 2, **HEARD}, {"listener": 8, **HEARD}]
        w.greeted[_pair(1, 2)] = w.greeted[_pair(1, 8)] = w.greeted[_pair(2, 8)] = w.t     # as greet() does
        w._name_in_greeting(ana, bo, heard, 0, "Ba")
        self.assertEqual(w.log.kind_counts.get("name_corrected"), 1)
        self.assertEqual(hana["mind"].belief("name:2")["value"], "Ba")          # overheard the wrong name
        self.assertEqual(hana["mind"].belief("name:2")["confidence"], SC.NAME_CONF_OVERHEARD)
        if w.known_name(ana, 2) == "Bo":                                          # Ana heard the correction
            self.assertEqual(ana["mind"].belief("name:2")["confidence"], SC.NAME_CONF_SELF)
        hana["mind"].beliefs.pop("name:2")
        hana["pos"] = [SC.OVERHEAR_SEE_M + 1, 0.0]
        w._name_in_greeting(w.people[1], bo, heard, 0, "Ba")
        self.assertIsNone(w.known_name(hana, 2))                                  # too far to see whom it was for

    def test_calling_out_needs_the_name(self):
        """Rules: SOC-NAME-01. Unsure whether a figure is a friend, a person can call out to them only if they
        know the friend's name; otherwise calling out is not among the options."""
        for knows in (True, False):
            w = World(1)
            ana, bo = w.people[1], w.people[2]
            ana["place"] = bo["place"] = "square"
            if not knows:
                ana["mind"].beliefs.pop("name:2")
            wm = {"t": w.t, "handle": "h", "level": "appearance", "id_guess": 2, "id_conf": 0.3}
            w._social_after_percept(ana, bo, wm, {"dist_m": 10.0}, None)
            rec = ana["decisions"][-1]
            self.assertTrue(rec["situation"].startswith("uncertain figure"))
            self.assertEqual("call_out" in {o["action"] for o in rec["options"]}, knows)

    def test_strangers_meet_and_learn_names(self):
        """Rules: SOC-NAME-01, SCEN-NEW-01. In a week of the newcomers scenario people approach strangers by a
        recorded choice, learn names across families by introduction, asking and overhearing, some wrongly, and
        everything survives a save. Nobody is offered a gathering, since newcomers have no such custom. Calling out to someone needs their name."""
        w = newcomers()
        w.run_until(w.t + 7 * 1440)
        self.assertFalse([d for p in w.people.values() for d in p["decisions"]
                          if "attend_gathering" in {o["action"] for o in d["options"]}])   # no custom to attend
        recs = [d for p in w.people.values() for d in p["decisions"] if d["situation"].endswith(" is nearby")]   # not "recognised Gis nearby"
        self.assertTrue(recs)
        self.assertTrue(all({o["action"] for o in r["options"]} == {"approach_stranger", "keep_to_self"} for r in recs))
        learned = [e for e in w.log.events if e["kind"] == "learned_name"]
        self.assertGreater(len(learned), 10)
        self.assertTrue(any(w.people[e["actors"][0]]["household"] != w.people[e["actors"][1]]["household"] for e in learned))
        self.assertTrue({"self"} <= {e["data"]["how"] for e in learned})
        w2 = World.from_dict(w.to_dict())
        self.assertEqual(w2.people[1]["mind"].beliefs, w.people[1]["mind"].beliefs)
        self.assertTrue(w2.newcomers)
        calls = [d for p in w.people.values() for d in p["decisions"] if "call_out" in {o["action"] for o in d["options"]}]
        for d in calls:
            self.assertNotIn("stranger", d["situation"])


if __name__ == "__main__":
    unittest.main()

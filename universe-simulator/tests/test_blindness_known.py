"""Knowing that someone is blind: who knows, how others find out, and what changes in greetings."""
import unittest

from worldsim.world import scenarios as SC
from worldsim.world.world import World, _pair

FEN = 6


def together(w, *ids, place="square"):
    for i in ids:
        w.people[i]["place"], w.people[i]["pos"], w.people[i]["act"] = place, [0.0, 0.0], None


class TestBlindnessKnown(unittest.TestCase):
    def test_who_knows_and_noticing_the_cane(self):
        """Rules: SOC-BLIND-01. In the village everyone who knows Fen well knows he is blind; among newcomers only his
        family does. Seeing his long cane tells a stranger; seeing a sighted person does not."""
        v, n = World(1), World(1, {"scenario": SC.NEWCOMERS_ID})
        self.assertTrue(all(v.believes_blind(p, FEN) for p in v.people.values() if p["id"] != FEN))
        self.assertEqual({p["id"] for p in n.people.values() if n.believes_blind(p, FEN)}, {9})
        ana = n.people[1]
        n._notice_cane(ana, n.people[2])
        self.assertFalse(n.believes_blind(ana, 2))
        n._notice_cane(ana, n.people[FEN])
        self.assertTrue(n.believes_blind(ana, FEN))
        self.assertEqual(ana["mind"].belief(f"eyesight:{FEN}")["note"], "saw a long cane")
        self.assertEqual(n.log.kind_counts.get("noticed_cane"), 1)
        n._notice_cane(ana, n.people[FEN])
        self.assertEqual(n.log.kind_counts.get("noticed_cane"), 1)            # once known, nothing new
        r = World(1, {"scenario": SC.NEWCOMERS_ID})                         # in a running world, by sight alone
        r.run_until(r.t + 2 * 1440)
        self.assertGreaterEqual(sum(r.believes_blind(p, FEN) for p in r.people.values()), 5)

    def test_no_snub_from_someone_who_cannot_see(self):
        """Rules: SOC-BLIND-01. Waiting to be greeted by someone believed blind is estimated to have no chance of
        being seen, so the missed greeting is not read as a snub, and waiting is less attractive by WAIT_IF_BLIND."""
        for knows in (True, False):
            w = World(1)
            ana = w.people[1]
            if not knows:
                ana["mind"].beliefs.pop(f"eyesight:{FEN}")
            together(w, 1, FEN)
            w._expect(ana, w.people[FEN], {"lux": 500.0, "dist_m": 3.0}, None, {"id": 0})
            e = w.expectations[-1]
            self.assertEqual(e["p_saw_est"] == 0.0, knows)
            w._interpret_missed_greeting(ana, w.people[FEN], e)
            ev = [x for x in w.log.events if x["kind"] == "missed_greeting_interpreted"][-1]
            if knows:
                self.assertEqual(ev["data"]["p_snub"], 0.0)
            else:
                self.assertGreater(ev["data"]["p_snub"], 0.3)
        utils = {}
        for knows in (True, False):
            w = World(1)
            ana = w.people[1]
            if not knows:
                ana["mind"].beliefs.pop(f"eyesight:{FEN}")
            together(w, 1, FEN)
            wm = {"level": "identified", "id_guess": FEN, "id_conf": 0.9}
            w._social_after_percept(ana, w.people[FEN], wm, {"dist_m": 3.0}, None)
            rec = next(d for d in reversed(ana["decisions"]) if d["situation"].startswith("recognised"))
            utils[knows] = {o["action"]: o for o in rec["options"]}
        self.assertAlmostEqual(utils[False]["wait_to_be_greeted"]["utility"] - utils[True]["wait_to_be_greeted"]["utility"],
                               SC.WAIT_IF_BLIND, places=4)
        self.assertTrue(utils[True]["wait_to_be_greeted"]["terms"]["they_cannot_see_me"])

    def test_saying_who_you_are_and_greeting_back(self):
        """Rules: SOC-BLIND-01, SOC-NAME-01. Greeting someone believed blind, a person says their own name; if it is
        understood, the blind person knows who greeted them without knowing the voice, and learns the name. A
        greeting noticed is returned unless the person resents the greeter; the greeter warms to them if they hear it."""
        w = World(1, {"scenario": SC.NEWCOMERS_ID})
        ana, fen = w.people[1], w.people[FEN]
        together(w, 1, FEN, place="home_2")
        ana["mind"].believe(w.t, f"eyesight:{FEN}", SC.BLIND_BELIEF, 0.8, "inferred")
        eid = w.greet(ana, fen, None)
        ev = w.log.get_live(eid)
        self.assertTrue(ev["data"]["said_own_name"])
        self.assertTrue(ev["data"]["recipient_noticed"])                  # side by side in a quiet house: understood
        self.assertEqual(w.known_name(fen, 1), "Ana")
        self.assertEqual(fen["mind"].belief("name:1")["source"], "told")      # said by its owner
        self.assertGreater(w.log.kind_counts.get("greeted_back", 0), 0)
        # Across the square: the greeter walks up first, and is heard over the crowd.
        for knows in (True, False):
            ws = World(1, {"scenario": SC.NEWCOMERS_ID})
            a, f = ws.people[1], ws.people[FEN]
            together(ws, 1, FEN, place="square")
            a["pos"] = [15.0, 0.0]
            if knows:
                a["mind"].believe(ws.t, f"eyesight:{FEN}", SC.BLIND_BELIEF, 0.8, "inferred")
            evs = ws.log.get_live(ws.greet(a, f, None))
            self.assertEqual(evs["data"]["walked_up"], knows)
            self.assertAlmostEqual(ws.dist(a, f), SC.GREET_BLIND_GAP_M if knows else 15.0, places=3)
        # Not believed blind: no name said, and a stranger's unknown voice is not recognised.
        w1 = World(1, {"scenario": SC.NEWCOMERS_ID})
        together(w1, 1, FEN, place="home_2")
        ev1 = w1.log.get_live(w1.greet(w1.people[1], w1.people[FEN], None))
        self.assertFalse(ev1["data"]["said_own_name"])
        self.assertFalse(ev1["data"]["recipient_noticed"])
        self.assertIsNone(w1.known_name(w1.people[FEN], 1))
        # Returning a greeting, directly: heard -> warmer; resentful -> no return.
        w2 = World(1)
        a2, b2 = w2.people[1], w2.people[2]
        together(w2, 1, 2, place="home_2")
        a0 = a2["mind"].r(2)["affection"]
        for _ in range(5):
            w2._return_greeting(b2, a2, 0)
        backs = w2.log.kind_counts.get("greeted_back", 0)
        self.assertGreater(backs, 0)
        self.assertGreater(a2["mind"].r(2)["affection"], a0)
        b2["mind"].r(1)["resentment"] = SC.RETURN_GREETING_MAX_RESENTMENT
        w2._return_greeting(b2, a2, 0)
        self.assertEqual(w2.log.kind_counts.get("greeted_back", 0), backs)

    def test_in_the_village_his_missed_greetings_are_not_snubs(self):
        """Rules: SOC-BLIND-01. Over three weeks of seed 1 nobody reads a missed greeting from Fen as a snub, and
        nobody holds a grievance against him for one."""
        w = World(1)
        w.run_until(w.t + 21 * 1440)
        about_fen = [e for e in w.log.events if e["kind"] == "missed_greeting_interpreted" and e["data"]["about"] == FEN]
        self.assertTrue(all(e["data"]["p_snub"] == 0.0 for e in about_fen))
        self.assertFalse([g for p in w.people.values() for g in p["mind"].goals if g.get("with") == FEN])


if __name__ == "__main__":
    unittest.main()

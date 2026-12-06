"""Living map view: positions, walking progress and read-only behaviour."""
import math
import unittest

from worldsim import persist, views
from worldsim.world.world import World


class TestLivingMap(unittest.TestCase):
    def test_people_stand_inside_their_place_and_walkers_lie_on_their_path(self):
        """Rules: OBS-MAP-01. Over a simulated day (every 10 minutes) and then a busy morning (every minute): anyone not walking is drawn inside the
        footprint of the place the engine has them at (within 1.5 m), at exactly the engine's offset; anyone walking is drawn on the straight segment between the
        two places of their current leg, and their progress along one leg never goes backwards."""
        w = World(1)
        seen_walk = 0
        last = {}
        rising = 0
        for i in range(144 + 300):
            w.run_until(w.t + (10 if i < 144 else 1))
            m = views.living_map(w)
            P = {p["id"]: p for p in m["places"]}
            for q in m["people"]:
                if q["walking"] is None:
                    pl = P[q["place"]]
                    pos = w.people[q["id"]]["pos"]
                    self.assertEqual((q["x"], q["y"]), (pl["x"] + pos[0], pl["y"] + pos[1]))
                    # The engine seats a conversation partner 1.2 m from the other person, which can reach just
                    # past a small footprint; anything further would be a drawing or engine error.
                    self.assertLessEqual(abs(q["x"] - pl["x"]), pl["half"] + 1.5)
                    self.assertLessEqual(abs(q["y"] - pl["y"]), pl["half"] + 1.5)
                    last.pop(q["id"], None)
                    continue
                seen_walk += 1
                wk = q["walking"]
                a, b = P[wk["from"]], P[wk["to"]]
                # On the segment: distances to both ends add up to the segment length.
                d = math.dist((a["x"], a["y"]), (q["x"], q["y"])) + math.dist((q["x"], q["y"]), (b["x"], b["y"]))
                self.assertAlmostEqual(d, math.dist((a["x"], a["y"]), (b["x"], b["y"])), places=6)
                self.assertTrue(0.0 <= wk["progress"] <= 1.0)
                key = (wk["edge"], wk["leg_end_t"])
                if q["id"] in last and last[q["id"]][0] == key:
                    self.assertGreaterEqual(wk["progress"], last[q["id"]][1])
                    rising += wk["progress"] > last[q["id"]][1]
                last[q["id"]] = (key, wk["progress"])
        self.assertGreater(seen_walk, 5)
        self.assertGreater(rising, 5)

    def test_map_reads_without_changing_the_world(self):
        """Rules: OBS-MAP-01, OBS-READONLY-01. Requesting the map at every minute leaves the state hash identical
        to a run where it is never requested, and conversation partners point at each other."""
        a, b = World(2), World(2)
        for _ in range(240):
            a.run_until(a.t + 1)
            m = views.living_map(a)
            for q in m["people"]:
                for other in q["talking_with"]:
                    self.assertIn(q["id"], next(r for r in m["people"] if r["id"] == other)["talking_with"])
        b.run_until(b.t + 240)
        self.assertEqual(persist.state_hash(a), persist.state_hash(b))


if __name__ == "__main__":
    unittest.main()

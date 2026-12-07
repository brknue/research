"""Forgetting episode beliefs: an interpretation of an episode, and the intention to bring it up, last only as long
as some memory of that episode does."""
import unittest

from worldsim.world.mind import Mind
from worldsim.world.world import World


def filler(m, n, t=1000):
    """Strong, recent memories of unrelated things, enough to push the weakest memory out."""
    for i in range(n):
        m.remember(t, "chat", {"i": i}, "observed", 0.9, salience=0.9, event_id=500 + i)


class TestForgetting(unittest.TestCase):
    def test_forgetting_the_episode_forgets_the_belief_and_the_goal(self):
        """Rules: MIND-BELIEF-02. When the last memory of episode 7 is pushed out, the belief snub:7 and the
        goal to raise it go with it and are counted; a belief about person 7 (seen:7) that cited the same
        episode stays: it is about a person whose id happens to equal the event's, not about the episode."""
        m = Mind(capacity=3)
        m.remember(0, "missed_greeting", {"who": 3}, "inferred", 0.6, salience=0.1, event_id=7, about=[3])
        m.believe(0, "snub:7", {"who": 3, "p_snub": 0.6}, 0.6, "inferred", [7])
        m.believe(0, "seen:7", {"place": "square", "t": 0}, 0.7, "observed", [7])     # person 7, cited episode 7
        m.goals.append({"kind": "raise_grievance", "with": 3, "about_event": 7, "since": 0})
        m.goals.append({"kind": "help_water", "for": 2, "since": 0})
        filler(m, 3)
        self.assertNotIn(7, [x["event"] for x in m.memories])
        self.assertNotIn("snub:7", m.beliefs)
        self.assertIn("seen:7", m.beliefs)
        self.assertEqual([g["kind"] for g in m.goals], ["help_water"])
        self.assertEqual(m.history_dropped["forgotten_episode_beliefs"], 1)
        self.assertEqual(m.history_dropped["forgotten_episode_goals"], 1)

    def test_a_remaining_memory_of_the_episode_keeps_the_belief(self):
        """Rules: MIND-BELIEF-02. Two memories of one episode: losing the weaker keeps the belief and the goal
        while the stronger remains; a belief about another episode that is still remembered is untouched."""
        m = Mind(capacity=4)
        m.remember(0, "missed_greeting", {"who": 3}, "inferred", 0.6, salience=0.05, event_id=7, about=[3])
        m.remember(900, "recalled", {"who": 3}, "inferred", 0.6, salience=0.9, event_id=7, about=[3])
        m.remember(900, "missed_greeting", {"who": 4}, "inferred", 0.6, salience=0.9, event_id=8, about=[4])
        m.believe(0, "snub:7", {"who": 3, "p_snub": 0.6}, 0.6, "inferred", [7])
        m.believe(900, "snub:8", {"who": 4, "p_snub": 0.4}, 0.6, "inferred", [8])
        m.goals.append({"kind": "raise_grievance", "with": 3, "about_event": 7, "since": 0})
        filler(m, 2)
        self.assertEqual([x["event"] for x in m.memories].count(7), 1)
        self.assertIn("snub:7", m.beliefs)
        self.assertIn("snub:8", m.beliefs)
        self.assertEqual(len(m.goals), 1)
        self.assertNotIn("forgotten_episode_beliefs", m.history_dropped)
        back = Mind.from_dict(m.to_dict())
        self.assertEqual((back.beliefs, back.goals), (m.beliefs, m.goals))

    def test_in_a_running_world_every_episode_belief_has_a_memory(self):
        """Rules: MIND-BELIEF-02. After three weeks of seed 1, every snub belief and every pending grievance
        names an episode the person still remembers, some were forgotten, and the counts survive a save."""
        w = World(1)
        w.run_until(w.t + 21 * 1440)
        forgotten = 0
        for p in w.people.values():
            m = p["mind"]
            remembered = {x["event"] for x in m.memories}
            for k in m.beliefs:
                if k.startswith("snub:"):
                    self.assertIn(int(k[5:]), remembered, (p["name"], k))
            for g in m.goals:
                if "about_event" in g:
                    self.assertIn(g["about_event"], remembered, (p["name"], g))
            forgotten += m.history_dropped.get("forgotten_episode_beliefs", 0)
        self.assertGreater(forgotten, 0)
        w2 = World.from_dict(w.to_dict())
        self.assertEqual(sum(p["mind"].history_dropped.get("forgotten_episode_beliefs", 0) for p in w2.people.values()),
                         forgotten)


if __name__ == "__main__":
    unittest.main()

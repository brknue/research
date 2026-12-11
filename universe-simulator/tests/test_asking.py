"""Pots keep food; people who see food spoil want a pot and may ask a potter, who decides."""
import unittest

from worldsim.world import scenarios as SC
from worldsim.world.world import World

ANA = 1           # the village potter


def pot(w, owner, made_at=0):
    return w._new_object("pot", owner=owner, maker=ANA, made_at=made_at, quality=0.5, craft="pottery")


def clear_pots(w):
    for o in w.objects.values():
        if o["kind"] == "pot":
            o["owner"] = None


class TestAsking(unittest.TestCase):
    def test_food_spoils_unless_pots_protect_it(self):
        """Rules: SOC-ASK-01. Each day a household loses SPOIL_RATE_PER_DAY of the food not protected by its pots
        (POT_PROTECT_KCAL each). Members who see at least SPOIL_NOTICE_KCAL spoil come to want a pot; once nothing
        spoils, they no longer do."""
        w = World(1)
        clear_pots(w)
        hid = w.people[2]["household"]
        hh = w.households[hid]
        hh["food_kcal"] = 8000.0
        pot(w, 2)
        w._spoil_food()
        self.assertAlmostEqual(hh["food_kcal"], 8000.0 - SC.SPOIL_RATE_PER_DAY * (8000.0 - SC.POT_PROTECT_KCAL), places=1)
        self.assertTrue(all((w.people[m]["mind"].belief("want:pot") or {}).get("value") for m in hh["members"]))
        self.assertEqual(w.log.kind_counts.get("food_spoiled", 0) >= 1, True)
        for _ in range(2):
            pot(w, 2)
        before = hh["food_kcal"]
        w._spoil_food()
        self.assertEqual(hh["food_kcal"], before)                         # three pots protect 9000 kcal
        self.assertFalse(any((w.people[m]["mind"].belief("want:pot") or {}).get("value") for m in hh["members"]))
        w2 = World(1)                                                     # a loss too small to notice
        clear_pots(w2)
        h2 = w2.households[w2.people[2]["household"]]
        h2["food_kcal"] = 0.9 * SC.SPOIL_NOTICE_KCAL / SC.SPOIL_RATE_PER_DAY
        w2._spoil_food()
        self.assertLess(h2["food_kcal"], 0.9 * SC.SPOIL_NOTICE_KCAL / SC.SPOIL_RATE_PER_DAY)
        self.assertFalse(any((w2.people[m]["mind"].belief("want:pot") or {}).get("value") for m in h2["members"]))

    def test_who_asks_whom(self):
        """Rules: SOC-ASK-01. Only someone who wants a pot asks, only a person of another household they believe is
        a potter, not twice within ASK_ITEM_COOLDOWN_MIN and not while a gift from them is promised. The utility is
        ASK_ITEM_BASE + ASK_ITEM_W_AFFECTION x affection - ASK_ITEM_W_INDEPENDENCE x independence."""
        w = World(1)
        bo, ana = w.people[2], w.people[ANA]
        self.assertIsNone(w._item_wanted(bo, ana))                         # does not want a pot
        bo["mind"].believe(w.t, "want:pot", True, 0.8, "observed")
        bo["mind"].believe(w.t, f"role:{ANA}", "gardener", 0.9, "observed")
        self.assertIsNone(w._item_wanted(bo, ana))                         # does not think she makes pots
        bo["mind"].believe(w.t, f"role:{ANA}", SC.CRAFTS["pottery"]["label"], 0.9, "observed")
        u = w._item_wanted(bo, ana)
        self.assertAlmostEqual(u, SC.ASK_ITEM_BASE + SC.ASK_ITEM_W_AFFECTION * bo["mind"].r(ANA)["affection"]
                               - SC.ASK_ITEM_W_INDEPENDENCE * bo["traits"]["independence"], places=5)
        kin = next(q for q in w.people if q != 2 and w.people[q]["household"] == bo["household"])
        bo["mind"].believe(w.t, f"role:{kin}", SC.CRAFTS["pottery"]["label"], 0.9, "observed")
        self.assertIsNone(w._item_wanted(bo, w.people[kin]))                # own household
        bo["asked_item"] = {str(ANA): w.t - SC.ASK_ITEM_COOLDOWN_MIN + 1}
        self.assertIsNone(w._item_wanted(bo, ana))
        bo["asked_item"] = {str(ANA): w.t - SC.ASK_ITEM_COOLDOWN_MIN}
        self.assertIsNotNone(w._item_wanted(bo, ana))
        ana["mind"].goals.append({"kind": "give_item", "for": 2, "object": "x"})
        self.assertIsNone(w._item_wanted(bo, ana))

    def test_the_potter_decides(self):
        """Rules: SOC-ASK-01. With a pot to give, the person asked chooses between giving it and declining, with
        terms recorded; needing pots for their own household's food adds REFUSE_ASKED_OWN_NEED to declining. Giving
        promises the newest pot, which is then carried over like a gift. With no pot, only declining is possible,
        the request is remembered, and pottery gains REQUEST_NEED per remembered request (at most two) for
        REQUEST_MEMORY_MIN."""
        w = World(1)
        clear_pots(w)
        bo, ana = w.people[2], w.people[ANA]
        older, newer = pot(w, ANA, made_at=1), pot(w, ANA, made_at=2)
        ana["mind"].r(2)["affection"] = 3.0                                # giving near certain
        w._item_request(bo, ana, 0)
        rec = ana["decisions"][-1]
        self.assertEqual([o["action"] for o in rec["options"]], ["give_pot", "decline_request"])
        self.assertEqual(rec["chosen"], "give_pot")
        g = [g for g in ana["mind"].goals if g["kind"] == "give_item"][-1]
        self.assertEqual((g["for"], g["object"], g["asked"]), (2, newer, True))
        self.assertTrue(bo["mind"].belief(f"promise:{ANA}:gift")["value"])
        w2 = World(1)
        clear_pots(w2)
        pot(w2, ANA)
        a2 = w2.people[ANA]
        base = {}
        for need in (False, True):
            a2["mind"].believe(w2.t, "want:pot", need, 0.8, "observed")
            w2._item_request(w2.people[2], a2, 0)
            base[need] = {o["action"]: o for o in a2["decisions"][-1]["options"]}["decline_request"]["utility"]
        self.assertAlmostEqual(base[True] - base[False], SC.REFUSE_ASKED_OWN_NEED, places=4)
        w3 = World(1)
        clear_pots(w3)
        a3 = w3.people[ANA]
        u0 = {c: u for c, u, _ in w3._craft_options(a3)}["pottery"]
        for asker in (2, 3, 4):
            w3._item_request(w3.people[asker], a3, 0)
            self.assertEqual([o["action"] for o in a3["decisions"][-1]["options"]], ["decline_request"])
        self.assertEqual(len(a3["requests"]), 3)
        opts = {c: (u, t) for c, u, t in w3._craft_options(a3)}
        self.assertAlmostEqual(opts["pottery"][0] - u0, 2 * SC.REQUEST_NEED, places=5)
        self.assertEqual(opts["pottery"][1]["asked_for"], 3)
        w3.t += SC.REQUEST_MEMORY_MIN
        self.assertAlmostEqual({c: u for c, u, _ in w3._craft_options(a3)}["pottery"], u0, places=5)

    def test_in_a_running_village_people_ask_and_pots_change_hands_only_as_gifts(self):
        """Rules: SOC-ASK-01, SOC-GIFT-01. Over 40 days of seed 1 food spoils, someone asks for a pot, every
        answer is a recorded choice, every pot that changed hands did so by a gift, and requests survive a save."""
        w = World(1)
        seen = {"asked": 0, "answers": []}
        orig = w.add_event

        def spy(kind, actors=(), data=None, *a, **k):
            if kind == "utterance" and data and data.get("topic") == "ask_for_item":
                seen["asked"] += 1
            if kind == "item_request_answer":
                seen["answers"].append(data)
            return orig(kind, actors, data, *a, **k)
        w.add_event = spy
        w.run_until(w.t + 40 * 1440)
        self.assertGreater(w.log.kind_counts.get("food_spoiled", 0), 0)
        self.assertGreater(seen["asked"], 0)
        self.assertEqual(seen["asked"], len(seen["answers"]))
        self.assertTrue(all(a["decision"]["chosen"] == a["answer"] for a in seen["answers"]))
        for o in w.objects.values():
            if o["kind"] == "pot" and o.get("owner") is not None and o["owner"] != o.get("maker"):
                self.assertTrue(o["history"] and o["history"][-1]["how"] == "gift")
        w2 = World.from_dict(w.to_dict())
        self.assertEqual(w2.people[ANA].get("requests"), w.people[ANA].get("requests"))


if __name__ == "__main__":
    unittest.main()

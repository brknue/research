"""Gifts: offered by choice, accepted or declined by choice, carried over, and answered with gratitude."""
import unittest

from worldsim.world import scenarios as SC
from worldsim.world.world import World


def give_pots(w, owner, n, maker=1):
    return [w._new_object("pot", owner=owner, maker=maker, made_at=w.t + i, quality=0.5, craft="pottery") for i in range(n)]


def run_activity(w, p):
    """Complete fetch -> walk -> deliver without the walk (no other rule runs in between)."""
    while p["act"] is not None:
        a = p["act"]
        if a["kind"] == "travel":
            a = dict(a["then"])
            p["place"] = a["place"]
        elif a["kind"] not in ("fetch_gift", "deliver_gift"):
            return
        p["act"] = None
        w._complete(p, a)


class TestGifts(unittest.TestCase):
    def test_who_offers_what(self):
        """Rules: SOC-GIFT-01. Only a spare item (of a kind the person holds more than one of; the newest) is
        offered, only to someone of another household, not twice of one kind to the same person, and not while a
        gift to them is still promised. Utility = GIFT_BASE + weights x affection, gratitude, agreeableness."""
        w = World(1)
        ana, cai = w.people[1], w.people[3]
        self.assertIsNone(w._gift_offer(ana, cai))                  # holds nothing but her glasses
        give_pots(w, 1, 1)
        self.assertIsNone(w._gift_offer(ana, cai))                  # only one: nothing spare
        pots = give_pots(w, 1, 2)
        u, oid = w._gift_offer(ana, cai)
        self.assertEqual(oid, pots[-1])
        r = ana["mind"].r(3)
        self.assertAlmostEqual(u, SC.GIFT_BASE + SC.GIFT_W_AFFECTION * r["affection"] + SC.GIFT_W_GRATITUDE * r["gratitude"]
                               + SC.GIFT_W_AGREEABLENESS * ana["traits"]["agreeableness"], places=6)
        r["gratitude"] += 0.5
        self.assertAlmostEqual(w._gift_offer(ana, cai)[0] - u, SC.GIFT_W_GRATITUDE * 0.5, places=6)
        bo = w.people[2]
        bo["household"] = ana["household"]
        self.assertIsNone(w._gift_offer(ana, bo))                   # same household
        ana["mind"].believe(w.t, "gave:3:pot", True, 0.9, "told")
        self.assertIsNone(w._gift_offer(ana, cai))                  # already gave Cai a pot
        ana["mind"].goals.append({"kind": "give_item", "for": 5, "object": pots[-1], "since": w.t})
        self.assertIsNone(w._gift_offer(ana, w.people[5]))          # a gift to Eli is still promised
        self.assertEqual(w._gift_offer(ana, w.people[6])[1], pots[-2])  # the promised pot is not offered again

    def test_the_recipients_choice_is_recorded(self):
        """Rules: SOC-GIFT-01. Accepting rises with affection, declining with resentment and with holding more
        than GOODS_KEEP of that kind already. Accepting makes a promise the giver keeps as a goal; declining is
        remembered by the giver. Either way the giver will not offer that kind to them again."""
        w = World(1)
        ana, cai = w.people[1], w.people[3]
        oid = give_pots(w, 1, 2)[-1]
        cai["mind"].r(1)["affection"] = 3.0
        w._gift_answer(ana, cai, {"object": oid}, 0)
        rec = cai["decisions"][-1]
        self.assertEqual([o["action"] for o in rec["options"]], ["accept_gift", "decline_gift"])
        self.assertEqual(rec["chosen"], "accept_gift")
        self.assertEqual(rec["options"][0]["utility"], round(SC.ACCEPT_BASE + SC.ACCEPT_W_AFFECTION * 3.0, 4))
        self.assertTrue(cai["mind"].belief("promise:1:gift")["value"])
        self.assertEqual([(g["for"], g["object"]) for g in ana["mind"].goals if g["kind"] == "give_item"], [(3, oid)])
        self.assertTrue(ana["mind"].belief("gave:3:pot")["value"])
        w2 = World(1)
        a2, c2 = w2.people[1], w2.people[3]
        oid2 = give_pots(w2, 1, 2)[-1]
        give_pots(w2, 3, SC.GOODS_KEEP + 2)
        c2["mind"].r(1)["resentment"] = 2.0
        w2._gift_answer(a2, c2, {"object": oid2}, 0)
        rec2 = c2["decisions"][-1]
        self.assertEqual(rec2["chosen"], "decline_gift")
        self.assertEqual(rec2["options"][1]["utility"], round(SC.DECLINE_BASE + SC.DECLINE_W_RESENTMENT * 2.0
                                                              + SC.DECLINE_W_HOLDING * 2, 4))
        self.assertEqual(a2["mind"].memories[-1]["content"], {"who": 3, "offered": "pot"})
        self.assertFalse([g for g in a2["mind"].goals if g["kind"] == "give_item"])

    def test_the_gift_is_carried_over_or_the_promise_broken(self):
        """Rules: SOC-GIFT-01. The giver fetches the item from home and carries it over: it changes owner, its
        history records the gift, and the recipient is grateful, a little fonder, and records a kept promise. If
        the item was no longer the giver's, nothing changes hands and the promise is recorded as broken."""
        for gone in (False, True):
            w = World(1)
            ana, cai = w.people[1], w.people[3]
            oid = give_pots(w, 1, 2)[-1]
            ana["mind"].goals.append({"kind": "give_item", "for": 3, "object": oid, "since": w.t, "cause": 0})
            g0, a0 = cai["mind"].r(1)["gratitude"], cai["mind"].r(1)["affection"]
            w._enact(ana, "give_item", {"for": 3, "object": oid}, None)
            self.assertEqual(ana["act"]["kind"] if ana["act"]["kind"] != "travel" else ana["act"]["then"]["kind"], "fetch_gift")
            if gone:
                w.objects[oid]["owner"] = 5
            run_activity(w, ana)
            self.assertFalse([g for g in ana["mind"].goals if g["kind"] == "give_item"])
            if gone:
                self.assertEqual(w.objects[oid]["owner"], 5)
                self.assertEqual(w.log.kind_counts.get("gift_failed"), 1)
                self.assertEqual(cai["mind"].r(1)["trust_promises"], [1.0, 2.0])
            else:
                self.assertEqual(w.objects[oid]["owner"], 3)
                self.assertEqual(w.objects[oid]["history"][-1], {"t": w.t, "from": 1, "to": 3, "how": "gift"})
                self.assertAlmostEqual(cai["mind"].r(1)["gratitude"] - g0, SC.GIFT_GRATITUDE, places=6)
                self.assertGreater(cai["mind"].r(1)["affection"], a0)
                self.assertEqual(cai["mind"].r(1)["trust_promises"], [2.0, 1.0])

    def test_in_a_running_world_things_change_hands_only_as_gifts(self):
        """Rules: SOC-GIFT-01, SOC-WORK-01. In 40 days of seed 1 people make things and give some away by their own
        choice; every item that changed hands did so through a recorded gift, and ownership survives a save."""
        w = World(1)
        w.run_until(w.t + 40 * 1440)
        self.assertGreater(w.log.kind_counts.get("gift_given", 0), 0)
        for o in w.objects.values():
            if o["kind"] == "glasses":
                continue
            owner = o["maker"]
            for h in o["history"]:
                self.assertEqual((h["how"], h["from"]), ("gift", owner))
                owner = h["to"]
            self.assertEqual(o["owner"], owner)
        w2 = World.from_dict(w.to_dict())
        self.assertEqual(w2.objects, w.objects)


if __name__ == "__main__":
    unittest.main()

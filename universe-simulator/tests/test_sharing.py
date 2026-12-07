"""Sharing food in a shortage: who asks, the giver's recorded choice, the food carried over, and promises."""
import unittest

from worldsim.world import scenarios as SC
from worldsim.world import settlement as S
from worldsim.world.world import World

ASKER, GIVER = 10, 1          # different households (h4 and h2) in the seeded settlement


def short_of_food(w, pid=ASKER):
    p = w.people[pid]
    w.households[p["household"]]["food_kcal"] = 500.0
    p["mind"].believe(w.t, "market_empty", True, 0.9, "observed")
    return p


def run_activity(w, p):
    """Complete the person's current activity and any it starts (fetch -> walk -> deliver), skipping the walk:
    no other rule runs in between, so the food moved is exactly what the two activities move."""
    while p["act"] is not None:
        a = p["act"]
        if a["kind"] == "travel":
            a = dict(a["then"])
            p["place"] = a["place"]
        elif a["kind"] not in ("fetch_food_for", "deliver_food"):
            return
        p["act"] = None
        w._complete(p, a)


class TestSharing(unittest.TestCase):
    def test_who_asks(self):
        """Rules: SOC-SHARE-01. Only someone whose household store is low, who believes the market is empty or
        is going hungry, asks someone of another household, at most once a day each, and not while a promise of
        food from that person is open. Being weak from hunger makes asking more likely."""
        w = World(1)
        asker, giver = w.people[ASKER], w.people[GIVER]
        self.assertIsNone(w._food_wanted(asker, giver))                       # full store
        w.households[asker["household"]]["food_kcal"] = 500.0
        self.assertIsNone(w._food_wanted(asker, giver))                       # no reason to think food is short
        asker["mind"].believe(w.t, "market_empty", True, 0.9, "observed")
        base = w._food_wanted(asker, giver)
        self.assertIsNotNone(base)
        self.assertIsNone(w._food_wanted(asker, w.people[4]))                 # same household
        asker["felt"]["weak_from_hunger"] = 0.5
        self.assertAlmostEqual(w._food_wanted(asker, giver) - base, 1.2 * 0.5, places=9)
        asker["asked_food"] = {str(GIVER): w.t - SC.ASK_FOOD_COOLDOWN_MIN + 1}
        self.assertIsNone(w._food_wanted(asker, giver))
        asker["asked_food"] = {str(GIVER): w.t - SC.ASK_FOOD_COOLDOWN_MIN}
        self.assertIsNotNone(w._food_wanted(asker, giver))
        giver["mind"].goals.append({"kind": "give_food", "for": ASKER, "kcal": 100, "since": w.t, "cause": 0})
        self.assertIsNone(w._food_wanted(asker, giver))

    def test_the_givers_choice_is_recorded_with_its_terms(self):
        """Rules: SOC-SHARE-01. The giver offers SHARE_FRACTION of their store up to SHARE_MAX_KCAL; kin and
        gratitude raise the utility of sharing by their stated weights; with less than SHARE_MIN_STOCK_KCAL the
        only option is to decline, and the asker remembers being turned down."""
        w = World(1)
        asker, giver = short_of_food(w), w.people[GIVER]
        w.households[giver["household"]]["food_kcal"] = 5000.0
        giver["mind"].r(ASKER)["affection"] = 3.0                               # make sharing near certain
        eid = w.add_event("utterance", [ASKER, GIVER], {"topic": "ask_for_food"})
        w._food_request(asker, giver, eid)
        rec = giver["decisions"][-1]
        self.assertEqual([o["action"] for o in rec["options"]], ["share_food", "decline_food"])
        self.assertEqual(rec["chosen"], "share_food")
        self.assertEqual(rec["options"][0]["terms"]["spare_kcal"], round(SC.SHARE_FRACTION * 5000))
        goal = next(g for g in giver["mind"].goals if g["kind"] == "give_food")
        self.assertEqual((goal["for"], goal["kcal"]), (ASKER, 1500))
        self.assertTrue(asker["mind"].belief(f"promise:{GIVER}:food")["value"])
        # Kin and gratitude: the same request with each term added changes only the share utility, by its weight.
        u0 = rec["options"][0]["utility"]
        for setup, delta in ((lambda g: g["mind"].believe(w.t, f"kin:{ASKER}", "cousin", 1.0, "told"), 0.4),
                             (lambda g: g["mind"].r(ASKER).__setitem__("gratitude", 0.5), 0.4 * 0.5)):
            w2 = World(1)
            a2, g2 = short_of_food(w2), w2.people[GIVER]
            w2.households[g2["household"]]["food_kcal"] = 5000.0
            g2["mind"].r(ASKER)["affection"] = 3.0
            setup(g2)
            w2._food_request(a2, g2, w2.add_event("utterance", [ASKER, GIVER], {"topic": "ask_for_food"}))
            self.assertAlmostEqual(g2["decisions"][-1]["options"][0]["utility"] - u0, delta, places=4)
        w.households[giver["household"]]["food_kcal"] = SC.SHARE_MIN_STOCK_KCAL - 1
        asker2 = short_of_food(w, 3)
        w._food_request(asker2, giver, w.add_event("utterance", [3, GIVER], {"topic": "ask_for_food"}))
        rec = giver["decisions"][-1]
        self.assertEqual([o["action"] for o in rec["options"]], ["decline_food"])
        self.assertTrue(rec["options"][0]["terms"]["nothing_to_spare"])
        self.assertEqual(asker2["mind"].memories[-1]["content"], {"who": GIVER, "asked": "for food"})

    def test_food_is_carried_over_and_the_promise_judged(self):
        """Rules: SOC-SHARE-01. The giver fetches the food from their own store and carries it over: exactly
        that amount leaves one household and arrives at the other, the asker is grateful and records a kept
        promise, and the goal is closed. If the giver's store has run out meanwhile, nothing arrives and the
        promise is recorded as broken."""
        for ran_out in (False, True):
            w = World(1)
            asker, giver = short_of_food(w), w.people[GIVER]
            hh_a, hh_g = w.households[asker["household"]], w.households[giver["household"]]
            hh_g["food_kcal"] = 5000.0
            giver["mind"].goals.append({"kind": "give_food", "for": ASKER, "kcal": 1500, "since": w.t, "cause": 0})
            w._enact(giver, "give_food", {"for": ASKER, "kcal": 1500}, None)
            self.assertEqual(giver["act"]["kind"], "fetch_food_for")
            if ran_out:
                hh_g["food_kcal"] = 0.0
            before_a, before_g = hh_a["food_kcal"], hh_g["food_kcal"]
            grat = asker["mind"].r(GIVER)["gratitude"]
            run_activity(w, giver)
            moved = 0.0 if ran_out else 1500.0
            self.assertEqual(hh_a["food_kcal"] - before_a, moved)
            self.assertEqual(before_g - hh_g["food_kcal"], moved)
            self.assertFalse([g for g in giver["mind"].goals if g["kind"] == "give_food"])
            kept = asker["mind"].r(GIVER)["trust_promises"]
            if ran_out:
                self.assertEqual(w.log.kind_counts.get("food_gift_failed"), 1)
                self.assertEqual(kept, [1.0, 2.0])
            else:
                self.assertEqual(w.log.kind_counts.get("food_given"), 1)
                self.assertAlmostEqual(asker["mind"].r(GIVER)["gratitude"] - grat, 0.15, places=6)
                self.assertEqual(kept, [2.0, 1.0])

    def test_in_a_shortage_neighbours_share(self):
        """Rules: SOC-SHARE-01, BODY-FAST-01. When one household runs out and the market is empty, its members
        ask neighbours within three days (so do others, as the market is empty for everyone), and food passes
        from one household to another."""
        orig = S.env_daily

        def no_harvest(env, *a, **k):
            r = orig(env, *a, **k)
            env["garden_kcal"] = 0.0
            return r
        w = World(1)
        hh = w.people[ASKER]["household"]
        w.households[hh]["food_kcal"] = 0.0
        w.market_food_kcal = 0.0
        w.env["garden_kcal"] = 0.0
        S.env_daily = no_harvest
        try:
            w.run_until(w.t + 3 * 1440)
        finally:
            S.env_daily = orig
        asks = [e for e in w.log.events if e["kind"] == "utterance" and e["data"].get("topic") == "ask_for_food"]
        self.assertTrue(asks)
        self.assertTrue(all(w.people[e["actors"][0]]["household"] != w.people[e["actors"][1]]["household"] for e in asks))
        self.assertTrue(any(w.people[e["actors"][0]]["household"] == hh for e in asks))
        given = [e for e in w.log.events if e["kind"] == "food_given"]
        self.assertTrue(given)
        self.assertTrue(all(w.people[e["actors"][0]]["household"] != w.people[e["actors"][1]]["household"] for e in given))


if __name__ == "__main__":
    unittest.main()

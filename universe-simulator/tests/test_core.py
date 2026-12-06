"""Core infrastructure: random streams, units, event log, scheduler."""
import unittest

from worldsim.rng import Stream, key_hash
from worldsim import units as U
from worldsim.events import EventLog, cause
from worldsim.clock import Scheduler, fmt_time


class TestRng(unittest.TestCase):
    def test_streams_reproducible_independent_and_uniform(self):
        """Rules: SIM-RNG-01. Same key -> same sequence; different keys differ; mean and
        variance of U(0,1) within 4 standard errors over 20000 draws."""
        a, b = Stream(key_hash(1, "dec3")), Stream(key_hash(1, "dec3"))
        self.assertEqual([a.next_u64() for _ in range(50)], [b.next_u64() for _ in range(50)])
        c = Stream(key_hash(1, "dec4"))
        self.assertNotEqual(Stream(key_hash(1, "dec3")).next_u64(), c.next_u64())
        s = Stream(key_hash(7, "test"))
        xs = [s.random() for _ in range(20000)]
        mean = sum(xs) / len(xs)
        var = sum((x - mean) ** 2 for x in xs) / len(xs)
        self.assertLess(abs(mean - 0.5), 4 * (1 / 12) ** 0.5 / len(xs) ** 0.5)
        self.assertLess(abs(var - 1 / 12), 0.003)
        self.assertTrue(all(0.0 <= x < 1.0 for x in xs))
        r = [s.randint(1, 6) for _ in range(12000)]
        for k in range(1, 7):
            self.assertLess(abs(r.count(k) / 12000 - 1 / 6), 0.015)

    def test_key_hash_is_stable_across_processes(self):
        """Rules: SIM-RNG-01. key_hash must not depend on Python's per-process string hash
        (value pinned so a change to the hash function is detected)."""
        self.assertEqual(key_hash(1, "env"), key_hash(1, "env"))
        self.assertIsInstance(key_hash(1, "env"), int)
        self.assertEqual(key_hash(1, "env"), PINNED_KEY_HASH)


PINNED_KEY_HASH = 13030669778686734859  # blake2b-based value recorded 2026-12-04; saves depend on it


class TestUnits(unittest.TestCase):
    def test_dimension_errors_and_constants(self):
        """Rules: SIM-UNITS-01, PHYS-CONST-01. Adding a length to a time raises; derived
        constants carry the right dimensions; M_sun from GM_sun/G is about 1.989e30 kg."""
        with self.assertRaises(U.DimensionError):
            _ = U.AU + U.DAY
        self.assertAlmostEqual(U.M_SUN.v / 1.989e30, 1.0, places=3)
        self.assertEqual((U.G * U.M_SUN).d, U.GM_SUN.d)
        self.assertAlmostEqual(U.AU.v, 149597870700.0)
        self.assertAlmostEqual(U.L_SUN.v, 3.828e26)
        self.assertAlmostEqual(U.S_EARTH.v, 1360.8)


class TestEventLog(unittest.TestCase):
    def test_compaction_keeps_chain_verifiable_and_ids_global(self):
        """Rules: SIM-LOG-01. Dropping old events from memory leaves a log whose chain still
        verifies against the full history's head; ids continue; an edit inside the window is
        still detected; archived events are reachable only through an attached archive, and
        get_live (the lookup world rules use) never returns them."""
        full, win = EventLog(), EventLog()
        for i in range(50):
            for lg in (full, win):
                lg.add(i * 60, "tick", [i % 3], "square", {"i": i}, [cause(i - 1)] if i else [])
        dropped = win.compact(30 * 60)
        self.assertEqual(dropped, 30)
        self.assertEqual((win.base, len(win.events), win.next_id), (30, 20, 50))
        self.assertEqual(win.chain, full.chain)
        self.assertEqual(win.recompute_chain(), win.chain)
        self.assertEqual(win.kind_counts["tick"], 50)
        self.assertEqual(win.add(9999, "x"), 50)
        self.assertEqual(EventLog.from_dict(win.to_dict()).chain, win.chain)
        bad = win.to_dict()
        bad["events"] = [dict(e) for e in bad["events"]]
        bad["events"][3] = dict(bad["events"][3], place="river")
        with self.assertRaises(ValueError):
            EventLog.from_dict(bad)
        self.assertIsNone(win.get(10))
        self.assertIsNone(win.get_live(10))
        win.archive = lambda eid: full.events[eid]
        self.assertEqual(win.get(10), full.events[10])
        self.assertIsNone(win.get_live(10))
        self.assertTrue(all(e["id"] >= 30 for e in win.for_actor(0, limit=100)))
        self.assertIn(29, [e["id"] for e in win.upstream(31)])

    def test_chain_detects_tampering_and_links_resolve(self):
        """Rules: SIM-LOG-01. Editing any recorded event breaks the hash chain on load;
        causal links are queryable in both directions."""
        log = EventLog()
        a = log.add(1, "percept", [1], data={"x": 1})
        b = log.add(2, "decision", [1], causes=[cause(a)])
        log.add(3, "greeted", [1, 2], causes=[cause(b, "inferred", "heuristic")])
        d = log.to_dict()
        EventLog.from_dict(d)
        d["events"][0]["data"]["x"] = 2
        with self.assertRaises(ValueError):
            EventLog.from_dict(d)
        self.assertEqual([e["id"] for e in log.upstream(2)][:2], [1, 0])
        self.assertIn(2, [e["id"] for e in log.downstream(0)])
        with self.assertRaises(ValueError):
            cause(0, "guessed")

    def test_logged_data_is_json_native(self):
        """Rules: SIM-LOG-01, SAVE-FORMAT-01. Integer keys and tuples are stored exactly as
        they will be after a save/load, so live and reloaded worlds hash identically."""
        log = EventLog()
        log.add(1, "percept", [1], data={"hypotheses": {2: 0.5, 10: 0.4}, "pair": (1, 2)})
        ev = log.events[0]
        self.assertEqual(ev["data"]["hypotheses"], {"2": 0.5, "10": 0.4})
        self.assertEqual(ev["data"]["pair"], [1, 2])


class TestScheduler(unittest.TestCase):
    def test_order_priority_and_integer_time(self):
        """Rules: SIM-SCHED-01, SIM-CLOCK-01. Events pop in (time, priority, insertion)
        order; non-integer times are refused; round trip keeps the queue."""
        s = Scheduler()
        s.schedule(10, 40, "decide", {"p": 1})
        s.schedule(10, 0, "env_day", {})
        s.schedule(5, 40, "glance", {"p": 2})
        s.schedule(10, 40, "decide", {"p": 3})
        with self.assertRaises((TypeError, ValueError)):
            s.schedule(10.5, 0, "glance", {})
        s2 = Scheduler.from_dict(s.to_dict())
        order = [(e[0], e[3], e[4].get("p")) for e in (s2.pop() for _ in range(4))]
        self.assertEqual(order, [(5, "glance", 2), (10, "env_day", None), (10, "decide", 1), (10, "decide", 3)])
        self.assertEqual(fmt_time(0), "Year 1, day 1, 00:00")


if __name__ == "__main__":
    unittest.main()

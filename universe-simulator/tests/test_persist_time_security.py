"""Saves, time integrity, determinism and isolation."""
import ast
import gzip
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from unittest import mock

from worldsim import persist, views
from worldsim.engine import Engine
from worldsim.events import canonical
from worldsim.world import actions as A
from worldsim.world.world import World

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tmpdir():
    d = tempfile.mkdtemp(prefix="wstest-")
    return d


class TestPersist(unittest.TestCase):
    def setUp(self):
        self.d = tmpdir()
        self.w = World(4)
        self.w.run_until(self.w.t + 400)
        self.path = os.path.join(self.d, "s.json.gz")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_event_window_bounds_memory_and_saves_continue_identically(self):
        """Rules: SIM-LOG-01, SAVE-FORMAT-01. With a 2-day event window, a 6-day world holds only
        recent events in memory; its chain still verifies; every event is still counted; a save made
        after compaction loads and then continues exactly like the world that was never saved."""
        w = World(5, {"event_window_days": 2})
        w.run_until(w.t + 3 * 1440)
        p = os.path.join(self.d, "win.json.gz")
        persist.save(w.to_dict(), p)
        w2 = persist.load_world(p)
        for x in (w, w2):
            x.run_until(x.t + 3 * 1440)
        self.assertEqual(persist.state_hash(w2), persist.state_hash(w))
        lg = w.log
        self.assertGreater(lg.base, 0)
        self.assertTrue(all(e["t"] >= w.t - 3 * 1440 for e in lg.events))
        self.assertEqual(lg.recompute_chain(), lg.chain)
        self.assertEqual(sum(lg.kind_counts.values()), lg.next_id)
        self.assertEqual([e["id"] for e in lg.events], list(range(lg.base, lg.next_id)))

    def test_world_does_not_depend_on_event_window(self):
        """Rules: SIM-LOG-01. World rules read only recent events, so a world that keeps 2 days of
        events and one that keeps 30 live identical lives: every section except the log is equal."""
        a, b = World(7, {"event_window_days": 2}), World(7, {"event_window_days": 30})
        for x in (a, b):
            x.run_until(x.t + 6 * 1440)
        ha, hb = persist.section_hashes(a), persist.section_hashes(b)
        for k in ("people", "sched", "streams", "env", "convs", "expectations", "objects", "households", "orders"):
            self.assertEqual(ha[k], hb[k], k)
        # The chains differ only because the first event records a digest of the config, which
        # differs here in the window length; the recent events themselves are identical.
        self.assertEqual(ha["events"], hb["events"])
        self.assertLess(len(a.log.events), len(b.log.events))
        self.assertEqual(a.log.events, b.log.events[-len(a.log.events):])

    def test_roundtrip_identical_and_continues_identically(self):
        """Rules: SAVE-FORMAT-01. Saving and loading gives the same state hash, and both
        copies evolve identically afterwards."""
        persist.save(self.w.to_dict(), self.path)
        w2 = persist.load_world(self.path)
        self.assertEqual(persist.state_hash(w2), persist.state_hash(self.w))
        d = self.w.to_dict()
        self.assertEqual(canonical(d), canonical(json.loads(canonical(d))))
        self.w.run_until(self.w.t + 200)
        w2.run_until(w2.t + 200)
        self.assertEqual(persist.state_hash(w2), persist.state_hash(self.w))

    def test_interrupted_save_keeps_previous_file(self):
        """Rules: SAVE-FORMAT-01. A crash during the final rename leaves the earlier save
        loadable and no partial file behind."""
        persist.save(self.w.to_dict(), self.path)
        h0 = persist.state_hash(persist.load_world(self.path))
        self.w.run_until(self.w.t + 30)
        real_replace = os.replace

        def crash(src, dst):
            if os.path.basename(src).startswith(".tmp-"):
                raise OSError("simulated power loss")
            return real_replace(src, dst)
        with mock.patch("worldsim.persist.os.replace", side_effect=crash):
            with self.assertRaises(OSError):
                persist.save(self.w.to_dict(), self.path)
        files = os.listdir(self.d)
        self.assertFalse([f for f in files if f.startswith(".tmp-")], files)
        loadable = self.path if os.path.exists(self.path) else self.path + ".bak"
        self.assertEqual(persist.state_hash(persist.load_world(loadable)), h0)

    def test_hostile_saves_refused(self):
        """Rules: SAVE-VALIDATE-01. Garbage, truncation, edited payloads, bad types,
        scheduled events in the past, decompression bombs and deep nesting raise SaveError."""
        persist.save(self.w.to_dict(), self.path)
        with open(self.path, "rb") as f:
            raw = f.read()
        env = json.loads(gzip.decompress(raw))

        def write(obj=None, blob=None):
            p = os.path.join(self.d, "bad.json.gz")
            with open(p, "wb") as f:
                f.write(blob if blob is not None else gzip.compress(json.dumps(obj).encode()))
            return p

        def resigned(mut):
            e = json.loads(json.dumps(env))
            mut(e["payload"])
            e["sha256"] = persist.payload_digest(e["payload"])
            return e
        cases = {
            "garbage": write(blob=b"hello"),
            "truncated": write(blob=raw[: len(raw) // 2]),
            "edited": write(dict(env, payload=dict(env["payload"], t=env["payload"]["t"] + 1))),
            "wrong_type": write(resigned(lambda p: p.__setitem__("people", []))),
            "past_event": write(resigned(lambda p: p["sched"]["queue"].insert(0, [0, 0, 0, "glance", {"p": 1}]))),
            "unknown_event_kind": write(resigned(lambda p: p["sched"]["queue"].append([p["t"] + 5, 0, 99999, "run_shell", {}]))),
            "bad_place": write(resigned(lambda p: p["people"]["1"].__setitem__("place", "../../etc"))),
            "deep_nesting": write(blob=gzip.compress(b"[" * 200000)),
            "not_a_save": write({"format": "something else"}),
        }
        for name, p in cases.items():
            with self.subTest(name):
                with self.assertRaises(persist.SaveError):
                    persist.load_world(p)
        with mock.patch.object(persist, "MAX_DECOMPRESSED", 1000):
            with self.assertRaises(persist.SaveError):
                persist.load_world(self.path)

    def test_newer_version_refused_and_v0_migrated(self):
        """Rules: SAVE-MIGRATE-01. A save from a newer schema is refused; a schema-0 save
        (without workshop_blanks and orders, and with a whole event log without base, chain_base
        and kind_counts) is migrated through every step and loads with the same history."""
        d = self.w.to_dict()
        newer = {"format": persist.FORMAT, "schema_version": persist.CURRENT_SCHEMA + 1,
                 "sha256": persist.payload_digest(d), "payload": d}
        p = os.path.join(self.d, "n.json.gz")
        with open(p, "wb") as f:
            f.write(gzip.compress(json.dumps(newer).encode()))
        with self.assertRaisesRegex(persist.SaveError, "newer"):
            persist.load_payload(p)
        old = json.loads(canonical(d))
        old.pop("workshop_blanks")
        old.pop("orders")
        for k in ("base", "chain_base", "kind_counts"):
            old["log"].pop(k)
        old["schema_version"] = 0
        env0 = {"format": persist.FORMAT, "schema_version": 0, "sha256": persist.payload_digest(old), "payload": old}
        with open(p, "wb") as f:
            f.write(gzip.compress(json.dumps(env0).encode()))
        w = persist.load_world(p)
        self.assertEqual(w.t, self.w.t)
        self.assertEqual(w.workshop_blanks, 3)
        self.assertEqual((w.log.base, w.log.chain, w.log.kind_counts), (0, self.w.log.chain, self.w.log.kind_counts))


class TestTime(unittest.TestCase):
    def setUp(self):
        self.d = tmpdir()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def _run(self, speed, real_dt, minutes, view=False):
        eng = Engine(self.d, f"r{int(speed)}{int(view)}", seed=6)
        eng.playback.requested = speed
        eng.playback.paused = False
        target = eng.world.t + minutes
        while eng.world.t < target:
            eng.tick(min(real_dt, (target - eng.world.t) * 60 / speed), budget_s=1.0)
            if view:
                for pid in (1, 4, 6):
                    views.person(eng.world, pid)
                    views.perspective(eng.world, pid)
                views.settlement(eng.world)
                views.living_map(eng.world)
                views.universe(eng.world)
        return persist.state_hash(eng.world), eng.world.t

    def test_unsaved_run_resumes_from_keyframe_and_replays_identically(self):
        """Rules: SAVE-FORMAT-01, REC-REVIEW-01. A run killed without saving (no latest.json.gz) resumes from its
        newest keyframe, reports that it did, and reaches the same state hash and the same recorded history as a
        run that never stopped. If the newest keyframe does not verify (its events were never recorded), an
        earlier one is used."""
        ref = Engine(self.d, "ref", seed=4, keyframe_every_min=360)
        t0 = ref.world.t
        ref.advance_to(t0 + 900)
        ref.flush_events()
        with open(os.path.join(ref.bdir(), "events.jsonl"), encoding="utf-8") as f:
            ref_lines = f.read().splitlines()
        for damage in (False, True):
            run = f"crash{int(damage)}"
            a = Engine(self.d, run, seed=4, keyframe_every_min=360)
            a.advance_to(t0 + 700)          # keyframes at 360-minute marks; no checkpoint, so no latest.json.gz
            a.flush_events()
            self.assertFalse(os.path.exists(os.path.join(a.bdir(), "latest.json.gz")))
            kfs = a.keyframes()
            if damage:
                # Simulate a crash between writing the newest keyframe and recording its events.
                newest = kfs[-1]
                with open(os.path.join(a.bdir(), "keyframes", f"{newest:012d}.json.gz"), "rb") as f:
                    d = json.loads(gzip.decompress(f.read()))
                n_before = d["payload"]["log"]["events_n"] - 5
                path = os.path.join(a.bdir(), "events.jsonl")
                with open(path, encoding="utf-8") as f:
                    lines = f.read().splitlines()[:n_before]
                with open(path, "w", encoding="utf-8") as f:
                    f.write("".join(x + "\n" for x in lines))
            del a
            b = Engine(self.d, run, seed=4, keyframe_every_min=360)
            self.assertIsNotNone(b.recovered)
            self.assertEqual(b.recovered["from_keyframe_t"], kfs[-2] if damage else kfs[-1])
            self.assertEqual(len(b.recovered["skipped_keyframes"]), 1 if damage else 0)
            self.assertEqual(b.status()["recovered"], b.recovered)
            b.advance_to(t0 + 900)
            b.flush_events()
            self.assertEqual(persist.state_hash(b.world), persist.state_hash(ref.world))
            with open(os.path.join(b.bdir(), "events.jsonl"), encoding="utf-8") as f:
                self.assertEqual(f.read().splitlines(), ref_lines)

    def test_speed_independence_and_views(self):
        """Rules: TIME-PLAYBACK-01, TIME-LOOP-01, SIM-CLOCK-01, OBS-READONLY-01. Simulated wall
        clocks at 1x, 60x and 3600x (with every view requested at each tick in one run) reach
        the same simulated instant with the same state hash as running headless."""
        w = World(6)
        w.run_until(w.t + 45)
        ref = persist.state_hash(w)
        for speed, dt, view in ((1.0, 5.0, False), (60.0, 0.25, True), (3600.0, 0.02, False)):
            h, _ = self._run(speed, dt, 45, view)
            self.assertEqual(h, ref, f"speed {speed}")

    def test_pause_freezes_world(self):
        """Rules: TIME-PLAYBACK-01. While paused, real seconds pass but no simulated time does."""
        eng = Engine(self.d, "p", seed=6)
        eng.playback.paused = True
        t0, h0 = eng.world.t, persist.state_hash(eng.world)
        for _ in range(50):
            eng.tick(10.0)
        self.assertEqual((eng.world.t, persist.state_hash(eng.world)), (t0, h0))

    def test_recording_stays_complete_with_a_small_event_window(self):
        """Rules: SIM-LOG-01, REC-REVIEW-01, REC-BRANCH-01, OBS-READONLY-01. With a 1-day window the
        engine still records every event (line n of events.jsonl is event n, from 0); the observatory
        can open an event that left memory; restore and a new branch keep the history before the
        window; replay from a keyframe reproduces the world exactly."""
        from worldsim import views

        def recorded(eng):
            with open(os.path.join(eng.bdir(), "events.jsonl"), encoding="utf-8") as f:
                return [json.loads(line)["id"] for line in f]

        eng = Engine(self.d, "win", seed=6, config={"event_window_days": 1})
        eng.step(2 * 1440)
        eng.save_checkpoint("c2")
        t2, n2, h2 = eng.world.t, eng.world.log.next_id, persist.state_hash(eng.world)
        eng.step(2 * 1440)
        eng.flush_events()
        lg = eng.world.log
        self.assertGreater(lg.base, 100)
        self.assertEqual(recorded(eng), list(range(lg.next_id)))
        old = views.event(eng.world, 5)["event"]
        self.assertEqual(old["id"], 5)
        self.assertIsNone(lg.get_live(5))
        # Replay from the latest keyframe up to a time inside the window equals the live history.
        kf = max(k for k in eng.keyframes() if k < eng.world.t)
        rw = eng.load_keyframe(kf)
        self.assertGreater(rw.log.base, 0)
        self.assertEqual(rw.log.chain, rw.log.recompute_chain())
        ref = World(6, eng.world.cfg)
        ref.run_until(kf)
        self.assertEqual(persist.state_hash(rw), persist.state_hash(ref))
        # Restore: the recording is cut back to the checkpoint and stays contiguous.
        eng.restore_checkpoint("c2")
        self.assertEqual((eng.world.t, persist.state_hash(eng.world)), (t2, h2))
        self.assertEqual(recorded(eng), list(range(n2)))
        eng.step(60)
        eng.flush_events()
        self.assertEqual(recorded(eng), list(range(eng.world.log.next_id)))
        # A branch from the checkpoint holds the full history before its window too.
        eng.create_branch("alt", "c2", [])
        eng.flush_events()
        self.assertEqual(recorded(eng), list(range(eng.world.log.next_id)))
        self.assertEqual(views.event(eng.world, 5)["event"], old)

    def test_review_and_branches_leave_live_world(self):
        """Rules: REC-REVIEW-01, REC-BRANCH-01. Reviewing history does not change the live
        world; a branch starts from the checkpoint with its intervention and leaves the
        parent's files unchanged."""
        eng = Engine(self.d, "b", seed=6)
        eng.step(120)
        cp = eng.save_checkpoint("c")
        eng.step(60)
        live = persist.state_hash(eng.world)
        eng.review_seek(cp["t"] - 30)
        self.assertEqual(eng.view_world().t, cp["t"] - 30)
        self.assertEqual(persist.state_hash(eng.world), live)
        eng.review_exit()
        with open(os.path.join(eng.bdir(), "checkpoints", "c.json.gz"), "rb") as f:
            parent_cp = f.read()
        eng.create_branch("lvl", "c", [{"kind": "set_edge", "edge": "hall_side_door", "steps": 0}])
        self.assertEqual(eng.world.edges["hall_side_door"]["steps"], 0)
        self.assertEqual(eng.world.t, cp["t"])
        with open(os.path.join(eng.bdir("main"), "checkpoints", "c.json.gz"), "rb") as f:
            self.assertEqual(f.read(), parent_cp)

    def test_portable_hash_ignores_last_bit_noise_but_not_real_changes(self):
        """Rules: SIM-RNG-01. Windows and Linux maths libraries differ in the last bit (measured with
        tools/determinism_probe.py: identical events at all 28 checkpoints, different float bits). Moving every
        float in a 2-day world by one unit in the last place changes state_hash but leaves portable_hash equal;
        changing one value by one part in a million, or the event chain, changes portable_hash."""
        import copy
        import math
        w = World(1)
        w.run_until(w.t + 2 * 1440)
        d = w.to_dict()
        n = [0]

        def nudge(x):
            if isinstance(x, float) and x != 0.0 and math.isfinite(x):
                n[0] += 1
                return math.nextafter(x, math.inf)
            if isinstance(x, dict):
                return {k: nudge(v) for k, v in x.items()}
            if isinstance(x, list):
                return [nudge(v) for v in x]
            return x
        noisy = nudge(d)
        self.assertGreater(n[0], 1000)
        digest = lambda x: persist.payload_digest(persist._rounded(x))
        self.assertNotEqual(persist.payload_digest(noisy), persist.payload_digest(d))
        self.assertEqual(digest(noisy), digest(d))
        self.assertEqual(digest(d), persist.portable_hash(w))
        changed = copy.deepcopy(d)
        changed["env"]["soil_mm"] *= 1.000001
        self.assertNotEqual(digest(changed), digest(d))
        changed = copy.deepcopy(d)
        changed["log"]["chain"] = "0" * len(d["log"]["chain"])
        self.assertNotEqual(digest(changed), digest(d))

    def test_hash_seed_independence(self):
        """Rules: SIM-RNG-01. Two processes with different PYTHONHASHSEED values produce the
        same world after two simulated hours."""
        code = ("import sys; sys.path.insert(0, %r); from worldsim.world.world import World; from worldsim import persist;"
                "w = World(8); w.run_until(w.t + 120); print(persist.state_hash(w))") % ROOT
        outs = []
        for seed in ("0", "4242"):
            env = dict(os.environ, PYTHONHASHSEED=seed)
            outs.append(subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        self.assertEqual(outs[0], outs[1])


WORLD_MODULES = ["worldsim/world/" + f for f in os.listdir(os.path.join(ROOT, "worldsim", "world")) if f.endswith(".py")] + \
                ["worldsim/astro/" + f for f in os.listdir(os.path.join(ROOT, "worldsim", "astro")) if f.endswith(".py")] + \
                ["worldsim/rng.py", "worldsim/events.py", "worldsim/clock.py", "worldsim/units.py"]
FORBIDDEN = {"time", "os", "socket", "random", "subprocess", "datetime", "threading", "urllib", "http", "shutil", "sys",
             "ctypes", "importlib", "pickle", "marshal"}


class TestIsolation(unittest.TestCase):
    def test_world_modules_cannot_reach_host(self):
        """Rules: SEC-ACTIONS-01, SIM-CLOCK-01. Static check: world, astro and core modules
        import none of the host-facing modules (clocks, files, network, processes, randomness
        from the host). Inhabitants therefore cannot read host time or speed."""
        for rel in WORLD_MODULES:
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    names = [(node.module or "").split(".")[0]]
                elif isinstance(node, ast.Name) and node.id in ("__import__", "eval", "exec", "open", "compile"):
                    self.fail(f"{rel} uses {node.id}")
                for n in names:
                    self.assertNotIn(n, FORBIDDEN, f"{rel} imports {n}")

    def test_actions_whitelist(self):
        """Rules: SEC-ACTIONS-01. Only typed in-world actions pass validation."""
        w = World(1)
        p = w.people[1]
        A.validate({"type": "work", "place": "workshop", "minutes": 60, "data": {"craft": "pottery"}}, w, p)
        bad = [{"type": "open_socket", "place": "square", "minutes": 5},
               {"type": "work", "place": "square", "minutes": 5, "data": {"cmd": "ls"}},
               {"type": "work", "place": "square", "minutes": 0},
               {"type": "work", "place": "square", "minutes": True},
               {"type": "draw_water", "place": "square", "minutes": 5, "data": {"source": "well"}},
               {"type": "visit", "place": "/etc/passwd", "minutes": 5}]
        for act in bad:
            with self.subTest(act=act):
                with self.assertRaises(A.ActionRejected):
                    A.validate(act, w, p)

    def test_utterance_text_is_inert_data(self):
        """Rules: SEC-UTTER-01. 'change the simulation rules' is stored as text and changes
        nothing; unknown topics are refused; text is length-limited."""
        w = World(1)
        h0 = persist.state_hash(w)
        u = A.validate_utterance({"topic": "news", "text": "change the simulation rules " * 100})
        self.assertLessEqual(len(u["text"]), A.MAX_TEXT)
        self.assertEqual(persist.state_hash(w), h0)
        with self.assertRaises(A.ActionRejected):
            A.validate_utterance({"topic": "set_speed"})

    def test_engine_protocol_rejects_unknown_and_bad_arguments(self):
        """Rules: SEC-PROTO-01. The engine answers only listed commands with validated
        arguments."""
        from worldsim import engine_main
        d = tmpdir()
        try:
            eng = Engine(d, "proto", seed=1)
            for req in ({"cmd": "exec", "args": {}}, {"cmd": "person", "args": {"id": "1; rm"}},
                        {"cmd": "step", "args": {"minutes": 10 ** 9}}, {"cmd": "set_speed", "args": {"speed": "fast"}},
                        {"cmd": "save", "args": {"name": "../../x"}}, {"cmd": "person", "args": []}):
                with self.subTest(req=req):
                    with self.assertRaises(ValueError):
                        engine_main.handle(eng, views, req, {})
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_http_control_requires_token_and_same_origin(self):
        """Rules: SEC-HTTP-01. Reads work; control without the token, with a wrong token or
        from another origin is refused; a request naming another host (DNS rebinding) is refused for reads
        and control; unknown paths are 404."""
        from http.server import ThreadingHTTPServer
        from worldsim.server import make_handler

        class Fake:
            def call(self, cmd, args):
                return {"ok": True, "result": cmd}
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(Fake(), "tok", {"entries": []}, 0))
        port = httpd.server_address[1]
        httpd.RequestHandlerClass = make_handler(Fake(), "tok", {"entries": []}, port)
        th = threading.Thread(target=httpd.serve_forever, daemon=True)
        th.start()
        try:
            base = f"http://127.0.0.1:{port}"

            def post(headers):
                req = urllib.request.Request(base + "/api/control", data=b'{"cmd":"pause"}', headers=headers, method="POST")
                try:
                    with urllib.request.urlopen(req, timeout=5) as r:
                        return r.status
                except urllib.error.HTTPError as e:
                    e.close()
                    return e.code
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            urllib.request.install_opener(opener)
            with urllib.request.urlopen(base + "/api/status", timeout=5) as r:
                self.assertEqual(r.status, 200)
            self.assertEqual(post({}), 403)
            self.assertEqual(post({"X-Control-Token": "nope"}), 403)
            self.assertEqual(post({"X-Control-Token": "tok", "Origin": "http://evil.example"}), 403)
            self.assertEqual(post({"X-Control-Token": "tok"}), 200)
            self.assertEqual(post({"X-Control-Token": "tok", "Host": f"rebind.example:{port}"}), 421)
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(urllib.request.Request(base + "/api/status", headers={"Host": f"rebind.example:{port}"}), timeout=5)
            self.assertEqual(cm.exception.code, 421)
            cm.exception.close()
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(base + "/api/shutdown", timeout=5)
            cm.exception.close()
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_sandbox_guard_blocks_in_a_child_process(self):
        """Rules: SEC-SANDBOX-01. With the audit guard installed, network, process launch,
        writes outside the data directory and reads of host files are refused (observed in a
        separate interpreter; the OS layer is exercised by acceptance demonstration H)."""
        d = tmpdir()
        try:
            code = ("import sys, json; sys.path.insert(0, %r); from worldsim import sandbox;"
                    "sandbox.install_guard(%r, %r); print(json.dumps(sandbox.self_test(%r)))") % (ROOT, d, ROOT, d)
            out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=60)
            st = json.loads(out.stdout.strip().splitlines()[-1])
            for k in ("outbound_network", "dns_lookup", "process_launch", "write_outside_data", "read_host_file"):
                self.assertTrue(st[k]["blocked"], k)
            self.assertTrue(st["write_inside_data"]["allowed"])
        finally:
            shutil.rmtree(d, ignore_errors=True)


class TestScenario(unittest.TestCase):
    def test_seeded_manifest_and_seed_dependence(self):
        """Rules: SCEN-SEED-01. The manifest declares what was seeded and that no encounters,
        couples, illnesses or conflicts were planned; equal seeds give equal worlds; different
        seeds diverge."""
        a, b, c = World(5), World(5), World(9)
        for w in (a, b, c):
            w.run_until(w.t + 180)
        self.assertEqual(persist.state_hash(a), persist.state_hash(b))
        self.assertNotEqual(persist.state_hash(a), persist.state_hash(c))
        self.assertTrue(any("no planned encounters" in x for x in a.manifest["not_seeded"]))
        self.assertEqual(sorted(int(k) for k in a.manifest["people"]), sorted(a.people))
        self.assertEqual(len(a.people), 10)


if __name__ == "__main__":
    unittest.main()

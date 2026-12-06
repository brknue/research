"""Engine: simulation clock vs playback clock, recording, review and branches
(rules TIME-PLAYBACK-01, REC-REVIEW-01, REC-BRANCH-01).

The world has one clock: integer simulated minutes, advanced only by
``World.run_until``. The observer has a separate playback clock owned by
``Playback``. Speed, pause, achieved rate, camera, and view requests live
here and are never stored in, or readable from, the world.

* Requested speed is simulated seconds per real second. The playback clock
  accumulates owed simulated minutes; the engine processes every scheduled
  event up to the owed instant. If the host is too slow, the world simply
  advances less per real second; no event is ever skipped. Achieved speed is
  measured and reported separately.
* Pause stops the accumulator. Wall time spent paused or between sessions
  never reaches the world.
* Live mode advances the world. Review mode rebuilds a separate, read-only
  World from the recording (nearest keyframe + deterministic re-simulation)
  and never touches the live one.
* Branches: changing an earlier condition creates a named branch with its own
  directory, starting from a recorded state, with the intervention written to
  its branch manifest. The parent branch's files are never modified.
"""
from __future__ import annotations

import json
import os
import threading
import re
import time

from . import persist
from .clock import fmt_time
from .events import canonical
from .world.world import World
from .world import settlement as S
from .astro import sky, stars

NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
SPEEDS = [1, 10, 60, 600, 3600, 21600, 86400]


class Playback:
    """Observer's clock. Pure bookkeeping; owns no world state."""

    def __init__(self):
        self.requested = 60.0
        self.paused = True
        self.owed_min = 0.0
        self.achieved = 0.0
        self._win = []           # (real_dt, sim_min) samples

    def owe(self, real_dt: float) -> None:
        if self.paused:
            return
        self.owed_min += self.requested * real_dt / 60.0
        self.owed_min = min(self.owed_min, self.requested * 1.0 / 60.0 + 1.0)   # at most ~1 s backlog

    def record(self, real_dt: float, sim_min: int) -> None:
        self._win.append((real_dt, sim_min))
        tot_r = 0.0
        tot_s = 0
        keep = []
        for r, s_ in reversed(self._win):
            if tot_r > 3.0:
                break
            keep.append((r, s_))
            tot_r += r
            tot_s += s_
        self._win = list(reversed(keep))
        self.achieved = (tot_s * 60.0 / tot_r) if tot_r > 0 else 0.0


class Engine:
    def __init__(self, data_dir: str, run: str = "default", seed: int = 1, config: dict | None = None,
                 keyframe_every_min: int = 1440, create: bool = True):
        if not NAME_RE.match(run):
            raise ValueError("run name must be letters, digits, - or _")
        self.data_dir = os.path.abspath(data_dir)
        self.run = run
        self.root = os.path.join(self.data_dir, run)
        self.keyframe_every = keyframe_every_min
        self.playback = Playback()
        self.mode = "live"
        self.review = None
        self.branch = "main"
        self._offsets = {}
        self.recovered = None
        self._cosmos = {"status": "none", "region": None, "snap": None, "error": None}
        os.makedirs(self.root, exist_ok=True)
        latest = os.path.join(self.bdir(), "latest.json.gz")
        if os.path.exists(latest):
            # An existing run is resumed, never overwritten. A different requested setup is refused.
            self.world = persist.load_world(latest)
            for k in ("star_system", "origins"):
                if config and k in config and self.world.cfg.get(k) != config[k]:
                    raise ValueError(f"run {run!r} already exists with a different {k}; choose another --run name")
        elif os.path.exists(os.path.join(self.bdir(), "branch.json")):
            # The run stopped without saving (for example the process was killed). The world is deterministic,
            # so resuming from the newest keyframe that verifies loses nothing: the minutes after it are
            # simulated again exactly as before. Events recorded after that keyframe are dropped and re-recorded.
            self.world = self._recover_from_keyframe(run)
            for k in ("star_system", "origins"):
                if config and k in config and self.world.cfg.get(k) != config[k]:
                    raise ValueError(f"run {run!r} already exists with a different {k}; choose another --run name")
        else:
            self.world = World(seed, config)
            self._write_branch_meta({"name": "main", "parent": None, "from_t": self.world.t, "interventions": []})
            with open(os.path.join(self.root, "manifest.json"), "w", encoding="utf-8") as f:
                json.dump(self.world.manifest, f, indent=1, sort_keys=True, default=str)
        if self.recovered:
            self._reset_recording()
            for t_kf in self.keyframes():
                if t_kf > self.world.t:
                    os.remove(os.path.join(self.bdir(), "keyframes", f"{t_kf:012d}.json.gz"))
        self._events_written = self._count_recorded()
        self._last_keyframe_day = None
        self.keyframe()
        self._start_cosmos()

    # ---------------------------------------------------------------- the 3D universe view (OBS-COSMOS-01)
    def _start_cosmos(self):
        """Rebuild the run's origins region on a background thread, for the observer's 3D view only. The rebuild
        is deterministic (same seed and time), so it is the region the planet came from. The world never reads it."""
        prov = self.world.cfg.get("origins")
        if not prov:
            return
        self._cosmos["status"] = "computing"

        def work():
            try:
                from .astro import bridge
                from . import cosmos
                r = bridge.run_origins(prov["origins_seed"], prov["origins_t_myr"])
                self._cosmos.update(region=r, snap=cosmos.region_snapshot(r, prov["star"]), status="ready")
            except Exception as e:  # noqa: BLE001 - reported in the view, never fatal to the world
                self._cosmos.update(status="error", error=f"{type(e).__name__}: {e}")
        threading.Thread(target=work, name="cosmos-region", daemon=True).start()

    def cosmos(self) -> dict:
        from . import cosmos
        c = self._cosmos
        out = cosmos.cosmos(self.view_world(), c["region"], c["status"], c["snap"])
        if c["error"]:
            out["region_error"] = c["error"]
        return out

    def _recover_from_keyframe(self, run: str) -> World:
        """Newest keyframe that loads and verifies against the recorded events; refuse if none does."""
        kdir = os.path.join(self.bdir(), "keyframes")
        kfs = sorted(int(n.split(".")[0]) for n in os.listdir(kdir) if n.endswith(".json.gz")) if os.path.isdir(kdir) else []
        problems = []
        for t_kf in reversed(kfs):
            try:
                w = self.load_keyframe(t_kf)
            except (persist.SaveError, ValueError, KeyError, OSError) as e:
                problems.append(f"{t_kf}: {e}")
                continue
            self.recovered = {"from_keyframe_t": t_kf, "skipped_keyframes": problems,
                              "note": "the run had stopped without saving; resumed from its newest valid keyframe"}
            return w
        raise ValueError(f"run {run!r} exists but has no saved state and no usable keyframe; "
                         "its files are kept, choose another --run name")

    # ---------------------------------------------------------------- world and its archive
    @property
    def world(self) -> World:
        return self._world

    @world.setter
    def world(self, w: World):
        self._world = w
        self._attach_archive(w)

    def _attach_archive(self, w: World):
        """Events that left the world's memory are read back from this branch's events.jsonl, for the
        observatory only (EventLog.get). World rules never see them (EventLog.get_live)."""
        branch = self.branch
        w.log.archive = lambda eid: self._archived_event(branch, eid)

    def _archived_event(self, branch: str, eid: int):
        """Read event eid from a branch's events.jsonl. Line offsets are indexed incrementally; the
        index is dropped whenever the file is rewritten (restore, branch creation)."""
        path = os.path.join(self.bdir(branch), "events.jsonl")
        if not os.path.exists(path):
            return None
        idx = self._offsets.setdefault(branch, {"offsets": [], "pos": 0})
        offs = idx["offsets"]
        if eid >= len(offs):
            with open(path, "rb") as f:
                f.seek(idx["pos"])
                while len(offs) <= eid:
                    start = f.tell()
                    line = f.readline()
                    if not line.endswith(b"\n"):
                        break
                    offs.append(start)
                    idx["pos"] = f.tell()
        if eid >= len(offs):
            return None
        with open(path, "rb") as f:
            f.seek(offs[eid])
            ev = json.loads(f.readline())
        return ev if ev.get("id") == eid else None

    # ---------------------------------------------------------------- paths
    def bdir(self, branch=None):
        d = os.path.join(self.root, "branches", branch or self.branch)
        os.makedirs(os.path.join(d, "keyframes"), exist_ok=True)
        os.makedirs(os.path.join(d, "checkpoints"), exist_ok=True)
        return d

    def _write_branch_meta(self, meta):
        with open(os.path.join(self.bdir(meta["name"]), "branch.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=1, sort_keys=True)

    def _count_recorded(self):
        p = os.path.join(self.bdir(), "events.jsonl")
        if not os.path.exists(p):
            return 0
        with open(p, "rb") as f:
            return sum(1 for _ in f)

    # ---------------------------------------------------------------- recording
    def flush_events(self):
        """Append events not yet recorded. Line n of events.jsonl is event id n, for the whole
        history of the branch from event 0."""
        lg = self.world.log
        if self._events_written > lg.next_id:
            self._reset_recording()
            return
        if self._events_written < lg.base:
            raise RuntimeError("events left the world's memory before they were recorded")
        if self._events_written < lg.next_id:
            with open(os.path.join(self.bdir(), "events.jsonl"), "a", encoding="utf-8") as f:
                for ev in lg.events[self._events_written - lg.base:]:
                    f.write(canonical(ev) + "\n")
            self._events_written = lg.next_id

    def _reset_recording(self, source: str | None = None):
        """Make this branch's events.jsonl hold exactly the live world's history: the recorded
        lines before the world's in-memory window (from `source`, default this branch's own file),
        then the window itself. Used after a restore and when a branch starts."""
        lg = self.world.log
        path = os.path.join(self.bdir(), "events.jsonl")
        src = source or path
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as out:
            n = 0
            if lg.base and os.path.exists(src):
                with open(src, encoding="utf-8") as f:
                    for line in f:
                        if n >= lg.base:
                            break
                        out.write(line)
                        n += 1
            if n != lg.base:
                raise RuntimeError(f"recording holds {n} events before the window, expected {lg.base}")
            for ev in lg.events:
                out.write(canonical(ev) + "\n")
        os.replace(tmp, path)
        self._offsets.pop(self.branch, None)
        self._events_written = lg.next_id

    def keyframe(self):
        d = self.world.to_dict()
        lg = d["log"]
        d["log"] = {"events_n": lg["base"] + len(lg["events"]), "base": lg["base"], "chain_base": lg["chain_base"],
                    "kind_counts": lg["kind_counts"], "chain": lg["chain"], "events": []}
        path = os.path.join(self.bdir(), "keyframes", f"{self.world.t:012d}.json.gz")
        persist.save(d, path)
        self._last_keyframe_day = self.world.t // self.keyframe_every
        self.flush_events()

    def keyframes(self, branch=None):
        d = os.path.join(self.bdir(branch), "keyframes")
        return sorted(int(n.split(".")[0]) for n in os.listdir(d) if n.endswith(".json.gz") and n[0] != ".")

    def load_keyframe(self, t_kf: int, branch=None) -> World:
        path = os.path.join(self.bdir(branch), "keyframes", f"{t_kf:012d}.json.gz")
        with open(path, "rb") as f:
            env = json.loads(persist._bounded_gunzip(f.read()))
        payload = env["payload"]
        if persist.payload_digest(payload) != env["sha256"]:
            raise persist.SaveError("keyframe checksum mismatch")
        kl = payload["log"]
        n, base = kl["events_n"], kl.get("base", 0)
        events = []
        with open(os.path.join(self.bdir(branch), "events.jsonl"), encoding="utf-8") as f:
            for i, line in enumerate(f):
                if i >= n:
                    break
                if i >= base:
                    events.append(json.loads(line))
        payload["log"] = {"events": events, "chain": kl["chain"], "base": base,
                          "chain_base": kl.get("chain_base", "0" * 64), "kind_counts": kl.get("kind_counts", {})}
        persist.validate_payload(payload)
        w = World.from_dict(payload)
        self._attach_archive(w)
        return w

    # ---------------------------------------------------------------- advancing
    def advance_to(self, t_target: int, budget_s: float | None = None) -> int:
        """Advance the live world to t_target (or as far as the budget allows). Returns minutes advanced."""
        w = self.world
        start_t = w.t
        deadline = time.monotonic() + budget_s if budget_s else None
        while w.t < t_target:
            nxt = min(t_target, (w.t // self.keyframe_every + 1) * self.keyframe_every)
            if deadline is None:
                w.run_until(nxt)
            else:
                # run in small slices so a slow host lags instead of blocking
                slice_end = min(nxt, w.t + 15)
                w.run_until(slice_end)
            if w.t // self.keyframe_every != self._last_keyframe_day:
                self.keyframe()
            if deadline is not None and time.monotonic() > deadline:
                break
        return w.t - start_t

    def tick(self, real_dt: float, budget_s: float = 0.05) -> int:
        """Called by the serving loop with the real seconds elapsed. Never changes world rules."""
        if self.mode != "live":
            return 0
        pb = self.playback
        pb.owe(real_dt)
        whole = int(pb.owed_min)
        adv = 0
        if whole >= 1:
            adv = self.advance_to(self.world.t + whole, budget_s)
            pb.owed_min -= adv
        pb.record(real_dt, adv) if not pb.paused else pb.record(real_dt, 0)
        return adv

    def step(self, minutes: int = 1) -> int:
        if self.mode != "live":
            raise ValueError("step works on the live world; leave review mode first")
        return self.advance_to(self.world.t + max(1, int(minutes)))

    # ---------------------------------------------------------------- checkpoints and branches
    def save_checkpoint(self, name: str) -> dict:
        if not NAME_RE.match(name):
            raise ValueError("checkpoint name must be letters, digits, - or _")
        self.flush_events()
        path = os.path.join(self.bdir(), "checkpoints", f"{name}.json.gz")
        digest = persist.save(self.world.to_dict(), path)
        persist.save(self.world.to_dict(), os.path.join(self.bdir(), "latest.json.gz"))
        return {"checkpoint": name, "t": self.world.t, "sha256": digest, "state_hash": persist.state_hash(self.world)}

    def checkpoints(self):
        d = os.path.join(self.bdir(), "checkpoints")
        return sorted(n[:-8] for n in os.listdir(d) if n.endswith(".json.gz") and not n.startswith("."))

    def restore_checkpoint(self, name: str) -> dict:
        if not NAME_RE.match(name):
            raise ValueError("bad checkpoint name")
        path = os.path.join(self.bdir(), "checkpoints", f"{name}.json.gz")
        w = persist.load_world(path)        # raises SaveError and leaves the live world untouched
        self.world = w
        self.mode = "live"
        self.review = None
        self.playback.paused = True
        # The recording continues from the restored point: later events of this branch are dropped.
        self._reset_recording()
        for t_kf in self.keyframes():
            if t_kf > w.t:
                os.remove(os.path.join(self.bdir(), "keyframes", f"{t_kf:012d}.json.gz"))
        self._last_keyframe_day = w.t // self.keyframe_every
        return {"restored": name, "t": w.t, "state_hash": persist.state_hash(w)}

    def create_branch(self, name: str, from_checkpoint: str, interventions: list) -> dict:
        if not NAME_RE.match(name) or name == self.branch:
            raise ValueError("bad branch name")
        if os.path.exists(os.path.join(self.root, "branches", name, "branch.json")):
            raise ValueError("branch exists")
        src = os.path.join(self.bdir(), "checkpoints", f"{from_checkpoint}.json.gz")
        w = persist.load_world(src)
        for iv in interventions:
            w.apply_intervention(iv)
        w.cfg = dict(w.cfg, seeded_interventions=list(w.cfg.get("seeded_interventions", [])) +
                     [{"branch": name, "at_t": w.t, **iv} for iv in interventions])
        parent = self.branch
        parent_events = os.path.join(self.bdir(parent), "events.jsonl")
        self.flush_events()
        self.branch = name
        self._write_branch_meta({"name": name, "parent": parent, "from_checkpoint": from_checkpoint, "from_t": w.t,
                                 "interventions": interventions})
        self.world = w
        self._reset_recording(source=parent_events)
        self.keyframe()
        self.save_checkpoint("branch_start")
        return {"branch": name, "parent": parent, "t": w.t}

    def switch_branch(self, name: str):
        if not NAME_RE.match(name) or not os.path.exists(os.path.join(self.root, "branches", name, "branch.json")):
            raise ValueError("no such branch")
        self.flush_events()
        persist.save(self.world.to_dict(), os.path.join(self.bdir(), "latest.json.gz"))
        self.branch = name
        latest = os.path.join(self.bdir(), "latest.json.gz")
        cps = self.checkpoints()
        self.world = persist.load_world(latest if os.path.exists(latest) else os.path.join(self.bdir(), "checkpoints", cps[-1] + ".json.gz"))
        self._events_written = self._count_recorded()
        self.mode, self.review = "live", None
        return {"branch": name, "t": self.world.t}

    def branches(self):
        d = os.path.join(self.root, "branches")
        out = []
        for n in sorted(os.listdir(d)):
            try:
                with open(os.path.join(d, n, "branch.json"), encoding="utf-8") as f:
                    out.append(json.load(f))
            except OSError:
                pass
        return out

    # ---------------------------------------------------------------- review (recorded history)
    def review_seek(self, t: int) -> dict:
        self.flush_events()
        kfs = [k for k in self.keyframes() if k <= t]
        if not kfs:
            raise ValueError("no recording before that time")
        if t > self.world.t:
            raise ValueError("cannot review the future; that would be advancing the world")
        w = self.load_keyframe(kfs[-1])
        w.run_until(t)
        self.review = w
        self.mode = "review"
        self.playback.paused = True
        return {"mode": "review", "t": w.t, "from_keyframe": kfs[-1]}

    def review_exit(self):
        self.review = None
        self.mode = "live"
        return {"mode": "live", "t": self.world.t}

    def view_world(self) -> World:
        return self.review if self.mode == "review" and self.review is not None else self.world

    # ---------------------------------------------------------------- status
    def status(self) -> dict:
        w = self.view_world()
        return {"mode": self.mode, "branch": self.branch, "run": self.run, "seed": w.seed, "t": w.t,
                "sim_time": fmt_time(w.t), "elapsed_min": w.t - (w.cfg["start_day"] * 1440 + 360),
                "live_t": self.world.t, "live_time": fmt_time(self.world.t),
                "speed_requested": self.playback.requested, "speed_achieved": round(self.playback.achieved, 1),
                "paused": self.playback.paused, "events": w.log.next_id, "pending_events": len(w.sched.queue),
                "checkpoints": self.checkpoints(), "branches": [b["name"] for b in self.branches()],
                "assumptions": {"fidelity": w.cfg["fidelity"], "control": w.cfg["control"],
                                "weather_pain_hypothesis": w.cfg["weather_pain_hypothesis"],
                                "infection_import_per_day": w.cfg["infection_import_per_day"],
                                "interventions": w.cfg.get("seeded_interventions", [])},
                "keyframes": len(self.keyframes()), "recovered": self.recovered}

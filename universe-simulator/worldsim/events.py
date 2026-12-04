"""Append-only event log with causal links and a hash chain (rule SIM-LOG-01).

Causal links carry a ``link`` label:

* ``recorded``  the engine applied this cause directly (a perception record is
                an input to the decision it fed).
* ``inferred``  a contributing factor attributed by a documented heuristic.
                The observatory marks these as incomplete explanations.

Equal chain heads mean equal ordered histories (up to SHA-256 collision).
"""
from __future__ import annotations

import hashlib
import json


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def json_native(obj):
    """Return obj as it will look after a JSON round trip (string keys, lists for tuples).

    Everything stored in the log goes through this, so a world that was saved
    and reloaded holds exactly the same values as one that was never saved
    (dict keys such as person ids would otherwise be ints in memory and
    strings after reloading, and would hash in a different order)."""
    return json.loads(json.dumps(obj, separators=(",", ":"), ensure_ascii=True))


def cause(eid: int, link: str = "recorded", note: str = "") -> dict:
    if link not in ("recorded", "inferred"):
        raise ValueError(link)
    c = {"event": eid, "link": link}
    if note:
        c["note"] = note
    return c


class EventLog:
    def __init__(self):
        self.events: list[dict] = []
        self.by_actor: dict[int, list[int]] = {}
        self.effects: dict[int, list[int]] = {}
        self.chain = "0" * 64

    def add(self, t, kind: str, actors=(), place=None, data=None, causes=()) -> int:
        eid = len(self.events)
        ev = {"id": eid, "t": t, "kind": kind, "actors": list(actors), "place": place,
              "data": json_native(data or {}), "causes": json_native([dict(c) for c in causes])}
        self.events.append(ev)
        self._index(ev)
        self.chain = hashlib.sha256((self.chain + canonical(ev)).encode()).hexdigest()
        return eid

    def _index(self, ev):
        for a in ev["actors"]:
            self.by_actor.setdefault(a, []).append(ev["id"])
        for c in ev["causes"]:
            self.effects.setdefault(c["event"], []).append(ev["id"])

    def get(self, eid: int):
        return self.events[eid] if 0 <= eid < len(self.events) else None

    def for_actor(self, actor: int, limit: int = 200, kinds=None) -> list[dict]:
        out = []
        for eid in reversed(self.by_actor.get(actor, [])):
            ev = self.events[eid]
            if kinds and ev["kind"] not in kinds:
                continue
            out.append(ev)
            if len(out) >= limit:
                break
        return out

    def upstream(self, eid: int, depth: int = 5) -> list[dict]:
        seen, frontier, out = {eid}, [eid], []
        for _ in range(depth):
            nxt = []
            for e in frontier:
                for c in self.events[e]["causes"]:
                    p = c["event"]
                    if p not in seen and 0 <= p < len(self.events):
                        seen.add(p)
                        nxt.append(p)
                        out.append(self.events[p])
            frontier = nxt
        return out

    def downstream(self, eid: int, depth: int = 5, limit: int = 300) -> list[dict]:
        seen, frontier, out = {eid}, [eid], []
        for _ in range(depth):
            nxt = []
            for e in frontier:
                for child in self.effects.get(e, []):
                    if child not in seen:
                        seen.add(child)
                        nxt.append(child)
                        out.append(self.events[child])
                        if len(out) >= limit:
                            return out
            frontier = nxt
        return out

    def to_dict(self) -> dict:
        return {"events": self.events, "chain": self.chain}

    @classmethod
    def from_dict(cls, d: dict) -> "EventLog":
        log = cls()
        for ev in d["events"]:
            log.events.append(ev)
            log._index(ev)
        log.chain = d["chain"]
        if log.recompute_chain() != log.chain:
            raise ValueError("event log hash chain does not match its events")
        return log

    def recompute_chain(self) -> str:
        h = "0" * 64
        for ev in self.events:
            h = hashlib.sha256((h + canonical(ev)).encode()).hexdigest()
        return h

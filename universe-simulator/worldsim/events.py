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
    """Events are kept in memory for a recent window only (rule SIM-LOG-01).

    Ids are global and never reused. ``base`` is the id of the oldest event still in memory;
    ``chain_base`` is the hash chain value just before it, so the chain over the in-memory
    events still verifies against the head of the full history. Older events are not lost when
    the engine records them to disk (events.jsonl); ``archive`` can be set to a reader for them,
    which only the observatory uses. World rules use ``get_live``, so what a person does can never
    depend on whether an archive is attached. ``kind_counts`` counts every event ever added.
    """

    def __init__(self):
        self.events: list[dict] = []
        self.base = 0
        self.chain_base = "0" * 64
        self.by_actor: dict[int, list[int]] = {}
        self.effects: dict[int, list[int]] = {}
        self.kind_counts: dict[str, int] = {}
        self.chain = "0" * 64
        self.archive = None          # optional callable(eid) -> event dict or None; never serialized

    @property
    def next_id(self) -> int:
        return self.base + len(self.events)

    def add(self, t, kind: str, actors=(), place=None, data=None, causes=()) -> int:
        eid = self.next_id
        ev = {"id": eid, "t": t, "kind": kind, "actors": list(actors), "place": place,
              "data": json_native(data or {}), "causes": json_native([dict(c) for c in causes])}
        self.events.append(ev)
        self._index(ev)
        self.kind_counts[kind] = self.kind_counts.get(kind, 0) + 1
        self.chain = hashlib.sha256((self.chain + canonical(ev)).encode()).hexdigest()
        return eid

    def _index(self, ev):
        for a in ev["actors"]:
            self.by_actor.setdefault(a, []).append(ev["id"])
        for c in ev["causes"]:
            self.effects.setdefault(c["event"], []).append(ev["id"])

    def compact(self, keep_from_t: int) -> int:
        """Drop events older than keep_from_t from memory. Returns how many were dropped."""
        n = 0
        h = self.chain_base
        while n < len(self.events) and self.events[n]["t"] < keep_from_t:
            h = hashlib.sha256((h + canonical(self.events[n])).encode()).hexdigest()
            n += 1
        if not n:
            return 0
        self.events = self.events[n:]
        self.base += n
        self.chain_base = h
        lo = self.base
        for a in list(self.by_actor):
            ids = [i for i in self.by_actor[a] if i >= lo]
            if ids:
                self.by_actor[a] = ids
            else:
                del self.by_actor[a]
        for k in list(self.effects):
            if k < lo:
                del self.effects[k]
        return n

    def get_live(self, eid: int):
        """An event still in memory, else None. The only lookup world rules may use."""
        i = eid - self.base
        return self.events[i] if 0 <= i < len(self.events) else None

    def get(self, eid: int):
        """For the observatory: in memory, else from the attached archive, else None."""
        ev = self.get_live(eid)
        if ev is None and self.archive is not None and 0 <= eid < self.base:
            ev = self.archive(eid)
        return ev

    def for_actor(self, actor: int, limit: int = 200, kinds=None) -> list[dict]:
        """Most recent first, from the in-memory window only."""
        out = []
        for eid in reversed(self.by_actor.get(actor, [])):
            ev = self.get_live(eid)
            if ev is None or (kinds and ev["kind"] not in kinds):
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
                ev = self.get(e)
                for c in (ev["causes"] if ev else []):
                    p = c["event"]
                    if p not in seen:
                        pe = self.get(p)
                        if pe is not None:
                            seen.add(p)
                            nxt.append(p)
                            out.append(pe)
            frontier = nxt
        return out

    def downstream(self, eid: int, depth: int = 5, limit: int = 300) -> list[dict]:
        """Effects are indexed for the in-memory window only."""
        seen, frontier, out = {eid}, [eid], []
        for _ in range(depth):
            nxt = []
            for e in frontier:
                for child in self.effects.get(e, []):
                    if child not in seen:
                        ce = self.get_live(child)
                        if ce is None:
                            continue
                        seen.add(child)
                        nxt.append(child)
                        out.append(ce)
                        if len(out) >= limit:
                            return out
            frontier = nxt
        return out

    def to_dict(self) -> dict:
        return {"events": self.events, "chain": self.chain, "base": self.base, "chain_base": self.chain_base,
                "kind_counts": self.kind_counts}

    @classmethod
    def from_dict(cls, d: dict) -> "EventLog":
        log = cls()
        log.base = d.get("base", 0)
        log.chain_base = d.get("chain_base", "0" * 64)
        for i, ev in enumerate(d["events"]):
            if ev.get("id") != log.base + i:
                raise ValueError("event ids are not contiguous from the log base")
            log.events.append(ev)
            log._index(ev)
        if "kind_counts" in d:
            log.kind_counts = dict(d["kind_counts"])
        else:
            for ev in log.events:
                log.kind_counts[ev["kind"]] = log.kind_counts.get(ev["kind"], 0) + 1
        log.chain = d["chain"]
        if log.recompute_chain() != log.chain:
            raise ValueError("event log hash chain does not match its events")
        return log

    def recompute_chain(self) -> str:
        h = self.chain_base
        for ev in self.events:
            h = hashlib.sha256((h + canonical(ev)).encode()).hexdigest()
        return h

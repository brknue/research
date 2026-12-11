"""Minds: memory, beliefs and relationships from one person's point of view
(rules MIND-MEM-01, MIND-BELIEF-01, MIND-BELIEF-02, MIND-REL-01).

* Memories are records of what *this* person perceived, inferred, was told or
  read. Each has a source type, a confidence and a strength that decays as a
  power function of age (Wixted & Ebbesen 1991 form; exponent is a DESIGN
  value) and slower for emotionally salient items (McGaugh 2004, qualitative).
* Beliefs are keyed propositions with a version history. Revision appends a
  version; earlier versions are never overwritten, so "what she thought
  before she was told" stays inspectable.
* Relationships are directed and multi-dimensional. Each change is logged with
  the event that caused it.

Nothing in here can read world truth. The engine passes in percepts and
utterances; this module only stores what the person got.
"""
from __future__ import annotations

import math

SOURCES = ("observed", "heard", "inferred", "told", "record", "felt")
# Design choice (MIND-REL-01), not from a source: time constant for resentment to
# fade without new grievances. 21 days means a half-life of about 15 days.
RESENTMENT_TAU_DAYS = 21.0
# Affection fades much more slowly without contact (design, MIND-REL-01). Found necessary by the
# 90-day smoke runs: with saturating increments but no fading, affection between people who meet
# daily reached 0.99+ within five weeks.
AFFECTION_TAU_DAYS = 90.0

# Bounded histories (design, MIND-REL-01 / MIND-BELIEF-01), so a mind's record does not grow without
# limit over years. Consecutive daily fading of one field is merged into one entry (the net change is
# kept exactly); beyond these limits the oldest entries are dropped and counted. No world rule reads
# old entries: decisions use only current relationship values and the latest belief version.
REL_HISTORY_KEEP = 500        # entries per relationship
BELIEF_VERSIONS_KEEP = 50     # versions per belief

# Beliefs about one episode, keyed "<prefix><event id>" (MIND-BELIEF-02). Such a belief is forgotten when the
# person's last memory of that episode is forgotten: an interpretation does not outlive the memory it is about.
# Beliefs about people, places and things (kin:, seen:, edge:, health:, ...) are not episode beliefs.
EPISODE_BELIEF_PREFIXES = ("snub:",)

# Mood (MIND-MOOD-01, design). A change in how one feels toward someone also moves one's mood: warmth and gratitude
# lift it, resentment lowers it, by MOOD_W x the change. Valence is kept in [-1, 1].
MOOD_W_WARM = 1.0
MOOD_W_RESENT = 1.0
MOOD_HISTORY_KEEP = 40

REL_FIELDS = ("familiarity", "affection", "trust_promises", "trust_skill", "resentment",
              "gratitude", "attraction", "dependence", "commitment")


class Mind:
    def __init__(self, capacity: int = 400):
        self.capacity = capacity
        self.memories: list[dict] = []
        self.next_mem = 0
        self.beliefs: dict[str, list[dict]] = {}
        self.rel: dict[str, dict] = {}            # str(other id) -> fields
        self.rel_history: dict[str, list] = {}
        self.history_dropped: dict[str, int] = {}  # "rel:<other>" or "belief:<key>" -> entries dropped
        self.prefs: dict[str, float] = {}         # learned preferences, e.g. seat_front
        self.skills: dict[str, float] = {}
        self.knowledge: dict[str, dict] = {}      # topic -> {how: source, since: t}
        self.goals: list[dict] = []
        self.working: list[dict] = []             # last few percepts (minutes)
        self.mood: dict = {"valence": 0.0, "loneliness": 0.0}   # MIND-MOOD-01
        self.mood_history: list[dict] = []

    # --- memory -------------------------------------------------------------------
    def remember(self, t: int, kind: str, content: dict, source: str, confidence: float,
                 salience: float = 0.3, event_id=None, about=()) -> int:
        if source not in SOURCES:
            raise ValueError(source)
        mid = self.next_mem
        self.next_mem += 1
        self.memories.append({"id": mid, "t": t, "kind": kind, "content": content, "source": source,
                              "confidence": round(confidence, 4), "salience": salience,
                              "event": event_id, "about": list(about), "rehearsed": 0})
        if len(self.memories) > self.capacity:
            self.memories.sort(key=lambda m: (self.strength(m, t), m["id"]))
            gone = self.memories.pop(0)
            self.memories.sort(key=lambda m: m["id"])
            self._forget_episode(gone["event"])
        return mid

    def _forget_episode(self, event_id) -> None:
        """MIND-BELIEF-02: once no remaining memory is of an episode, the beliefs about that episode and any
        intention to bring it up are forgotten too."""
        if event_id is None or any(m["event"] == event_id for m in self.memories):
            return
        dropped = self.history_dropped
        for prefix in EPISODE_BELIEF_PREFIXES:
            if self.beliefs.pop(f"{prefix}{event_id}", None) is not None:
                dropped["forgotten_episode_beliefs"] = dropped.get("forgotten_episode_beliefs", 0) + 1
        keep = [g for g in self.goals if g.get("about_event") != event_id]
        if len(keep) != len(self.goals):
            dropped["forgotten_episode_goals"] = dropped.get("forgotten_episode_goals", 0) + len(self.goals) - len(keep)
            self.goals[:] = keep

    def strength(self, m: dict, now: int) -> float:
        age_d = max(0.0, (now - m["t"]) / 1440.0)
        d = 0.35 * (1.0 - 0.6 * m["salience"])
        return (1.0 + age_d) ** (-d) * (1.0 + 0.1 * m["rehearsed"])

    def recall(self, now: int, pred, min_strength: float = 0.25) -> list[dict]:
        return [m for m in self.memories if pred(m) and self.strength(m, now) >= min_strength]

    # --- beliefs ------------------------------------------------------------------
    def believe(self, t: int, key: str, value, confidence: float, source: str, evidence=(), note="") -> dict:
        v = {"t": t, "value": value, "confidence": round(confidence, 4), "source": source,
             "evidence": list(evidence)}
        if note:
            v["note"] = note
        h = self.beliefs.setdefault(key, [])
        h.append(v)
        if len(h) > BELIEF_VERSIONS_KEEP:
            n = len(h) - BELIEF_VERSIONS_KEEP
            del h[:n]
            self.history_dropped["belief:" + key] = self.history_dropped.get("belief:" + key, 0) + n
        return v

    def belief(self, key: str):
        h = self.beliefs.get(key)
        return h[-1] if h else None

    # --- relationships ------------------------------------------------------------
    def r(self, other: int) -> dict:
        k = str(other)
        if k not in self.rel:
            self.rel[k] = {"familiarity": 0.0, "affection": 0.0, "trust_promises": [1.0, 1.0],
                           "trust_skill": {}, "resentment": 0.0, "gratitude": 0.0, "attraction": 0.0,
                           "dependence": 0.0, "commitment": 0.0, "last_contact": None}
        return self.rel[k]

    def adjust(self, t: int, other: int, fld: str, delta: float, event_id=None, why: str = "",
               saturating: bool = False):
        """Change one scalar relationship field and log it (MIND-REL-01).

        With saturating=True a positive delta is scaled by the room left below the
        ceiling (design choice), so many small repeated experiences approach but do
        not pin the value at 1.0.
        """
        r = self.r(other)
        old = r[fld]
        if not isinstance(old, (int, float)) or isinstance(old, bool):
            raise TypeError(f"relationship field {fld} is not a scalar; use its own update method")
        lo, hi = (-1.0, 1.0) if fld == "affection" else (0.0, 1.0)
        if saturating and delta > 0 and old > 0:
            delta *= (hi - old) / hi
        r[fld] = round(max(lo, min(hi, old + delta)), 6)
        self._log_rel(str(other), {"t": t, "field": fld, "from": old, "to": r[fld], "event": event_id, "why": why})
        d = r[fld] - old
        if why != "time passed" and d > 0 and fld in ("affection", "gratitude"):
            self.mood_impulse(t, MOOD_W_WARM * d, why, event_id, other)
        elif why != "time passed" and d > 0 and fld == "resentment":
            self.mood_impulse(t, -MOOD_W_RESENT * d, why, event_id, other)

    def mood_impulse(self, t: int, delta: float, why: str, event_id=None, about=None):
        """MIND-MOOD-01: an experience moves the mood; logged with its cause."""
        old = self.mood["valence"]
        self.mood["valence"] = round(max(-1.0, min(1.0, old + delta)), 6)
        if self.mood["valence"] != old:
            self.mood_history.append({"t": t, "from": old, "to": self.mood["valence"], "why": why, "event": event_id,
                                      "about": about})
            del self.mood_history[:-MOOD_HISTORY_KEEP]

    def _log_rel(self, k: str, entry: dict):
        h = self.rel_history.setdefault(k, [])
        if entry["why"] == "time passed":
            for prev in reversed(h[-4:]):
                if prev["field"] != entry["field"]:
                    continue
                if prev["why"] == "time passed" and prev["to"] == entry["from"]:
                    prev["to"] = entry["to"]
                    prev["t_end"] = entry["t"]
                    return
                break
        h.append(entry)
        if len(h) > REL_HISTORY_KEEP:
            n = len(h) - REL_HISTORY_KEEP
            del h[:n]
            self.history_dropped["rel:" + k] = self.history_dropped.get("rel:" + k, 0) + n

    def add_grievance(self, t: int, other: int, delta: float, event_id=None, why: str = ""):
        """Raise resentment by delta scaled by the room left below the ceiling (MIND-REL-01).

        Design choice: increments shrink as resentment approaches 1.0, so a run of
        perceived snubs approaches the ceiling without pinning it there.
        """
        self.adjust(t, other, "resentment", delta, event_id, why, saturating=True)

    def relax_resentment(self, t: int, days: float):
        """Resentment and affection relax towards zero without new grievances or contact (MIND-REL-01, design).

        Time constants RESENTMENT_TAU_DAYS and AFFECTION_TAU_DAYS. Each change is logged in rel_history; values
        below 0.001 are set to zero so the history does not grow forever.
        """
        for field, tau in (("resentment", RESENTMENT_TAU_DAYS), ("affection", AFFECTION_TAU_DAYS)):
            f = math.exp(-days / tau)
            for k in sorted(self.rel):
                old = self.rel[k][field]
                if old <= 0.0:
                    continue
                new = round(old * f, 6)
                if new < 0.001:
                    new = 0.0
                self.rel[k][field] = new
                self._log_rel(k, {"t": t, "field": field, "from": old, "to": new, "event": None, "why": "time passed"})

    def record_promise(self, t: int, other: int, kept: bool, event_id=None, why: str = ""):
        """trust_promises is a Beta(kept + 1, broken + 1) count pair (MIND-REL-01)."""
        r = self.r(other)
        old = list(r["trust_promises"])
        r["trust_promises"][0 if kept else 1] += 1.0
        self._log_rel(str(other), {"t": t, "field": "trust_promises", "from": old, "to": list(r["trust_promises"]),
                                   "event": event_id, "why": why})

    def to_dict(self):
        return {"capacity": self.capacity, "memories": self.memories, "next_mem": self.next_mem,
                "beliefs": self.beliefs, "rel": self.rel, "rel_history": self.rel_history,
                "history_dropped": self.history_dropped,
                "prefs": self.prefs, "skills": self.skills, "knowledge": self.knowledge,
                "goals": self.goals, "working": self.working, "mood": self.mood, "mood_history": self.mood_history}

    @classmethod
    def from_dict(cls, d):
        m = cls(d["capacity"])
        for k in ("memories", "next_mem", "beliefs", "rel", "rel_history", "prefs", "skills",
                  "knowledge", "goals", "working"):
            setattr(m, k, d[k])
        m.history_dropped = dict(d.get("history_dropped", {}))
        m.mood = dict(d.get("mood", {"valence": 0.0, "loneliness": 0.0}))
        m.mood_history = list(d.get("mood_history", []))
        return m

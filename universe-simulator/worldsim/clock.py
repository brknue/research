"""Simulation clock and stable event scheduler (rules SIM-CLOCK-01, SIM-SCHED-01).

Simulated time is an integer count of minutes since the run epoch. Nothing in
the world reads host time. The scheduler orders pending events by
(time, priority, sequence number); the sequence number is assigned when the
event is scheduled, so the order is a pure function of world history and never
of host timing. The whole queue is saved in checkpoints.
"""
from __future__ import annotations

import heapq

MIN_PER_HOUR = 60
MIN_PER_DAY = 1440
DAYS_PER_YEAR = 365

# Priorities: lower runs first at equal time.
PRIO_ENV = 0        # light, weather, resources
PRIO_BODY = 10      # physiology, illness course
PRIO_PERCEPT = 20   # perception sweeps
PRIO_SOCIAL = 30    # conversation turns, social expectations
PRIO_AGENT = 40     # decisions and activity completion


def fmt_time(t_min: int) -> str:
    day = t_min // MIN_PER_DAY
    year = day // DAYS_PER_YEAR + 1
    doy = day % DAYS_PER_YEAR + 1
    hh = (t_min % MIN_PER_DAY) // 60
    mm = t_min % 60
    return f"Year {year}, day {doy}, {hh:02d}:{mm:02d}"


class Scheduler:
    def __init__(self):
        self.queue: list[list] = []
        self.seq = 0

    def schedule(self, t: int, prio: int, kind: str, payload: dict) -> int:
        if not isinstance(t, int):
            raise TypeError("event time must be an integer minute")
        self.seq += 1
        heapq.heappush(self.queue, [t, prio, self.seq, kind, payload])
        return self.seq

    def peek_time(self):
        return self.queue[0][0] if self.queue else None

    def pop(self):
        return heapq.heappop(self.queue)

    def cancel(self, pred) -> int:
        before = len(self.queue)
        self.queue = [e for e in self.queue if not pred(e)]
        heapq.heapify(self.queue)
        return before - len(self.queue)

    def pending(self) -> list[list]:
        return sorted(self.queue)

    def to_dict(self):
        return {"queue": sorted(self.queue), "seq": self.seq}

    @classmethod
    def from_dict(cls, d):
        s = cls()
        s.queue = [list(e) for e in d["queue"]]
        heapq.heapify(s.queue)
        s.seq = d["seq"]
        return s

"""Deterministic random number streams (rule SIM-RNG-01).

Every stochastic subsystem draws from its own SplitMix64 stream, derived by
hashing (seed, purpose, entity id). Streams share no state, so reading the
world, changing the viewer focus or adding an observer cannot shift the numbers
another subsystem receives. A stream's whole state is one integer, so it is
saved in checkpoints exactly.

Python's built-in ``hash`` is never used for strings (it is randomised per
process by PYTHONHASHSEED).

Reproducibility limit (docs/REPRODUCIBILITY.md): integer draws are identical on
every platform. Draws passed through ``math.log``/``math.cos`` (gauss,
exponential, lognormal) are identical on the same platform and Python build; a
different C maths library may change the last bit.
"""
from __future__ import annotations

import hashlib
import math

MASK64 = (1 << 64) - 1
GOLDEN = 0x9E3779B97F4A7C15


def mix64(z: int) -> int:
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
    return z ^ (z >> 31)


def key_hash(*parts) -> int:
    """Stable 64-bit hash of ints and strings (independent of PYTHONHASHSEED)."""
    h = hashlib.blake2b(digest_size=8)
    for p in parts:
        if isinstance(p, bool):
            p = int(p)
        if isinstance(p, int):
            h.update(b"i" + (p & MASK64).to_bytes(8, "little"))
        elif isinstance(p, str):
            b = p.encode("utf-8")
            h.update(b"s" + len(b).to_bytes(4, "little") + b)
        else:
            raise TypeError(f"key_hash accepts int or str, got {type(p).__name__}")
    return int.from_bytes(h.digest(), "little")


class Stream:
    __slots__ = ("state",)

    def __init__(self, seed: int):
        self.state = seed & MASK64

    @classmethod
    def derive(cls, *parts) -> "Stream":
        return cls(key_hash(*parts))

    def next_u64(self) -> int:
        self.state = (self.state + GOLDEN) & MASK64
        return mix64(self.state)

    def random(self) -> float:
        return (self.next_u64() >> 11) * (1.0 / 9007199254740992.0)

    def uniform(self, a: float, b: float) -> float:
        return a + (b - a) * self.random()

    def randint(self, a: int, b: int) -> int:
        n = b - a + 1
        if n <= 0:
            raise ValueError("empty range")
        limit = MASK64 - (MASK64 + 1) % n
        while True:
            x = self.next_u64()
            if x <= limit:
                return a + x % n

    def chance(self, p: float) -> bool:
        return self.random() < p

    def choice(self, seq):
        if not seq:
            raise ValueError("choice from empty sequence")
        return seq[self.randint(0, len(seq) - 1)]

    def weighted_index(self, weights) -> int:
        total = 0.0
        for w in weights:
            if w < 0 or w != w:
                raise ValueError("weights must be non-negative numbers")
            total += w
        if total <= 0:
            return self.randint(0, len(weights) - 1)
        r = self.random() * total
        acc = 0.0
        for i, w in enumerate(weights):
            acc += w
            if r < acc:
                return i
        return len(weights) - 1

    def gauss(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        u1 = max(self.random(), 1e-300)
        u2 = self.random()
        return mu + sigma * math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)

    def lognormal_median(self, median: float, sigma_log: float) -> float:
        return median * math.exp(self.gauss(0.0, sigma_log))

    def exponential(self, rate: float) -> float:
        return -math.log(1.0 - self.random()) / rate

    def poisson(self, lam: float) -> int:
        if lam <= 0:
            return 0
        if lam > 30:
            return max(0, int(round(self.gauss(lam, math.sqrt(lam)))))
        limit, k, p = math.exp(-lam), 0, 1.0
        while True:
            p *= self.random()
            if p <= limit:
                return k
            k += 1

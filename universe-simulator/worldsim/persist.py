"""Save format, validation, migration and state hashing (rules SAVE-FORMAT-01,
SAVE-VALIDATE-01, SAVE-MIGRATE-01).

Format: gzip-compressed canonical JSON with an envelope
  {"format": "worldsim-save", "schema_version": N, "sha256": <payload digest>, "payload": {...}}

* Writes are atomic: temp file in the same directory, fsync, rename. The
  previous file is kept as ``<name>.bak``. A crash mid-write leaves the old
  save intact (tested in tests/test_persist_time_security.py).
* Loads are bounded (compressed and decompressed size limits), checksummed and
  structurally validated before any World object is built. A malformed or
  hostile file raises SaveError and changes nothing on disk.
* Older schema versions are migrated by registered, tested functions. Newer
  versions are refused rather than guessed.
* No pickle, no eval, no code paths that execute content from a save.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import tempfile

from .events import canonical

FORMAT = "worldsim-save"
CURRENT_SCHEMA = 2
MAX_COMPRESSED = 256 * 1024 * 1024
MAX_DECOMPRESSED = 1024 * 1024 * 1024


class SaveError(ValueError):
    pass


def payload_digest(payload: dict) -> str:
    return hashlib.sha256(canonical(payload).encode()).hexdigest()


def state_hash(world) -> str:
    return payload_digest(world.to_dict())


PORTABLE_DIGITS = 10


def _rounded(x):
    if isinstance(x, float):
        return float(f"{x:.{PORTABLE_DIGITS}g}")
    if isinstance(x, dict):
        return {k: _rounded(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_rounded(v) for v in x]
    return x


def portable_hash(world) -> str:
    """State hash with every float rounded to 10 significant digits (rule SIM-RNG-01).

    The platforms' maths libraries differ in the last bit of exp, sin, pow and others (measured with
    tools/determinism_probe.py on Windows and Linux), so the exact state_hash is only reproducible on one
    platform. Rounding removes last-bit noise, so two machines that simulated the same history agree on this
    hash unless a value happens to sit on a rounding boundary (possible, rare). Any real change in the world,
    including any different event, still changes it."""
    return payload_digest(_rounded(world.to_dict()))


def section_hashes(world) -> dict:
    d = world.to_dict()
    out = {}
    for k in ("people", "sched", "streams", "env", "convs", "expectations", "objects", "households", "orders"):
        out[k] = payload_digest(d[k])
    out["log_chain"] = d["log"]["chain"]
    out["events"] = d["log"].get("base", 0) + len(d["log"]["events"])
    out["t"] = d["t"]
    return out


def save(world_dict: dict, path: str) -> str:
    payload = world_dict
    env = {"format": FORMAT, "schema_version": CURRENT_SCHEMA, "sha256": payload_digest(payload), "payload": payload}
    data = gzip.compress(canonical(env).encode(), compresslevel=6, mtime=0)
    d = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=d)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(path):
            os.replace(path, path + ".bak")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return env["sha256"]


def _bounded_gunzip(raw: bytes) -> bytes:
    out = bytearray()
    try:
        with gzip.GzipFile(fileobj=__import__("io").BytesIO(raw)) as g:
            while True:
                chunk = g.read(1 << 20)
                if not chunk:
                    break
                out += chunk
                if len(out) > MAX_DECOMPRESSED:
                    raise SaveError("save decompresses beyond the size limit")
    except (OSError, EOFError) as e:
        raise SaveError(f"not a valid gzip save: {e}") from None
    return bytes(out)


REQUIRED = {"schema_version": int, "seed": int, "cfg": dict, "t": int, "star": dict, "places": dict, "edges": dict,
            "env": dict, "log": dict, "sched": dict, "streams": dict, "people": dict, "objects": dict,
            "figures": dict, "expectations": list, "convs": dict, "greeted": dict, "lamps": dict,
            "households": dict, "counters": dict, "orders": dict, "sign": dict, "manifest": dict}


def validate_payload(p: dict) -> None:
    if not isinstance(p, dict):
        raise SaveError("payload must be an object")
    for k, typ in REQUIRED.items():
        if k not in p:
            raise SaveError(f"missing field: {k}")
        if not isinstance(p[k], typ) or (typ is int and isinstance(p[k], bool)):
            raise SaveError(f"field {k} has the wrong type")
    if p["t"] < 0:
        raise SaveError("negative time")
    q = p["sched"].get("queue")
    if not isinstance(q, list):
        raise SaveError("scheduler queue missing")
    allowed_kinds = {"env_day", "body", "glance", "decide", "act_end", "arrive", "conv_turn",
                     "gathering_start", "gathering_turn", "gathering_end"}
    for e in q:
        if not (isinstance(e, list) and len(e) == 5 and isinstance(e[0], int) and isinstance(e[1], int)
                and isinstance(e[2], int) and e[3] in allowed_kinds and isinstance(e[4], dict)):
            raise SaveError("malformed scheduled event")
        if e[0] < p["t"] - 1:
            raise SaveError("scheduled event lies in the past")
    for k, person in p["people"].items():
        if not k.isdigit() or not isinstance(person, dict):
            raise SaveError("malformed person record")
        for f in ("body", "mind", "place", "household", "name"):
            if f not in person:
                raise SaveError(f"person {k} lacks {f}")
        if person["place"] not in p["places"]:
            raise SaveError(f"person {k} is at an unknown place")
    for name, st in p["streams"].items():
        if not isinstance(st, int) or st < 0 or st >= 1 << 64:
            raise SaveError(f"bad random stream state {name}")
    lg = p["log"]
    if not isinstance(lg.get("events"), list) or not isinstance(lg.get("chain"), str):
        raise SaveError("malformed event log")
    if not isinstance(lg.get("base", 0), int) or isinstance(lg.get("base", 0), bool) or lg.get("base", 0) < 0:
        raise SaveError("malformed event log base")
    cb = lg.get("chain_base", "0" * 64)
    if not isinstance(cb, str) or len(cb) != 64 or any(ch not in "0123456789abcdef" for ch in cb):
        raise SaveError("malformed event log chain base")
    kc = lg.get("kind_counts", {})
    if not isinstance(kc, dict) or not all(isinstance(k, str) and isinstance(v, int) and v >= 0 for k, v in kc.items()):
        raise SaveError("malformed event counts")


# --- migrations: from_version -> function(payload) -> payload -----------------------
def _migrate_0_to_1(p: dict) -> dict:
    """Schema 0 (pre-release test format) lacked workshop_blanks and orders."""
    p = dict(p)
    p.setdefault("workshop_blanks", 3)
    p.setdefault("orders", {})
    p["schema_version"] = 1
    return p


def _migrate_1_to_2(p: dict) -> dict:
    """Schema 1 kept the whole event log in every save; schema 2 keeps a recent window with the
    chain value before it (base, chain_base) and a count of every event kind. A schema-1 log is a
    window that starts at event 0."""
    p = dict(p)
    lg = dict(p["log"])
    lg.setdefault("base", 0)
    lg.setdefault("chain_base", "0" * 64)
    if "kind_counts" not in lg:
        kc = {}
        for ev in lg.get("events", []):
            kc[ev["kind"]] = kc.get(ev["kind"], 0) + 1
        lg["kind_counts"] = kc
    p["log"] = lg
    p["schema_version"] = 2
    return p


MIGRATIONS = {0: _migrate_0_to_1, 1: _migrate_1_to_2}


def migrate(p: dict, from_version: int) -> dict:
    v = from_version
    while v < CURRENT_SCHEMA:
        if v not in MIGRATIONS:
            raise SaveError(f"no migration from schema {v}")
        p = MIGRATIONS[v](p)
        v += 1
    return p


def load_payload(path: str) -> dict:
    size = os.path.getsize(path)
    if size > MAX_COMPRESSED:
        raise SaveError("save file too large")
    with open(path, "rb") as f:
        raw = f.read(MAX_COMPRESSED + 1)
    try:
        env = json.loads(_bounded_gunzip(raw))
    except json.JSONDecodeError as e:
        raise SaveError(f"save is not valid JSON: {e.msg}") from None
    except (RecursionError, UnicodeDecodeError, ValueError) as e:
        raise SaveError(f"save could not be parsed safely: {type(e).__name__}") from None
    if not isinstance(env, dict) or env.get("format") != FORMAT:
        raise SaveError("not a worldsim save")
    ver = env.get("schema_version")
    if not isinstance(ver, int) or isinstance(ver, bool):
        raise SaveError("missing schema version")
    if ver > CURRENT_SCHEMA:
        raise SaveError(f"save schema {ver} is newer than this program ({CURRENT_SCHEMA}); refusing to guess")
    payload = env.get("payload")
    if payload_digest(payload) != env.get("sha256"):
        raise SaveError("checksum mismatch: the save is damaged or was edited")
    if ver < CURRENT_SCHEMA:
        payload = migrate(payload, ver)
    validate_payload(payload)
    return payload


def load_world(path: str):
    from .world.world import World
    payload = load_payload(path)
    try:
        return World.from_dict(payload)
    except (KeyError, TypeError, ValueError) as e:
        raise SaveError(f"save content is inconsistent: {e}") from None

# Architecture

## Processes

```
browser ──HTTP 127.0.0.1──► server.py (observer process: static files, token check, CSP)
                               │  line-delimited JSON over pipes (fixed command set, 64 KiB limit)
                               ▼
                           engine_main.py  (sandboxed: unshare --net, setpriv uid 65534, prlimit, audit guard)
                               └─ engine.py ─ World (world/world.py) + EventLog + Scheduler + keyframes
```

The world never sees the server, the browser, the playback speed or the host clock. The engine advances simulated minutes when the observer asks. Speed is only how many simulated minutes the observer asks for per wall-second (TIME-PLAYBACK-01).

## Time and scales

| Scale | Step | Where |
|---|---|---|
| Origins region | Fixed 1 Myr step (`dt_myr`) | `astro/region.py`, `astro/stars.py`, `astro/climate.py` |
| Settlement planet's orbit | Kepler's equation solved for the requested simulated time | `astro/orbits.py` via `astro/sky.py` |
| Sky light | Computed for the simulated minute when queried, per place | `astro/sky.py` |
| Inhabitants | Discrete events in integer simulated minutes; activities have durations | `world/world.py`, `scheduler` in `clock.py` |
| Perception | Instantaneous at events (glances, greetings, arrivals) | `world/vision.py`, `world/hearing.py` |

By default inhabited mode uses a Sun-like star and an Earth-like orbit. With `--from-origins MYR` (rule ORIG-BRIDGE-01, `astro/bridge.py`) it first runs an origins region for MYR million years. It picks one rocky planet that has liquid water, lies within the climate model's calibration range and orbits a living star (deterministically, from `--seed`), and takes that star's mass and age and that planet's semi-major axis and eccentricity. Luminosity, the length of the year (Kepler, with GM = IAU nominal (GM)_sun × M), daily insolation and the rain season then follow that system. The manifest's `mode` and `config.origins` record where it came from.

* Obliquity, latitude, day length, the settlement map and its people are still seeded.
* In `run`, the origins step runs inside the sandboxed engine process; only two numbers are passed in.
* A saved run keeps its star. Asking for a different star under the same run name is refused.
* An existing run with no saved state (unclean stop) is refused instead of being replaced.

## Reproducibility

* **Randomness.** All randomness comes from counter-based SplitMix64 streams keyed by `(seed, purpose, entity, time)` with blake2b hashing (SIM-RNG-01). Draws do not depend on call order across subsystems, on `PYTHONHASHSEED`, or on how many steps the observer takes per request.
* **Ordering.** The event queue is ordered by `(time, priority, sequence)`, and dict iteration is always over sorted keys where order matters.
* **History.** The event log is hash-chained (SIM-LOG-01). Each event's data and causes are stored JSON-native, so a reload compares bit-for-bit. Only the last 14 simulated days of events stay in memory and in saves. Older events are folded into a chain value, so the chain still verifies over the full history, and a count of every event kind is kept. World rules read only that window, and a test shows worlds with different windows lead identical lives. The engine writes every event to `events.jsonl` (line n is event n), and the observatory reads older events from there.
* **State hash.** The state hash is sha256 of canonical JSON of the full world state. It is compared after 1×, accelerated and headless runs, after pause, after restore, and after replay (acceptance E).
* **Saves.** Saves are gzip canonical JSON with a sha256 checksum, schema version (now 2, with a migration from 1), migrations and atomic writes (SAVE-*).
* **Review.** Review rebuilds a separate world from the nearest keyframe and replays recorded inputs. The live world is never touched (REC-REVIEW-01).
* **Branches.** A branch copies a checkpoint, applies a declared intervention and records it in the branch manifest (REC-BRANCH-01). Ordinary runs have no interventions; controlled scenarios say so in their manifest and in every report.

## Information boundaries inside the world

Each person has four separate records (BODY-SEP-01): body state (model truth), what they feel, what others observe, and any diagnosis. Decisions read only that person's own beliefs, memories and feelings, never another mind or the model truth. Acceptance A checks this by confirming that Ana's perception does not leak into Bo's beliefs.

## Research links

Code carries rule IDs in docstrings ("Rules: X, Y"), and tests name the rules they check. `tools/check_links.py` verifies the links in both directions against `research/evidence.toml`, and fails on any orphan or unknown ID.

# Scope of the full simulation, and how complete it is

This checklist says what "the full simulation" means for this project, so that "how far along is it" has an answer
that anyone can check. It was written on 2026-12-11 before the work that followed it, from the project's brief: a
universe in which a planet forms and people live on it as real people do, by their own choices. It is one reasonable
reading of that brief, not the only one; another list would give another percentage.

**Scoring.** Every item has equal weight.
* **1**: in the code, affects the world, covered by tests.
* **0.5**: present but partial: simplified, illustrative, or only one case of something broader.
* **0**: absent.

The percentage is the sum of scores divided by the number of items. `python3 tools/scope_score.py` computes it from
this file. When an item's score changes, the row's evidence column says why, and the history at the end keeps the
earlier totals.

Scores are about presence, not truth: a score of 1 does not mean the model is right. Whether each part matches the
real world is in `research/evidence.toml` and `docs/COVERAGE.md`.

| ID | Area | Item | Score | Evidence |
|---|---|---|---|---|
| S01 | Cosmos and planet | Star formation and stellar evolution in a region | 1 | Origins mode; ASTRO-IMF-01, ASTRO-TMS-01, ASTRO-IFMR-01 |
| S02 | Cosmos and planet | Orbits and the year | 1 | Two-body orbit, calibrated |
| S03 | Cosmos and planet | Planet climate from starlight | 0.5 | 0-D and 1-D energy balance with Earth coefficients |
| S04 | Cosmos and planet | Atmosphere composition, greenhouse effect, carbon cycle | 0 | Deferred |
| S05 | Cosmos and planet | Geology, terrain formation, rivers | 0 | Map is seeded; globe terrain illustrative |
| S06 | Cosmos and planet | Moons, tides, many-body dynamics | 0 | Deferred (tidal locking of the planet only) |
| S07 | Cosmos and planet | Seasons and weather | 0.5 | Rain and temperature with design parameters |
| S08 | Cosmos and planet | Galaxy around the region | 0.5 | Illustrative only |
| S09 | Environment | Daylight, twilight and cloud | 1 | Sun position, sky model, checked at -6 and -12 degrees |
| S10 | Environment | Water sources | 0.5 | Well and river, design |
| S11 | Environment | Soil and crops | 0.5 | Design crop and granary model |
| S12 | Environment | Wild plants and animals, ecology | 0 | Deferred |
| S13 | Environment | Evolution of life | 0 | Deferred |
| S14 | Environment | Night sky: moonlight and starlight | 0.5 | ASTRO-MOON-01 (2026-12-11): moonlight by phase and position changes night vision; starlight a fixed floor; moon assumed |
| S15 | Bodies | Vision | 1 | Calibrated optics, identification by light and distance |
| S16 | Bodies | Hearing | 1 | Speech in noise, voice recognition |
| S17 | Bodies | Mobility and disability | 1 | Wheelchair, steps, slopes, cane, blindness |
| S18 | Bodies | Hunger and nutrition | 0.5 | Short-term effects only; no weight loss or long-term starvation |
| S19 | Bodies | Thirst and hydration | 0.5 | Simplified |
| S20 | Bodies | Sleep and fatigue | 1 | Implemented and tested |
| S21 | Bodies | Infectious illness | 1 | Incubation, symptoms, recovery, transmission |
| S22 | Bodies | Chronic conditions | 0.5 | One condition (knee osteoarthritis) |
| S23 | Bodies | Ageing over years | 0.5 | Age advances and changes the eyes; nothing else ages |
| S24 | Bodies | Pregnancy, birth, childhood development | 0 | Absent |
| S25 | Bodies | Death and mortality | 0 | Absent: nobody can die |
| S26 | Bodies | Heat and cold | 0.5 | BODY-THERM-01 (2026-12-11): felt cold and heat change outdoor choices and mood; no body temperature, clothing, fire or harm |
| S27 | Minds | Perception becoming belief | 1 | Percepts, identification, versioned beliefs |
| S28 | Minds | Episodic memory and forgetting | 1 | MIND-BELIEF-02, SOC-NAME-02 |
| S29 | Minds | Decisions with recorded reasons | 1 | Every choice records options and terms |
| S30 | Minds | Emotions and moods | 1 | MIND-MOOD-01 (2026-12-11): mood and loneliness, moved by events and the body, changing choices; one dimension each |
| S31 | Minds | Skills and learning | 1 | SKILL-LEARN-01, practice |
| S32 | Minds | Preferences learned from experience | 1 | Liking for work, habits |
| S33 | Minds | Personality changing over a life | 0 | Traits fixed |
| S34 | Society | Recognition, greetings, relationships | 1 | MIND-REL-01, SOC-BLIND-01 |
| S35 | Society | Trust, promises, gratitude, grievances | 1 | Implemented and tested |
| S36 | Society | Names | 1 | SOC-NAME-01, SOC-NAME-02 |
| S37 | Society | Sharing and gifts | 1 | SOC-SHARE-01, SOC-GIFT-01 |
| S38 | Society | Free choice of work, specialisation | 1 | SOC-WORK-01 |
| S39 | Society | Information spreading by talk | 0.5 | Some topics passed on; no general gossip |
| S40 | Society | Language: words learned or invented | 0 | Everyone shares one language |
| S41 | Society | Courtship, partners, new households | 0 | Households fixed |
| S42 | Society | Conflict and its resolution | 0.5 | Grievances raised and answered; no escalation or mediation |
| S43 | Society | Asking for things, exchange, value | 0.5 | SOC-ASK-01 (2026-12-11): pots keep food, people ask potters, requests raise pottery; no prices, debts or trade |
| S44 | Society | Norms, customs, institutions | 0 | The gathering is seeded; nothing arises |
| S45 | Society | Technology and invention | 0 | Lens making is taught, never invented |
| S46 | Society | Building and changing places | 0 | Places fixed (one door can be levelled) |
| S47 | Society | Population change: births, deaths, arrivals | 0 | Ten people always |
| S48 | Infrastructure | Save, replay, branch | 1 | Implemented and tested |
| S49 | Infrastructure | Observatory, living map, 3D universe | 1 | Implemented |
| S50 | Infrastructure | Research register with two-way links and checks | 1 | `research/evidence.toml`, verify |
| S51 | Infrastructure | Isolation and resource limits | 1 | Acceptance H |
| S52 | Infrastructure | Install and launcher | 1 | One-command install, launcher |
| S53 | Infrastructure | Long-run evidence (registered runs) | 1 | `docs/runs/LONG_REPORT.md` |

## History

| Date | Score | Percent | Change |
|---|---|---|---|
| 2026-12-11 | 30 / 53 | 56.6 % | First scoring, before any work toward it |
| 2026-12-11 | 30.5 / 53 | 57.5 % | S30 moods: 0.5 → 1 |
| 2026-12-11 | 31 / 53 | 58.5 % | S26 heat and cold: 0 → 0.5 |
| 2026-12-11 | 31.5 / 53 | 59.4 % | S43 asking for things: 0 → 0.5 |
| 2026-12-11 | 32 / 53 | 60.4 % | S14 night sky: 0 → 0.5 |

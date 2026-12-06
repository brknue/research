# Status (2026-12-06)

This is the first release. Section 14 of the brief has ten items; each is listed below with what was actually checked. Feature-level detail is in `docs/COVERAGE.md`.

## First-release items

| # | Item | State | Evidence |
|---|---|---|---|
| 1 | Verified research index with research↔code links | done | 62 entries, 43 sources. 37 DOIs checked against Crossref and 6 sources have no DOI. The bidirectional link check reports 0 problems. A mutation test (fake rule, removed docstring ID) was caught by the checker. See `research/INDEX.md`. |
| 2 | One calibrated astrophysical process | done | Two-body orbital period vs the measured sidereal year: error 7e-8, tolerance 1e-6 (`tools/reference_case.py`, acceptance F). Earth T_eq is 254.6 K vs 255 K. |
| 3 | Seeded settlement with terrain, light, daily time, a resource cycle and travel | done | Riverbend: graph with steps and slopes, sky light per minute, water and crops cycle, routed travel. |
| 4 | Several inhabitants with bodies, memory, relationships, needs and knowledge | done | 10 people. Body, felt state, observations by others and diagnosis are kept separate. |
| 5 | Near and distance vision, corrective aid, identification affected by light and distance | done | Acceptance A, 15/15 checks. |
| 6 | Second disability interacting with the environment (mobility aid, two routes) | done | Acceptance B, 8/8 checks. |
| 7 | Illness with a course and a measurable effect on an activity | done | Acceptance C, 6/6 checks. Cai's work blocks in the illness window: 3 (ill) vs 10 (control). Rest: 60 vs 30. |
| 8 | Different information leads to different memories | done | Acceptance D, 7/7 checks. |
| 9 | Observatory, offline runtime, save/restore, deterministic replay, speed independence | done | Acceptance E 6/6 (including 3 real minutes at 1×) and H 12/12. Playwright UI check: 11 views, no console errors. |
| 10 | Setup, run and verify commands, with tested versions, hardware and measured performance | done | README.md; numbers below. |

All eight acceptance demonstrations pass: **60/60 checks** in `docs/acceptance/REPORT.md`, in full mode.

## Measured performance

Measured on 4 Xeon cores at 2.30 GHz with Python 3.13.18:

* **Headless, seed 1, 7 days:** 6.2–6.7 s, 13,833 events, peak RSS 94 MB. The state hash was identical in all three runs.
* **Steady state (weeks 2–4):** 15–16 s per week, about 40,000× real time. 30 days take 57 s.
* **History:** about 10.5 MB per steady-state week as JSON lines, or 0.74 MB gzipped.
* **Origins mode** (after the mass-luminosity correction): 300 Myr in 2.1 s and 1,000 Myr in 11.6 s. The mass budget error stayed at or below 4.3e-15.

## Found and fixed this session by the checks

* **G: resentment reached its 1.0 ceiling within 14 days in several ordinary runs.**
  * Cause: a feedback loop with no decay. Resentment raises the prior that a missed greeting was a snub, which adds more resentment, and it also makes people wait instead of greeting.
  * Fix (both are labelled design choices): resentment relaxes daily with τ = 21 days, and increments shrink near the ceiling.
  * Effect: maximum final resentment is now 0.49–0.68 across the 5 pre-registered seeds, down from 0.72–1.0. Missed greetings and grievances still occur.
* **G: affection between Eli and Juno reached exactly 1.0 in every seed,** through about 80 small increments. Positive affection increments now saturate in the same way.
* **C: the check that help was offered failed after the fix above.**
  * Cause: Cai told Gus 6 times that he was unwell, but his household held 13–18 L of water each time, above the 10 L need threshold, so no offer was considered.
  * Whether anyone helps is the inhabitants' choice and depends on need, so this is now *reported*, not required.
  * Also fixed: a hard-coded `True` check ("branch shares checkpoint"). It now reloads the checkpoint, applies the declared intervention, and compares the state hash with the branch start. A wrong intervention makes it fail, which was verified.
* **Earlier fixes:**
  * save checksum instability (int dict keys);
  * a decompression bomb raising RecursionError;
  * repeated help offers;
  * promise trust stored as a count pair;
  * decision records lost to the per-person cap (now kept in the event log).

## Origins connected to the inhabited world (2026-12-06)

* `--from-origins MYR` (on `headless` and `run`) takes the settlement's star and orbit from an origins run (rule ORIG-BRIDGE-01, `worldsim/astro/bridge.py`).
  * **Planets offered:** only rocky planets with liquid water, inside the climate model's calibration range, around a living star. Seed 1 at 300 Myr offers 7, with years of 64–419 days around 0.60–1.14 M☉ stars. One is picked deterministically by `--seed`.
  * **What carries across:** star mass and age, semi-major axis and eccentricity. Luminosity then follows the stellar model, and the year is Kepler's period with GM = IAU nominal (GM)☉ × M. The GM value was read from Prša et al. 2016 and is pinned in `value_checks.json`.
* **Rain season:** it now follows the planet's own orbital year instead of a 365-day calendar. A mutation back to 365 days was caught by `test_bridge.py`.
  * For the default Earth-like system the year is 365.26 days instead of 365, which shifts the daily rain probability by under 0.001 in the first years. No rain draw flipped in any run tested: the seed-1 7-day hash (`d42cf728…`) and all five G hashes are unchanged, and acceptance A–H passes 60/60 (2026-12-06).
* **Run safety:**
  * A saved run keeps its star, and a request for a different star under the same run name is refused.
  * An existing run with no saved state is now refused instead of silently replaced. This was found while testing the bridge: a run stopped without a clean shutdown used to be rebuilt from scratch over its own files.
  * If the engine's input closes, it now writes an autosave.
  * Origins time is capped at 5,000 Myr.
* **Not carried across:** obliquity, latitude, day length, terrain, people and culture. Close-in planets of K dwarfs would plausibly be tidally locked; this is not modelled. Inhabitants' ages still count Earth years of 365 days, as biological time.

## Partial or simplified

* **Source values checked so far (8 sources).** Kroupa 2001, Eker 2015, Kalirai 2008, Krumholz & Tan 2007, Prša 2016, CODATA 2018 (NIST), Lessler 2009 and ADA 2010 §405.2 were read, and their values compared with the code. Each is recorded with a quote and location in `research/value_checks.json` and pinned by `tests/test_source_values.py`; a mutation of a recorded value was caught.
  * One real error was found. The mass-luminosity relation was a textbook approximation that differed from Eker et al. 2015 by up to 0.40 dex: 2.5× too bright at 0.4 M☉ and 0.43× at 7 M☉, well beyond the fit's 0.13 dex scatter. It now uses Eker's Table 4 quadratic, anchored so the Sun stays at 1 L☉.
  * The MLR change left the inhabited world unchanged (seed-1 hash `32d39b16…` before and after; the later vision recalibration changed it to `d42cf728…`). In origins mode at 300 Myr there are 7 liquid-water planets instead of 2.
  * The lifetime bridge to the massive-star table now starts at 5 M☉, so lifetimes stay monotonic.
* **Not reachable:** Kopp & Lean 2011, Borbély 2016 and Watson & Yellott 2012 refuse automated access (HTTP 403), and Schaller 1992, Gough 1981, Hofstetter 1947, Moon & Spencer, Kasten & Young, Meinel, Kasten & Czeplak, Shlaer, Blackwell, Smith 1991 and ANSI S3.5 have no known open full text on a reachable host. Their values remain unchecked.
* **Open citation question:** the Moon & Spencer DOI in the register points to a 1945 paper on non-uniform surrounds. Whether that paper contains the pupil formula is unverified.
* **Vision recalibrated against open data (2026-12-04).** Three of the values that decide who recognises whom were tested against open-access measurements, and all three were wrong:
  * **Blur:** K_BLUR 0.2 → 0.147. With 0.2, acuity fell by 1.90 arcmin per dioptre of myopia; Kleinstein et al. 2021 (2,212 children) measured 1.25–1.67. The chart luminance is not stated, so 100 cd/m² was assumed.
  * **Pupil:** Moon & Spencer's constants gave pupils 23% too small at 2.5 cd/m² (4.43 vs 5.76 mm, Guillon et al. 2016, 304 adults). The constants were refitted; residuals are under 0.01 mm.
  * **Accommodation:** Hofstetter's push-up formula overstates the eye's optical range (Anderson & Stuebing 2014). It was replaced by the objective sigmoid of Anderson et al. 2008: 1.7 D at age 45 instead of 5.0.
  * **Effect:** acceptance A–H still pass (60/60). One A check had encoded an artefact of the old model ("light alone does not rescue identification", p = 0.01). With the evidence-based values the uncorrected midday probability is 0.26, so the check now tests that glasses still matter (0.99 vs 0.26). In G, interpreted missed greetings rose to 23–36 per run (from 12–32), and maximum final resentment is 0.66–0.80.
  * **Limitation:** presbyopia now follows the data, but no daily task yet demands fine near detail from older inhabitants. Ivo's carpentry detail of 0.8 mm is coarse enough that he works at 0.76–0.99 quality, so `near_work_difficult` did not occur in G.
* Twilight illuminance is an order-of-magnitude table, and the ANSI S3.5 standard was not accessed.
* Utility weights, relationship dynamics, transmission constants and weather are design choices. Decisions and speech acts have no register entries yet; this is recorded as a gap in `docs/COVERAGE.md`.
* Disability modelling uses published environment-participation research, but no participatory input from disabled people has been obtained. This is recorded as a gap and must not be presented as validated.
* Emergence evidence is small: 5 seeds × 14 days. In G, infections, help, lens-making, habit change and route surprises did not occur in any ordinary run. With an import rate of 1/90 per day, 70 run-days give about 0.78 expected imports, so zero infections has probability about 0.46 and is unsurprising, but the model has not shown these behaviours unprompted.
* Week-1 activity is lighter than later weeks (13.8k vs 21–24k events), which reflects the seeded start rather than an equilibrium.

## Unknowns

* Whether the relationship dynamics are plausible over months. Only 14-day runs were inspected after the fix.
* How the sandbox behaves on hosts without root or user namespaces. Only the in-process guard was observed there, in a unit test.

## Most important unfinished milestone

**Ground the remaining vision values: low-light acuity and twilight light** (in progress). Blur, pupil and accommodation are now calibrated against open data. Still unchecked:
* the low-luminance acuity rule (+0.3 logMAR per decade below 10 cd/m²);
* the twilight illuminance table, now only *partly* checked: it lies above the zenith-sky lower bound from Patat et al. 2006 (arXiv), and its decline rate is within 20% of the measured one. Horizontal illuminance data is still needed for an upper bound;
* the contrast threshold;
* the hearing levels.

Together these decide dusk recognition. Candidate open papers on PMC were found (for example PMC11037493, scotopic and photopic acuity; PMC7545082, mesopic resolution). PMC started serving a CAPTCHA after repeated fetches, so they were not read; they can be read from a normal browser or a later session. Transmission and social weights are design values and should either gain sources or stay explicitly marked.

After that:

1. Longer ordinary runs (months, more seeds) with pre-registered outcome measures.
2. Culture and technology: lens-making as a learned and taught skill.
3. Obtain participatory review of the disability scenarios.
4. Carry more across from origins: obliquity, rotation and tidal locking, and planet mass in surface gravity.

## Resume notes

* **Branch:** `universe-simulator` of `brknue/research`; everything is under `universe-simulator/`.
* **Check everything:**
  * `python3 -m worldsim verify` takes about 5 s.
  * `python3 -m worldsim acceptance --quick` is the short version (it overwrites the reports in `docs/acceptance/`).
  * `python3 -m worldsim acceptance` takes about 6 min.
* **G's pre-registration:** `docs/acceptance/G_preregistered_seeds.json` fixes the seeds. Add new seeds there *before* running them.
* **When adding code that implements a rule:** put the rule ID in the docstring, add the test path to the entry's `tests`, run `tools/check_links.py`, then regenerate `research/INDEX.md` with `tools/research_index.py`.

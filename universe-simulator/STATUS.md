# Status (2026-12-04)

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
* **Origins mode:** 300 Myr in 1.3 s and 1,000 Myr in 10.2 s. The mass budget error stayed at or below 3.5e-15.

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

## Partial or simplified

* Most numeric parameters have not been compared with the text of their sources (`value_check = "not yet"`). DOIs and titles were checked.
* Vision blur scaling (K_BLUR) is not fitted. Compared with Smith 1991, the model may be optimistic about recognition at distance.
* Twilight illuminance is an order-of-magnitude table, and the ANSI S3.5 standard was not accessed.
* Utility weights, relationship dynamics, transmission constants and weather are design choices. Decisions and speech acts have no register entries yet; this is recorded as a gap in `docs/COVERAGE.md`.
* Disability modelling uses published environment-participation research, but no participatory input from disabled people has been obtained. This is recorded as a gap and must not be presented as validated.
* Emergence evidence is small: 5 seeds × 14 days. In G, infections, help, lens-making, habit change and route surprises did not occur in any ordinary run. With an import rate of 1/90 per day, 70 run-days give about 0.78 expected imports, so zero infections has probability about 0.46 and is unsurprising, but the model has not shown these behaviours unprompted.
* Week-1 activity is lighter than later weeks (13.8k vs 21–24k events), which reflects the seeded start rather than an equilibrium.

## Unknowns

* Whether the relationship dynamics are plausible over months. Only 14-day runs were inspected after the fix.
* How the sandbox behaves on hosts without root or user namespaces. Only the in-process guard was observed there, in a unit test.

## Most important unfinished milestone

**Ground the parameters that decide outcomes.** Compare each `value_check = "not yet"` parameter with its source text. Start with the vision constants (K_BLUR, the twilight table) and the illness and transmission constants, because they decide who recognises whom and who falls ill. Record each comparison with page or table references, and replace design weights in the social model with sourced ones where literature exists, or mark them explicitly.

After that:

1. Connect origins mode to inhabited mode: choose the settlement's star and planet from an origins run instead of fixing them.
2. Longer ordinary runs (months, more seeds) with pre-registered outcome measures.
3. Culture and technology: lens-making as a learned and taught skill.
4. Obtain participatory review of the disability scenarios.

## Resume notes

* **Branch:** `universe-simulator` of `brknue/research`; everything is under `universe-simulator/`.
* **Check everything:**
  * `python3 -m worldsim verify` takes about 5 s.
  * `python3 -m worldsim acceptance --quick` is the short version (it overwrites the reports in `docs/acceptance/`).
  * `python3 -m worldsim acceptance` takes about 6 min.
* **G's pre-registration:** `docs/acceptance/G_preregistered_seeds.json` fixes the seeds. Add new seeds there *before* running them.
* **When adding code that implements a rule:** put the rule ID in the docstring, add the test path to the entry's `tests`, run `tools/check_links.py`, then regenerate `research/INDEX.md` with `tools/research_index.py`.

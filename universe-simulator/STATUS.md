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
| 9 | Observatory, offline runtime, save/restore, deterministic replay, speed independence | done | Acceptance E 6/6 (including 3 real minutes at 1×) and H 12/12. Browser check `tools/ui_check.js`: 27/27, including the living map and the 3D universe (2026-12-06). |
| 10 | Setup, run and verify commands, with tested versions, hardware and measured performance | done | README.md; numbers below. |

All eight acceptance demonstrations pass: **60/60 checks** in `docs/acceptance/REPORT.md`, in full mode.

## Measured performance

Measured on 4 Xeon cores at 2.30 GHz with Python 3.13.18:

* **Headless, seed 1, 7 days:** 5.5–5.9 s, 13,894 events, peak RSS 94 MB. The state hash was identical in all three runs (`90508f55…`; `748559f8…` since the hunger and thirst rules; `0c7054cf…`, 12,914 events, since the apprenticeship and seating changes of 2026-12-07).
* **One simulated year, seed 1:** 297 s, with process memory flat at about 206 MB after day 150 (`docs/runs/memory_one_year_seed1.txt`). Earlier, with the whole history in memory, weeks 2–4 took 15–16 s each.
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

## Second Windows report: Ctrl+C, blocked pull, cross-platform hash (2026-12-06)

The user ran everything on Windows 11 with Python 3.14, at commit `2ec1e1e`.

* **Passed on Windows:** all 72 tests, the reference case, the research links, and acceptance A–G. H passed 11 of 12: the OS isolation layers are Linux-only, as documented.
* **Ctrl+C lost the run.**
  * Cause: Ctrl+C reaches every process in the terminal, the engine included. The engine died before saving, and the next start refused the run as "not shut down cleanly".
  * Reproduced on Linux by sending SIGINT to the process group; it was not Windows-specific.
  * Fixed: the engine now ignores SIGINT, and the server's shutdown saves the run. If an interrupt still arrives, the engine saves before exiting. Checked on Linux: the run is saved without the fix → not saved; with it → saved. Not yet re-checked on Windows.
* **A run that stopped without saving** now resumes from its newest keyframe that verifies. The world is deterministic, so this loses nothing. The test kills a run and resumes it, including with a damaged newest keyframe; the history and state hash match a run that never stopped. A run with no usable keyframe is still refused, never replaced.
* **`git pull` was blocked** because running acceptance rewrites the committed reports. Acceptance and long runs now write to `data/reports/` by default; `--publish` / `--out docs/...` write the committed record.
* **Cross-platform determinism: same events, different float bits (measured 2026-12-06).**
  * Seed 1 for 7 days on Windows (Python 3.14.3) and Linux (Python 3.13.18): the event count and the event hash chain are **identical at all 28 checkpoints** (every 6 simulated hours). Every event, with all its data, happened the same way on both machines.
  * The exact state hash still differs. The probe shows why: 12 of 15 maths functions (exp, sin, cos, pow, erf and others) give different last bits on the two platforms. The differences stay in stored floating-point values (people's bodies and the weather state) and never changed a decision in those 7 days. At day 7 the people are bit-identical again; only the weather state's floats differ.
  * New: a **portable hash** (`portable_hash`, floats rounded to 10 significant digits). Headless runs and the probe print it next to the exact hash. Two machines that simulated the same history should agree on it, unless a value happens to sit on a rounding boundary (possible, rare). The Windows portable hash has not been measured yet.
  * Not established: whether events stay identical over long runs. A last-bit difference could eventually tip a threshold and make the histories diverge. Replay on one platform remains exact.
  * Evidence: `docs/runs/determinism_probe_windows.txt` and `docs/runs/determinism_probe_linux.txt`; `python tools/determinism_probe.py --compare <file>` now prints how many checkpoints have identical events.

## Launcher (2026-12-06)

* **What it is.** `Start-Simulator.bat` (Windows) or `start-simulator.sh` opens a launcher page in Firefox (TOOL-LAUNCH-01). Forms take the run name, seed, days, origins time and other values. Buttons run each command and show its output. **Start and open** starts the observatory and opens it in Firefox when ready; **Stop and save** saves the run.
* **How the observatory is stopped.** Sending Ctrl+C to another process is unreliable on Windows, so the server gained `--stop-on-stdin`: the line "stop" ends it the same way Ctrl+C does, with a save.
* **Safety.** The launcher runs only a fixed list of this project's commands, as argument lists built from validated values (no shell). Its API needs a per-session token, same origin, and its own Host name. The observatory now also refuses other Host names, which blocks DNS rebinding.
* **Checks:** 5 unit tests, including a real observatory started, reached and stopped with a saved state; four mutations caught. A browser check of the page passed: refused values with their reason, streamed output, start and stop.
* **Existing worlds (after a user report, 2026-12-07).** Asking for a star from origins under the name of an ordinary world was refused correctly but showed two tracebacks. The launcher now:
  * checks an existing run before starting, and explains why it cannot change that world's star, with a free name to use instead;
  * fills in a world's own seed and origins settings when you type its name;
  * lists your worlds and what each was made with.
  A refusal started by hand now prints one line instead of a traceback. Two tests cover this; two mutations were caught.
* **Limits:** tested on Linux only. The Windows Firefox lookup was tested with a stand-in file. Closing the console window, instead of Ctrl+C or Quit, ends the observatory without a save; the run then resumes from its newest keyframe.

## Free will in work, names and gifts (2026-12-07)

Asked for: people who find out each other's names, give each other things, and are not assigned anything. Three rules and one scenario. All weights are design values; none is calibrated, and the register says so.

* **Nobody is given a job (SOC-WORK-01).** Before, each person had a fixed role that decided their work. Now, when someone chooses to work, they make a second, recorded choice of craft:
  * the options are gardening, pottery, carpentry, lens grinding (only with the method learned), storytelling, music and trading;
  * each option's utility comes from their skill, how much they have come to like that craft, and what they believe is needed (an empty market, open lens orders, already holding plenty of their own goods);
  * liking moves after each session toward how it went (quality of the close work, company, skill), so preferences come from experience, not from a setting;
  * pottery and carpentry now make pots and wooden bowls, owned by their maker;
  * the "role" shown for a person is only a label for what they have done most lately. Others learn it by seeing them at work, so in the newcomers scenario nobody knows at first who grinds lenses.
  * Gap: no source was found or read on how people choose or come to like work.
* **Names are learned (SOC-NAME-01).** A person knows a name only by being told it, overhearing it, or (in the village) from having lived together.
  * Each spoken name passes through the hearing model. A name heard but not understood is kept as a near miss (one vowel changed) at low confidence.
  * People introduce themselves, ask names, and ask who someone nearby is; the answer is whatever the other believes, so a wrong name can spread.
  * Greetings use the name the greeter believes: the person addressed corrects a wrong one, and bystanders who understood and can see whom it was for learn it.
  * Calling out to an uncertain figure needs their name.
  * Decision records now describe others as the decider knows them ("a stranger in a light coat" until a name is learned).
* **Newcomers scenario (SCEN-NEW-01), `--scenario newcomers`.** The same ten people arrive as five families who have never met. Only family members know each other; there is no gathering custom and no sign. A stranger seen close by in a public place is a recorded choice: go up to them or keep to oneself; the other chooses whether to stop and talk.
* **Gifts (SOC-GIFT-01).** Someone holding more than one of a kind of thing may offer one to a person of another household. Offering rises with affection, gratitude and agreeableness; the recipient accepts or declines by a recorded choice; the giver later fetches it from home and carries it over. A received gift brings gratitude and some fondness, and gratitude makes giving back more likely. Directions follow Algoe (2012), Fehr & Gaechter (2000) and Gurven (2004), none read in full.
* **Checks:** 18 new tests (`test_free_work.py`, `test_names.py`, `test_gifts.py`). 43 deliberate mutations; 7 at first survived and the tests were strengthened until each was caught (work 13, names 16, gifts 13, accessibility demo 1).
* **Found and fixed by the checks:**
  * In the newcomers scenario people were still offered the gathering, which does not exist there; fixed, and a test now checks it.
  * Acceptance demo B ("the gathering option is offered only when she believes a route exists") failed. In its "not told" run, Bo noticed the levelled side door and told Dara that afternoon, so she rightly believed a route existed. The check now compares the option with what she believes, whoever told her, and gains a third run in which the door was never levelled; it catches offering the gathering without a route.
  * The first registered long runs reported a determinism failure. The cause was editing the code while they ran: the re-run process loaded newer code. Re-checked directly: equal. The runs were then repeated with the code frozen.
* **Village behaviour:** names do not change the riverbend scenario (seed 1's 3-week event sequence is identical apart from the name now recorded in greetings). Free work and gifts do change it, so the Linux determinism reference (`docs/runs/determinism_probe_linux.txt`) was regenerated; the maths fingerprint is unchanged. The Windows reference was made with the earlier code and needs a fresh run on Windows.
* **Registered 90-day runs** (8 seeds, code frozen; `docs/runs/LONG_REPORT.md`), before → after:
  * every registered measure gives no defect candidate, and the determinism rerun is equal;
  * maximum resentment in the last week: 0.54–0.61 → 0.44–0.73; runs with resentment rising over weeks 9–12: 1 → 4 of 8 (the registered rule does not flag this);
  * week 12 / week 4 activity: 0.86–1.05 → 0.75–1.00;
  * close work is now sometimes difficult (`near_work_difficult` in every run, never before): people other than the old craftsmen try pottery and carpentry, including Cai (68, cataract, presbyopic);
  * people mostly keep the crafts of their past, because skill weighs in the choice; those who make goods move partly to gardening once they hold enough, and giving goods away keeps them at their craft (seed 1, 60 days: Ana is still a potter with gifts, a gardener without);
  * no starvation, and the well never runs low.
* **Newcomers, seed 1, 90 days** (`docs/runs/newcomers_seed1_90d.txt`):
  * names known across families: 50 right of 56 believed by day 10, 76 of 77 by day 30, 77 of 77 (of 78 possible) by day 90; no wrong name is still believed at the end;
  * one-way fondness (affection ≥ 0.3) across families: none by day 20, 4 by day 30, 49 by day 90;
  * 114 approaches to strangers, 115 names learned, 6 corrections;
  * Bo, Cai, Dara, Eli, Fen and Hana stay with their past crafts; Ana, Gus, Ivo and Juno try everything.
  * **Finding: nobody became fond of Fen, who is blind** (affection toward him 0.00–0.03 from everyone outside his family). Investigated below.

## Knowing that someone is blind (2026-12-07)

The newcomers run above found that nobody outside his family became fond of Fen. Two causes, both found by measuring:
* In the village, his missed greetings were read as snubs (mean estimated snub probability 0.96; 3 grievances against him in 30 days), because people expected him to see them.
* Among newcomers, he could not start greetings by sight, and greetings to him were called across the square under the crowd noise (about 40–47 dB of speech against about 57 dB of noise): in 20 days of seed 1, 150 of 174 greetings to him went unheard, so they rarely led to talk (34 of about 2,700 conversations in 90 days).

**What changed (SOC-BLIND-01, design values, no source: gap recorded):**
* People who know Fen well know he is blind. A stranger learns it by seeing his long cane within 15 m.
* Someone believed blind is not expected to see anyone, so a greeting he does not start is not read as a snub. Waiting to be greeted by him is less attractive.
* A person greeting him walks up to 1 m beside him first and says their own name, so he knows who it is without knowing the voice, and learns the name.
* Any greeting noticed is answered unless the person resents the greeter (resentment ≥ 0.5); hearing it back warms the greeter slightly. This applies to everyone.

**Checks:** 4 new tests (`test_blindness_known.py`); 11 mutations, all caught (one, the cane-noticing hook, at first survived and gained a running-world test). Two older tests were too loose and failed after the change: the names test took "recognised Gis nearby" (a misheard "Gus") for a stranger decision; the shortage test needed three days instead of two for seed 1's hungry household to ask (it asks on day 1, 2 and 3 in seeds 3, 2 and 1). Both fixed.

**Results:**
* Village, 3 weeks of seed 1: no missed greeting from Fen read as a snub; no grievance against him.
* Newcomers, seed 1, 90 days (`docs/runs/newcomers_seed1_90d.txt`): Fen takes part in 479 conversations (before: 34; the others average about 620). Affection toward him from outside his family is 0.74–0.85 for Ana, Bo, Cai, Eli, Gus and Juno, 0.35 for Dara; Hana never met him. Cross-family pairs with affection ≥ 0.3: 72 by day 90 (before: 49). 77 of 78 possible names known, none wrong.
* Registered 90-day runs (8 seeds, code frozen; `docs/runs/LONG_REPORT.md`): no defect candidate; determinism rerun equal; max resentment in the last week 0.50–0.65; week 12 / week 4 activity 0.86–1.06. Linux determinism reference regenerated (the Windows one again needs a fresh Windows run).
* **A registered flag on the way, reported as it came out:** the first set of runs after the cane and returned-greeting changes (before the walk-up fix) flagged M2, resentment rising over weeks 9–12 in 5 of 8 runs (the rule flags more than half). Looking at the weekly series, the flag came from the 4-point slope of a noisy weekly maximum: over weeks 4–12 no run's slope reached 0.02 (largest 0.0096). The rule was not changed. In the final runs, 3 of 8 are rising and the rule does not flag; one run (seed 28) has a weeks 4–12 slope of 0.06, which is worth watching.

## How complete is it: a scope checklist (2026-12-11)

Asked to continue until the simulation is 60 % done. There was no written definition of "done", so `docs/SCOPE.md` now lists 53 items that make up the full simulation (cosmos, environment, bodies, minds, society, infrastructure), each scored 0, 0.5 or 1, with equal weights; `tools/scope_score.py` computes the total. It was written and committed before any work toward the target, at 30 / 53 = 56.6 %. It is one reasonable reading of the brief; another list would give another number. A score says a part is present, not that it is right.

## Moods and loneliness (2026-12-11)

MIND-MOOD-01, design values, no source (gap recorded):
* Mood rises when someone comes to feel warmer toward or more grateful to another person, falls with new resentment, and drifts over about a day toward a level set by how the body feels (illness, pain, weakness from hunger).
* Loneliness grows with time out of conversation, faster for extraverts, and eases in conversation and when a greeting is exchanged.
* Loneliness draws people to company (visiting, the market, greeting, talking, going up to strangers); a low mood draws them to rest and away from work. Each effect is a recorded term of the choice.
* The observatory's person view shows mood, loneliness and the last causes.

**Checks:** 5 new tests (`test_mood.py`); 18 mutations, all caught.

**Found by the checks:**
* Acceptance demo B failed: on the gathering evening Dara was chatting at the market through the whole 66-minute window, so she never chose an activity in it and the gathering was never among her options. The check now asks a copy of the world what she would choose at the gathering hour (and also requires her own choices in the window, if any, to agree). It still catches offering the gathering without a route (mutation).
* Making that copy showed that `World.from_dict(world.to_dict())` shares objects with the original, so acting in the copy changed the original run. Loading and branching in the engine read fresh data from disk and are not affected. Documented on `to_dict`; the check copies through JSON.

**Results** (registered 90-day runs, 8 seeds, code frozen; `docs/runs/LONG_REPORT.md`): no defect candidate; determinism equal. Max resentment in the last week 0.29–0.61. Activity in week 12 relative to week 4 is lower than before (0.67–0.99, before 0.86–1.06), within the registered rule. Glasses are now made in every run (before: one of 8). Newcomers, seed 1: 26 cross-family fondness pairs by day 20 (before 10), 74 by day 90; all 78 names known by day 80.

## Moonlight (2026-12-11)

ASTRO-MOON-01. Night was a fixed 0.001 lux of starlight. Now the planet has a moon like Earth's (an assumption; whether a planet from origins mode has a moon is not modelled):
* Its phase follows a 29.53-day synodic month; it moves on the ecliptic, lags the star by its elongation (so it rises about 50 minutes later each day), and a full moon stands opposite the star in the sky.
* Its brightness by phase follows the magnitude law of Krisciunas & Schaefer (1991). The DOI was checked on Crossref but the paper was not read; the formulas are as remembered and are marked unchecked in the register.
* Its light reaches the ground through the same atmosphere and clouds as sunlight, on top of starlight. A clear full moon high in the sky gives about 0.18 lux; a quarter moon about a tenth of that. This has not been compared with a measurement.
* In the square at midnight, 4 m apart, a friend is noticed with probability 0.99 by full moon and 0.06 by new moon.

**Checks:** 4 new tests (`test_moon.py`); 9 mutations, all caught (three at first survived, among them a check of the month that only compared the constant with itself; tests added). Acceptance demo F (twilight against measurements) still passes.

**Results** (registered 90-day runs, code frozen): no defect candidate; determinism equal; max resentment in the last week 0.37–0.68; week 12 / week 4 activity 0.71–1.26. Missed greetings read as possible snubs fell from 1,922 to 1,657 in total across the 8 runs (6 seeds fewer, 2 more). Newcomers, seed 1: all 78 cross-family pairs fond of each other (affection ≥ 0.3) by day 80.

## Scope after this session: 32 / 53 = 60.4 %

Moods (S30, 0.5 → 1), heat and cold (S26, 0 → 0.5), asking for things (S43, 0 → 0.5) and the night sky (S14, 0 → 0.5) took the checklist in `docs/SCOPE.md` from 30 to 32 of 53. Largest gaps: births, deaths and population change (S24, S25, S47), language (S40), courtship and new households (S41), norms and institutions (S44), invention (S45), building (S46), ecology and evolution (S12, S13), and the planet's atmosphere, geology and moons' tides (S04–S06).

## Pots keep food; people ask for things (2026-12-11)

SOC-ASK-01, design values, no source (gap recorded). Goods now have a use, and people ask for them:
* Food kept at home spoils at 2 % a day of what no pot protects; each intact pot a household holds protects 3,000 kcal.
* Members who see food spoil want a pot. They may ask someone of another household they believe is a potter (not more than once a week each, and not while a gift from them is promised).
* The person asked chooses, by a recorded choice, between giving their newest pot (more likely with affection, gratitude, agreeableness) and declining (more likely with resentment, or if their own household needs pots). A pot given is carried over like a gift.
* A potter with no pot to give remembers the request for two weeks; each (up to two) makes pottery more worth choosing.
* Among newcomers nobody asks: nobody yet thinks of anyone as the potter, and people do not ask around who has pots. Recorded as a limitation.

**Checks:** 4 new tests (`test_asking.py`); 15 mutations, all caught (one, the threshold for noticing spoilage, at first survived; a test was added). In 60 days of seed 1 village: 144 spoilage events, 11 requests (6 pots given, 5 declined).

**Results** (registered 90-day runs, code frozen): no defect candidate, nobody short of food (M3), determinism equal; max resentment in the last week 0.36–0.70; week 12 / week 4 activity 0.73–1.09. Newcomers, seed 1: 76 cross-family fondness pairs by day 90.

## Cold and heat (2026-12-11)

BODY-THERM-01, design values, no source (gap recorded):
* People feel cold or heat from the temperature where they are: the air temperature, 4 °C warmer indoors, 3 °C colder out of doors in rain, 2 °C warmer while exerting. Comfortable is 16–27 °C. Asleep indoors, under bedding, they feel neither.
* Cold or heat out of doors makes the market, outdoor crafts (gardening, storytelling, trading) and fetching water less attractive, and lowers the mood.
* The seeded climate cools through the 90 days (the daily mean falls from about 17 °C to about 12 °C in seed 1's first month), so in the runs cold is what matters; heat is rare.

**Checks:** 4 new tests (`test_thermal.py`); 12 mutations, all caught (one, exertion warming in the body tick, at first survived; a test was added).

**Results** (registered 90-day runs, code frozen): no defect candidate; determinism equal; max resentment in the last week 0.43–0.65; week 12 / week 4 activity 0.71–1.09. Newcomers, seed 1: 74 cross-family fondness pairs by day 90.

## Names can be forgotten (2026-12-07)

Before, a name was learned at one hearing and kept for ever. Now (SOC-NAME-02, design values; direction from McWeeny et al. 1987, not read in full):
* When someone needs a name (to greet, to call out, to tell someone who a person is), it comes to mind with probability exp(−days since last heard or recalled ÷ (3 × (1 + times rehearsed))). Hearing it again or recalling it counts as a rehearsal.
* Drawing a blank: the belief stays (it may come back), the greeting has no name in it, calling out is not an option, and for an hour the person may ask for the name again, at a small cost for the embarrassment.
* Names of people one has lived with, and of people one knows well (familiarity ≥ 0.6), do not fade.

**Checks:** 5 new tests (`test_name_forgetting.py`); 14 mutations, all caught (two at first survived: the rule that names from living together never fade, and that calling out needs a name that comes to mind; tests added for both).

**Results:**
* Village (riverbend): every name there is from living together, so nothing changes: the 8 registered 90-day runs have the same event counts and measures as before; the determinism probe's events and hash chain are identical at all 28 checkpoints (only the state hash differs, by the new field). Linux reference regenerated.
* Newcomers, seed 1, 90 days (`docs/runs/newcomers_seed1_90d.txt`): 137 blanks; a few lead to asking again (3 in the first 30 days). All 78 possible cross-family names known and right from day 40 on; 74 cross-family pairs with affection ≥ 0.3 by day 90.
* Gap: no source on how fast names are forgotten over days was consulted; the curve and its numbers are design.

## Sharing food in a shortage (2026-12-07)

* **Rule (SOC-SHARE-01).** A person whose household store is low, and who believes the market is empty or is going hungry, can ask someone of another household for food.
  * The asked person decides with a recorded choice. Sharing rises with affection, kinship, gratitude and agreeableness; declining rises with their own hunger and a small store of their own. Below 1,500 kcal they can only decline.
  * If they agree, they promise, fetch up to 30 % of their store (at most 2,000 kcal) from their own home, and carry it over. The food leaves one store when fetched and arrives when delivered.
  * The asker becomes grateful and records a kept promise. If the giver's store ran out first, nothing arrives and the promise is recorded as broken. Being turned down is remembered.
* **Source.** Gurven (2004) is used only for which terms enter the choice and their direction (kinship, reciprocity, need). Its full text was not read; every number is a design value.
* **Effect.**
  * With one household emptied and no harvest or market food for three days (seed 1), its members ask neighbours and food reaches it (test).
  * In an exploratory run with household 4 emptied: 32 requests, 29 answered, 3 gifts delivered.
  * **Registered 90-day runs (8 seeds):** identical to before, apart from wall-clock time. No household's store fell low enough for anyone to ask, so the rule never fired. `docs/runs/` is therefore unchanged. The seed-1 week hash `0c7054cf…` is unchanged.
* **Checks:** four tests; eleven mutations caught.
* **Limitations:** weights and amounts are not calibrated. There are no sharing norms or debts beyond trust and gratitude. Starvation still has no longer-term effects (weight loss, illness, lower energy use).

## Forgetting what a person no longer remembers (2026-12-07)

* **Rule (MIND-BELIEF-02).** Some beliefs are about a single episode, such as "she probably ignored me" about one missed greeting (key `snub:<event>`). Such a belief, and any intention to bring the episode up, is now forgotten when the person's last memory of that episode is forgotten.
  * Which memories are forgotten is still decided by the existing memory-strength rule (MIND-MEM-01).
  * The relationship values (resentment, affection) keep the residue of the episode; the episode itself can no longer be discussed.
* **Why it was needed.** At 60 days, 85 of 104 such beliefs were about episodes their holder no longer remembered. Finished grievance goals also stayed forever and still counted as "something to talk about" with that person.
* **Effect over one year (seed 1):**
  * snub beliefs stay between 7 and 52;
  * distinct belief keys reach 616, against 1,177 before. The remaining keys are about people and paths (`seen:`, `health:`, `edge:` and so on), so they are bounded by 10 people × 9 others and the number of paths;
  * the saved state stays at 17–20 MB of JSON (1.5–1.9 MB compressed), and memory peaks at 214 MB.
  * Log: `docs/runs/memory_one_year_seed1_forgetting.txt`.
* **Behaviour.** This is a model change, so runs diverge after the first forgotten episode. In the first week nothing is forgotten: the seed-1 week hash `0c7054cf…` and all 28 determinism-probe checkpoints are unchanged.
  * **Registered 90-day runs**, before → after (8 seeds, the same code otherwise). All eight measures give the same verdicts: no defect candidate, and the determinism rerun is equal. `docs/runs/LONG_REPORT.md` now holds the new run.
    * Grievances answered per run: mean 108 → 100.
    * Missed greetings interpreted: mean 197 → 201.
    * Maximum resentment in the last week: 0.41–0.69 → 0.54–0.61.
    * Week 12 / week 4 activity: 0.77–1.03 → 0.86–1.05.
    * Help was given in 4 runs instead of 5.
  * These shifts are within the seed-to-seed spread, so no systematic effect is claimed.
* **Checks:** three tests, including a world invariant after three weeks: every snub belief and pending grievance names an episode the person still remembers. Five mutations caught.
  * One mutation (also forgetting `seen:` beliefs) at first survived. A person whose id equals the episode's event id is exactly the hazard, so the test now checks that case.
* **Limitation:** saves made before this rule keep their already-orphaned episode beliefs, because those episodes will never be forgotten again. They are inert records.

## Tidal locking and surface gravity carried across from origins (2026-12-07)

* **Tidal locking (ASTRO-TIDE-01).** Barnes (2017, *Celestial Mechanics and Dynamical Astronomy*; full text on arXiv) gives the constant-phase-lag equations. Only the planet's spin is evolved; the orbit and obliquity are held fixed. Between the spin rates where the torque changes sign the torque is constant, so the locking time is summed exactly.
  * **Parameter check:** the paper does not state the radius of gyration. The author's public code (EQTIDE) uses 0.5 by default, and its spin equation matches the paper's.
  * **Assumptions:** the tidal Q and the initial spin of an exoplanet are unknown. The paper's three assumption sets (short, middle, long) are all computed; their locking times differ by about 300×.
* **Checks against the paper:**
  * Earth without the Moon, starting at a 3-day spin with Q = 12: 4.86 Gyr, against 4.5 Gyr (abstract) and "within 5 Gyr" (text).
  * Proxima b: 1.5×10⁴ years at e = 0, against "less than 10⁴ years". Within a factor of 2, not resolved.
  * The exact sum equals a separate step-by-step integration within 0.2%.
* **Effect on the world.** The settlement needs a day–night cycle, so the origins bridge now refuses a planet that would already be locked under the middle set. The provenance keeps all three locking times and the surface gravity, and the 3D planet panel shows them.
  * Most origins candidates orbit K dwarfs at 0.25–0.45 AU and are locked under the middle set. Seed 1 at 300 Myr keeps 2 of its 7 earlier candidates; seeds 1–6 each keep at least one.
  * Runs started from origins before this change keep the planet they already have. A new run from origins may get a different planet than before.
* **Surface gravity (ASTRO-GRAV-01):** G M / R² with the Chen & Kipping radius. Candidates span about 4–13 m/s². GAP: walking and carrying do not depend on it yet. A source on metabolic cost versus gravity has not been read.
* **Checks:**
  * Five unit tests and one new browser check: 43/43 on an origins run, 38/38 on a plain run.
  * Twelve mutations caught: radius of gyration, k2, Q, a phase-lag sign, no 3:2 state, torque taken at a band edge, no obliquity term, gravity 2% off, no refusal, refusal under the wrong set, an infinite time kept in the record, and the panel's gravity line removed.
  * Two of those first escaped and the tests were strengthened. The infinite-time case needed a direct test. The no-3:2-state mutation sent the test's step-by-step integrator into an endless loop, and it now stops when the torque reverses.
  * The default (non-origins) world is unchanged: same seed-1 week hash.

## Install as an app, and twilight light checked against measurements (2026-12-07)

* **App install (TOOL-INSTALL-01).** One command installs or updates the simulator and adds a "Universe Simulator" shortcut that opens the launcher. The commands are in the README.
  * **Windows:** `irm …/tools/install_windows.ps1 | iex`. It finds Python 3.11+ (offering winget if there is none) and runs `tools/install.py`, which makes desktop and Start-menu shortcuts.
  * **Linux and macOS:** `curl …/tools/install.py | python3 -`.
  * **Behaviour:** the archive is checked entry by entry before anything is written. An update keeps `data/`. A non-empty folder that is not an earlier install is refused.
  * **Run here for real:** the download from GitHub (112 files, the same count as `git ls-files`); the installed copy's setup check; the installed launcher serving its page; the Linux shortcuts; uninstall.
  * **Not run:** the PowerShell script and the Windows .lnk creation, because there is no PowerShell in this environment.
  * **Tests:** six unit tests; ten mutations caught. The size-limit mutation at first survived, and a test was added for it. A test also found a real bug: the .desktop Exec line was missing the spec's second level of backslash escaping.
  * No .exe is built; the shortcut runs Python.
* **Twilight illuminance (SKY-TWILIGHT-01) checked against horizontal measurements.** Hänel et al. 2018 (arXiv:1709.09558), Table 2, clear sky:
  * at −6°, measured 3.4 lux; the table gives 3.0 (ratio 0.88);
  * at −12°, measured 8.1 mlux; the table gives 8.0 mlux (0.99);
  * the 1 mlux night floor is 1.1–1.7 times the starlit night's 0.6–0.9 mlux;
  * no value had to change.
  * The new test caught three of four mutations. The fourth (the −18° row) was invisible because the code returns the floor at −18°; a continuity check now catches it.
  * The values come from a review table, not from the primary measurements. Barentine 2022 repeats them, so it is not an independent check. At −9° the table is 1.8× the log-linear interpolation of the two measured points, and it was left unchanged because there is no measurement there.
* **Still not checked: low-light acuity and the contrast threshold.** PMC serves a CAPTCHA, Europe PMC is blocked by this environment's network, and an arXiv search found no acuity-versus-luminance data. The gaps are recorded in VIS-LOWLUM-01 and VIS-CONTRAST-01. Hearing (ANSI S3.5) is still unaccessed.

## Lens making can be learned and taught (2026-12-07)

* **What changed (SKILL-LEARN-01):**
  * Someone may ask the lens maker to teach them. Their interest comes from affection for the maker, kinship and conscientiousness; only ages 14–55 ask, and after asking they wait 30 days before asking again.
  * The maker decides by a recorded choice (take or decline), with affection, kinship, open orders, agreeableness and fatigue as terms. She takes one apprentice at a time.
  * An apprentice may spend 90-minute sessions at the workshop on workdays:
    * with the teacher working there, a session closes a share of the gap to full skill and teaches the method;
    * after that, practice alone closes a smaller share;
    * before the method is learned, practice alone teaches nothing.
  * Teaching slows the maker's own orders.
  * Crossing skill 0.5 is a recorded milestone. From then on the apprentice can fill lens orders, and the teacher and the apprentice's household trust the skill. Lens requests now go to people *believed* able to make lenses, not to anyone who secretly has the skill.
* **Sources:** the shape of the learning curve follows Heathcote et al. 2000 (exponential practice curves for individuals), and the guided-versus-unguided difference follows Ericsson et al. 1993. Both DOIs were verified on Crossref; neither paper was read. Every rate is a design value.
* **What runs show:**
  * Seed 1, 60 days (first rate setting): Ivo, the carpenter who already works in the workshop, became the apprentice.
  * Seed 2, 200 days (final rates): Juno, Dara's sister, asked early; Dara accepted the third request, after two refusals. Juno had 212 taught and 180 solo sessions, crossed the order threshold partway through and reached skill 0.73. Dara's teaching skill rose from 0.3 to 0.63.
  * No lens orders arose in these runs, so apprentice-made lenses are shown only by the unit test.
  * The first rates (3% of the gap per taught session) took an apprentice almost to the maker's level in two months. They were cut sixfold.
  * This is still far faster than historical apprenticeships, which lasted years. That figure was not sourced here.
* **Checks:**
  * Four unit tests: no learning without a teacher or the method; the exact gap-closing share per taught session from mid-way skill, and per solo session; the teaching cost; one's own trade work not teaching the craft; the recorded decision; the cool-down after refusal; survival across a save; the milestone.
  * Six mutations caught. Two first survived, and both tests were strengthened:
    * a linear rule was indistinguishable from the gap-closing rule at zero skill;
    * the cool-down was never exercised after an acceptance.
* **Found by the existing tests when behaviour changed:**
  * **Seating bug:** a visitor seated 1.0 m from a friend, followed by a conversation seat 1.2 m further, put someone outside the building on the living map. Seats now stay inside the place's footprint (on the other side if there is no room). A direct test was added; reverting either seat is caught.
  * **Fragile hunger test:** it compared fatigue at one instant, which depends on what each person happens to be doing. It now compares the hourly mean over the last 36 hours, ending at the same moment: famine 0.30 against 0.16 now, and 0.31 against 0.15 before the change. Removing hunger's fatigue term is still caught.
* **Results changed:**
  * The seed-1 week now has 12,914 events, state hash `0c7054cf…` and portable hash `389b172b…`.
  * The Linux determinism reference was regenerated; two runs are identical and match it at 28 of 28 checkpoints.
  * The saved Windows probe result predates this change. A new Windows run is needed to compare.
  * Acceptance A–H (quick mode) passes: 60/60 checks.

## A more realistic, faster 3D universe (2026-12-07)

* **What changed:**
  * a fourth scale, **Galaxy (illustrative)**, built from published Milky Way structure (OBS-GALAXY-01);
  * shaded planets in the star system, sized by a mass-radius relation (ASTRO-MR-01);
  * a globe with seeded continents, mountains, oceans, sea ice and clouds (OBS-GLOBE-01);
  * a starry background at the other scales.
* **Ice and clouds come from the model, terrain does not.** Ice follows the energy balance model's annual-mean temperatures with a 6.5 °C/km lapse rate on high ground. The cloud amount is today's weather at the settlement. Continents, coastlines and the cloud pattern are invented and labelled so.
* **No outside models or textures.** The request suggested free online models. None were used, for two reasons:
  * the observatory's security policy loads nothing from other sites, and the core must work offline;
  * real planet textures (such as Earth's) would show geography this model never produced.
* **Sources, read this session (Crossref metadata checked; values read in the full texts):**
  * Bland-Hawthorn & Gerhard 2016 for the disks, bulge, bar, halo, the Sun's distance and the circular speed;
  * Chen & Kipping 2017 Table 1 for planet radii;
  * the Harris catalog's 2010 revision abstract for the 157 globular clusters.
  * **Gap:** the spiral-arm number and pitch are not given there as values, so the arms are design.
* **Performance:**
  * A frame is drawn only when something changes. A still view now draws 0–2 frames in 2 s; before, it redrew 60 times a second.
  * Measured in headless Chromium with the CPU slowed 6× while dragging (old → new):
    * region: 7 → 23 fps;
    * planet: 25 → 57 fps;
    * star system: 45 → 52 fps;
    * galaxy: about 20 fps (new).
  * Mean draw time while dragging, unslowed: 1–6 ms per frame at every scale.
  * Most of the remaining cost in this container is software rasterising, which a graphics card normally does. Firefox on Windows has not been measured.
* **Checks:**
  * Unit tests:
    * the mass-radius function reproduces Table 1 (constant, continuity, exponents);
    * the globe's temperatures equal the energy balance model at the orbit-averaged flux;
    * the galaxy values equal the source's, with unsourced values marked as design.
    * Four mutations were caught.
  * Browser check, 42/42, no console errors:
    * the settlement is on land for this seed and for eight other terrain seeds;
    * land is 32% of the area, and cloud cover equals the cloud fraction within 0.01;
    * drawn sea ice begins at the model's ice line, including for a profile 15 °C colder;
    * 157 globular clusters are drawn;
    * a still view is not redrawn, and mean draw time stays under 12 ms at every scale.
    * Five mutations were caught: always redraw, wrong ice threshold, inverted cloud quantile, a missing cluster, and no land rule. The land check first missed the no-land-rule mutation because this seed's settlement was already on land. It now also builds eight other seeds.
  * Bug found by the check: a pointer event arriving after the view closed raised an error. Handlers now ignore events after close.
* **Limits:**
  * At Earth's flux the model's poles stay above its −10 °C ice threshold, so no polar ice caps show, although Earth has them.
  * The relation makes Jupiter and Saturn about 25% too large, outside the paper's scatter. It affects drawing only.
  * The galaxy does not rotate, and the run's region is not placed in it.

## Universe in 3D (2026-12-06)

* **What it is.** A new observatory view (OBS-COSMOS-01) shows the run's universe at three scales, all from model state:
  * the origins region, with every individual star placed in 3D by a Plummer-sphere model (ASTRO-KIN-01), remnants, and a sample of the unresolved low-mass stars;
  * the home star system, with the home planet at its simulated position and the band where the climate model is calibrated;
  * the planet as a globe lit by its star, with the spin axis and the settlement.
* **How it works.** The engine rebuilds the region from the run's recorded origins seed and time in a background thread (deterministic, so it is the region the planet came from). The browser draws it with its own small perspective renderer. Previews can move stars in the cluster's gravity, planets along their orbits and the globe through its day. Nothing is sent to the world.
* **Checks:**
  * Plummer sampling against the analytic mass profile, half-mass radius and mean square speed; the acceleration against the potential's gradient; leapfrog energy conservation. Three mutations were caught.
  * Engine and snapshot tests: every star appears once and the home star once, and the system lists that star's planets. Viewing leaves the world's state hash equal to an unviewed world. The drawn geometry gives back the sky model's distance and solar elevation. Three mutations were caught.
  * Browser check: 27/27, no console errors. It covers every star drawn, turning by drag and arrow keys, and the globe lighting the settlement at the sky model's elevation to within 2°. Three mutations were caught (declination sign, a dropped star, drag that does not turn).
* **Limits:**
  * Gas expulsion, relaxation and the galaxy's tide are not modelled. A real region hundreds of millions of years old would mostly have dispersed; the picture is a bound cluster.
  * Orbits are coplanar.
  * Only the home planet's orbital phase is simulated.
  * The globe had no terrain or oceans (since added as illustrative terrain, see above).
  * No test checks which side (east or west) of the globe is lit; only the star's elevation is checked.
* **On Windows (user report, 2026-12-06):** Ctrl+C now stops the server cleanly and the run resumes (the earlier `KeyboardInterrupt` and "no saved state" refusal are gone). A stop now prints a confirmation that the run was saved.
* **Found while checking:**
  * A Python bytecode cache left behind by mutation testing made one test fail after the source had been restored. Restoring the file within the same second kept the stale cache. Mutation runs now clear `__pycache__` after each restore.
  * The browser movement check could fail on a resumed run at night, because everyone was asleep. It now runs the world for up to 15 seconds until someone moves.

## Living map in the observatory (2026-12-06)

* **What it is.** The observatory now opens on a living map (OBS-MAP-01). It shows:
  * the settlement to scale, with places at their true size and paths at their true width (dashed where there are steps);
  * people moving along the path they are walking, coloured by household;
  * daylight from the sky model, lit buildings at night, and rain.
* **Selecting someone,** on the map or in the keyboard-accessible list, shows what they are doing and where they are going, what they feel, and their last decision with the options they weighed.
* **Checks:**
  * Engine-side unit tests: people stand inside their place at the engine's offsets; walkers lie on their path with rising progress; conversation partners point at each other; reading the map every minute leaves the state hash unchanged. Three mutations were caught.
  * Browser check `tools/ui_check.js`: 20/20, with no console errors. It covers movement over time, keyboard selection, and that zoom keeps people readable (a fixed-size mutation was caught). The other ten views still load.
  * Quick acceptance passes A–H.
* **Limits:**
  * Paths are drawn straight, though their true lengths are often longer.
  * A walker's position is interpolated from the time left on the current leg.
  * Houses are small at full view (8 m across in a 500 m settlement), so zoom in to separate people inside one.
* **Found while checking:** a run saved by a pre-release build (before commit `32bb9d1` fixed the save checksum) is refused with "checksum mismatch". That is the intended refusal of a save that does not verify. README now says to start a new run with `--run`.

## Hunger and thirst now change what people feel and do (2026-12-06)

* **Hunger (BODY-FAST-01).** About a day of unmet energy need (2,000 kcal) brings:
  * weakness: lower endurance and more felt fatigue;
  * a short temper: a missed greeting is more likely to be read as a snub;
  * a stronger pull to go and look for food.
  * The person notices it when awake (event `felt_weak_from_hunger`, belief `self:going_hungry`).
  * Only the direction of these effects has a source, the Minnesota semistarvation experiment as reviewed by Kalm & Semba 2005. Every magnitude is a design value, and the experiment covered weeks of restriction, not days.
* **Dehydration (BODY-HYDR-01).** A water deficit above 2 % of body mass (Sawka et al. 2007) adds fatigue and malaise (event `felt_dehydrated`). Below that, only thirst is felt.
* **Found by testing:** in a famine people walked to the empty market about 19 times a day each, and that walking dehydrated them. A fruitless trip is now remembered (`found_no_food`, belief `market_empty`), which brought it down to about 2 trips a day, and the dehydration disappeared.
* **Checks:**
  * In a 4-day famine against an unchanged world, everyone feels weak in the famine and nobody does in the control.
  * Separate tests cover the fatigue increase, the snub reading and the 2 % threshold.
  * Each test was mutation-checked; six mutations were caught after one test was strengthened.
  * **Ordinary runs.**
    * Hunger never reaches its threshold. The largest unmet need in any daily sample of the eight registered 90-day runs is 933 kcal, against a threshold of 2,000.
    * Dehydration does occur, briefly. In seed 21, two ill people (felt unwell about 0.4) passed 2 % (1.25 L) and drank within about an hour.
    * Such episodes changed four of the eight 90-day runs slightly (seed 21: 154,824 events instead of 152,976). M1–M8 give the same verdicts as before (`docs/runs/LONG_REPORT.md`).
    * The seed-1 week still has 13,894 events. Its hash is now `748559f8…` because of the new felt fields.
  * Acceptance A–H passes 60/60.
* **Sources: gaps.** Neither source's full text could be fetched from this environment. The DOIs and metadata match Crossref; the claims are from prior knowledge and are marked as gaps.
* **Not modelled:** energy use falling during starvation, weight loss, illness, death, heat illness. Nobody yet asks a neighbour for food.

## Memory and save size bounded for long runs (2026-12-06)

* **Event log.** Only the last 14 simulated days of events stay in memory and in saves (SIM-LOG-01). Older events are folded into a chain value, so the hash chain still verifies against the full history. A count of every event kind is kept.
  * The engine still records every event to `events.jsonl` (line n is event n). Restores and new branches keep the part of the history before the window.
  * The observatory reads old events back from disk, so an old decision can still be inspected. The `events` list and the person-to-person "why" view cover the last 14 days only.
* **Minds.** Daily fading is merged into one relationship-log entry, and the net change stays exact. At most 500 entries per relationship and 50 versions per belief are kept; older ones are dropped and counted.
* **Saves.** The save schema went from 1 to 2, with a migration; old saves load.
* **Behaviour is unchanged, and this was checked, not assumed:**
  * World rules read only the in-memory window, and worlds with 2-day and 30-day windows lead identical lives (test).
  * Development seed 1 over 60 days matches the previous commit in every event count, relationship and latest belief.
  * The registered 90-day runs give identical M1–M7 results.
* **Effect.** A simulated year of seed 1 runs in 297 s. Process memory flattens at 206 MB, and the saved state stays at 16–18 MB of JSON (2.0 MB compressed). Before, the projection was 4.5 GB. Log: `docs/runs/memory_one_year_seed1.txt`. The registered 90-day runs peak at 166–233 MB per worker.
* **Remaining growth:** the number of distinct belief keys rose by about 3 a day (1,177 after a year), for example one per interpreted missed greeting. It is small, but was unbounded. Fixed 2026-12-07 by MIND-BELIEF-02: 616 after a year, see below.
* All of this is covered by mutation-checked tests: chain folding, lookup isolation, the archive, history kept across restores and branches, and merging of history entries. Acceptance A–H passes 60/60. The new seed-1 7-day hash is `90508f55…`; it changed only because the saved format did.

## Long pre-registered runs found the settlement starving (2026-12-06)

The 14-day acceptance runs were too short to show it. Eight seeds (21–28) were run for 90 days each, with the seeds, length and eight outcome measures registered and pushed (`1b4eb68`) before any run. Report: `docs/runs/LONG_REPORT.md`; the original numbers are kept in `docs/runs/before_fix/`.

* **Food (M3, M4): everyone stopped eating within about a week.**
  * Cause: the fields yielded at most 600 kcal a day, against about 20,000 kcal needed by ten people. The 400,000 kcal store was gone by day 5.
  * Effect: the energy deficit then grew by about 2,000 kcal a day per person, to 169,000 kcal by day 90.
  * Nobody's behaviour or body reacted, because starvation has no physiological effect in the model.
  * On the registered seeds, all 80 person-runs had 3 or more consecutive days over the threshold, and in 4 of 8 runs both garden and market were empty on some days.
* **Affection (M1): 281 directed pairs ended above 0.99.** Increments saturate but affection never faded.
* **Order of discovery.** A smoke test on development seeds 1 and 2 showed both defects first. The registered seeds were then run on the unchanged registered code, so the defect is documented on them as well.
* **Fixes (design, labelled in the register):**
  * Food is sized from the settlement's energy budget: fields yield up to 110,000 kcal a day in good growing weather; the granary holds up to 6 million kcal, starts the spring with 3 million and loses 0.1% a day; the gardener tops the market up to three days of food.
  * Design target, checked by a test: with no rationing or trade, at most 1 in 40 three-year weather sequences (in the test; fewer than 2 in 100 when tuned) empties the granary. The old values fail that test.
  * Affection now fades with τ = 90 days. A new test fails without the fade.
  * The values were tuned on development seeds and weather streams, not on the registered seeds.
* **After the fix, on the same registered seeds:**
  * Every registered decision rule is clear: no saturated pairs, no subsistence flags, food and water never ran out, activity in week 12 is 0.74–1.06 of week 4, and day-30 hashes are reproducible.
  * Max resentment at the end is 0.48–0.64.
  * Infections occurred in 6 of 8 runs (5.1 expected). Help was given in 6 runs and habits changed in 7.
  * Lens-making, route surprises and near-work difficulty never occurred.
* **Found while doing this: memory grew by about 12 MB per simulated day,** because the full event history was kept in memory (743 MB at 60 days). Fixed the same day; see the next section.
* **Starvation had no effect on bodies or behaviour.** Added the same day; see "Hunger and thirst now change what people feel and do".
* **Effect on everything else:** the food change alters every default run. The seed-1 7-day hash is now `12a5c9f0…` (5.6 s, 13,894 events), and acceptance A–H still passes 60/60 (2026-12-06).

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
* Twilight illuminance matches measured values at −6° and −12° (a review table, Hänel et al. 2018); the other rows are order-of-magnitude values. The ANSI S3.5 standard was not accessed.
* Utility weights, relationship dynamics, transmission constants and weather are design choices. Decisions and speech acts have no register entries yet; this is recorded as a gap in `docs/COVERAGE.md`.
* Disability modelling uses published environment-participation research, but no participatory input from disabled people has been obtained. This is recorded as a gap and must not be presented as validated.
* Emergence evidence: G is small (5 seeds × 14 days). The 90-day runs (8 seeds) add that infections, help and habit changes do occur unprompted (in 6, 6 and 7 of 8 runs). Lens-making, route surprises and near-work difficulty never occurred in any ordinary run.
* Week-1 activity is lighter than later weeks (13.8k vs 21–24k events), which reflects the seeded start rather than an equilibrium.

## Unknowns

* Whether the relationship dynamics are plausible over a year. Ninety-day runs (8 seeds) settle without saturation, but nothing longer has been run.
* How the sandbox behaves on hosts without root or user namespaces. Only the in-process guard was observed there, in a unit test.

## Most important unfinished milestone

**Ground the remaining vision values: low-light acuity and contrast** (in progress). Blur, pupil and accommodation are calibrated against open data, and twilight light now matches measured horizontal illuminance at −6° and −12° (2026-12-07). Still unchecked:
* the low-luminance acuity rule (+0.3 logMAR per decade below 10 cd/m²);
* the contrast threshold;
* the twilight rows at −9°, −3° and 0°;
* the hearing levels.

Together these decide dusk recognition. Candidate open papers on PMC were found (for example PMC11037493, scotopic and photopic acuity; PMC7545082, mesopic resolution). PMC started serving a CAPTCHA after repeated fetches, and Europe PMC is not reachable from this environment's network, so they were not read. They can be read in a normal browser: the low-light acuity slope from PMC11037493 or PMC7545082 is the one number this milestone most needs. Transmission and social weights are design values and should either gain sources or stay explicitly marked.

After that:

1. ~~Culture and technology: lens-making as a learned and taught skill.~~ Done 2026-12-07 (SKILL-LEARN-01). Still open: aptitude differences, forgetting a skill, and teaching other crafts.
2. Obtain participatory review of the disability scenarios.
3. Carry more across from origins: ~~tidal locking and surface gravity~~ (done 2026-12-07, ASTRO-TIDE-01, ASTRO-GRAV-01). Still open: obliquity, the day length of an unlocked planet, and making walking and carrying depend on gravity (needs a source on metabolic cost versus gravity).
4. ~~Forget stale beliefs~~ (done 2026-12-07, MIND-BELIEF-02, for beliefs about single episodes). Beliefs about people and places are bounded by the number of people and paths, and are not forgotten.
5. Sharing in a shortage: ~~asking neighbours for food~~ (done 2026-12-07, SOC-SHARE-01). Still open: the longer-term consequences of starvation (weight loss, illness, lower energy use); read the two hunger and dehydration sources in full.
6. Free will and society (started 2026-12-07: SOC-WORK-01, SOC-NAME-01, SOC-GIFT-01, SCEN-NEW-01, SOC-BLIND-01, SOC-NAME-02). Still open (asking for pots and a use for pots: SOC-ASK-01, 2026-12-11): trade and prices, naming places and children, births and newcomers arriving, and any source on how people choose work.

## Resume notes

* **Branch:** `universe-simulator` of `brknue/research`; everything is under `universe-simulator/`.
* **Check everything:**
  * `python3 -m worldsim verify` takes about 5 s.
  * `python3 -m worldsim acceptance --quick` is the short version (it overwrites the reports in `docs/acceptance/`).
  * `python3 -m worldsim acceptance` takes about 6 min.
* **G's pre-registration:** `docs/acceptance/G_preregistered_seeds.json` fixes the seeds. Add new seeds there *before* running them.
* **When adding code that implements a rule:** put the rule ID in the docstring, add the test path to the entry's `tests`, run `tools/check_links.py`, then regenerate `research/INDEX.md` with `tools/research_index.py`.

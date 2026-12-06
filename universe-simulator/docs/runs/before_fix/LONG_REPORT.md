# Long ordinary runs (pre-registered): BEFORE the food and affection fixes

Registered in `docs/runs/LONG_preregistration.json` before these runs. Seeds [21, 22, 23, 24, 25, 26, 27, 28], 90 simulated days each. Run on 2026-12-06 (Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Python 3.13.18). Total wall time 469.0 s.

Code: commit `1b4eb68`, the commit that registered these runs (plus `tools/long_runs.py`, which only reads the world). These are the original numbers; they are kept unchanged. Before running these seeds, a smoke test on development seeds 1 and 2 had already shown the food defect; the registered seeds were run on the unchanged code first so that the defect is documented on them too.

Outcomes are reported whatever they are. *Defect candidate* means the registered decision rule flagged something to investigate; it is not a verdict on its own.

| Measure | Result | Defect candidate |
|---|---|---|
| M1 relationship saturation | 281 saturated pairs on the last day | True |
| M2 resentment trend | 0 of 8 runs rising > 0.02/week over weeks 9-12 | False |
| M3 subsistence | 80 person-runs with flagged days; 80 with 3+ consecutive | True |
| M4 resources | well minimum 8522 L across runs | True |
| M5 activity stationarity | week 12 / week 4 events: 0.869-1.1 | False |
| M6 emergent counts | in every run: missed_greeting_interpreted, grievance_answered, identity_revised, took_seat, followed_story, read_sign, habit_changed, preference_changed, visited, answered_call, asked_companion, declined_talk; never: glasses_made, lens_order_answer, path_not_as_expected, near_work_difficult | descriptive |
| M7 imported infections | 6 of 8 runs (expected 5.06) | reported |
| M8 determinism | day-30 hash rerun in a new process: equal | False |

## Per-run summary

| Seed | Wall s | Events | Max resentment, last week | Well min L | Week 12 / week 4 |
|---|---|---|---|---|---|
| 21 | 197.9 | 273323 | 0.71 | 8803 | 0.925 |
| 22 | 211.5 | 297935 | 0.628 | 8948 | 0.869 |
| 23 | 208.2 | 300889 | 0.6 | 8711 | 0.876 |
| 24 | 214.5 | 294009 | 0.624 | 9326 | 0.981 |
| 25 | 206.3 | 292187 | 0.593 | 8975 | 1.001 |
| 26 | 184.5 | 288176 | 0.645 | 9924 | 1.051 |
| 27 | 191.6 | 290423 | 0.669 | 8575 | 1.1 |
| 28 | 187.4 | 285029 | 0.706 | 8522 | 0.978 |

## Emergent event counts per run

| Kind | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | runs with any |
|---|---|---|---|---|---|---|---|---|---|
| missed_greeting_interpreted | 503 | 479 | 422 | 511 | 451 | 410 | 433 | 440 | 8 |
| grievance_answered | 231 | 222 | 206 | 209 | 223 | 188 | 175 | 216 | 8 |
| identity_revised | 543 | 441 | 431 | 525 | 409 | 382 | 332 | 347 | 8 |
| infection | 10 | 7 | 1 | 0 | 0 | 10 | 6 | 10 | 6 |
| help_given | 9 | 4 | 0 | 0 | 0 | 7 | 4 | 10 | 5 |
| help_offered | 13 | 6 | 0 | 0 | 0 | 10 | 5 | 11 | 5 |
| help_declined | 4 | 2 | 0 | 0 | 0 | 3 | 1 | 1 | 5 |
| glasses_made | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| lens_order_answer | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| took_seat | 92 | 70 | 74 | 48 | 59 | 73 | 69 | 104 | 8 |
| followed_story | 92 | 70 | 74 | 48 | 59 | 73 | 69 | 104 | 8 |
| read_sign | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 8 |
| path_not_as_expected | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| habit_changed | 7 | 6 | 1 | 2 | 4 | 3 | 1 | 4 | 8 |
| preference_changed | 6 | 3 | 6 | 1 | 1 | 5 | 2 | 6 | 8 |
| near_work_difficult | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| felt_unwell | 128 | 101 | 13 | 0 | 0 | 135 | 57 | 123 | 6 |
| visited | 326 | 202 | 196 | 130 | 123 | 789 | 914 | 721 | 8 |
| answered_call | 367 | 327 | 377 | 403 | 358 | 309 | 274 | 270 | 8 |
| asked_companion | 647 | 596 | 559 | 622 | 490 | 463 | 420 | 413 | 8 |
| declined_talk | 1549 | 1506 | 1210 | 1599 | 1328 | 1478 | 1518 | 1500 | 8 |

## M3 flagged people

| Seed | Person | Flagged days | Longest streak | Worst energy deficit kcal | Worst water deficit L | Ill on flagged days | Empty store on flagged days |
|---|---|---|---|---|---|---|---|
| 21 | Ana | 83 | 83 | 164090.8 | 1.125 | 6 | 83 |
| 21 | Bo | 84 | 84 | 165842.7 | 0.55 | 7 | 84 |
| 21 | Cai | 84 | 84 | 163689.8 | 0.65 | 6 | 84 |
| 21 | Dara | 84 | 84 | 161716.8 | 0.55 | 6 | 84 |
| 21 | Eli | 84 | 84 | 166767.7 | 0.55 | 5 | 84 |
| 21 | Fen | 84 | 84 | 162722.2 | 0.975 | 3 | 84 |
| 21 | Gus | 84 | 84 | 165186.7 | 0.55 | 3 | 84 |
| 21 | Hana | 84 | 84 | 164561.8 | 0.625 | 5 | 84 |
| 21 | Ivo | 84 | 84 | 165408.2 | 0.55 | 7 | 84 |
| 21 | Juno | 84 | 84 | 160930.7 | 0.55 | 4 | 84 |
| 22 | Ana | 83 | 83 | 165632.2 | 0.55 | 0 | 83 |
| 22 | Bo | 84 | 84 | 164921.5 | 0.9 | 8 | 84 |
| 22 | Cai | 84 | 84 | 165976.5 | 0.575 | 3 | 84 |
| 22 | Dara | 84 | 84 | 165905.9 | 0.6 | 6 | 84 |
| 22 | Eli | 84 | 84 | 167779.2 | 0.675 | 0 | 84 |
| 22 | Fen | 84 | 84 | 165789.5 | 0.575 | 5 | 84 |
| 22 | Gus | 84 | 84 | 163242.0 | 0.55 | 3 | 84 |
| 22 | Hana | 84 | 84 | 165880.4 | 0.5 | 6 | 84 |
| 22 | Ivo | 84 | 84 | 165700.1 | 0.55 | 6 | 84 |
| 22 | Juno | 84 | 84 | 166810.2 | 0.55 | 0 | 84 |
| 23 | Ana | 83 | 83 | 165876.5 | 0.55 | 0 | 83 |
| 23 | Bo | 84 | 84 | 167254.8 | 0.55 | 0 | 84 |
| 23 | Cai | 84 | 84 | 166983.1 | 0.55 | 0 | 84 |
| 23 | Dara | 84 | 84 | 167222.5 | 0.55 | 0 | 84 |
| 23 | Eli | 84 | 84 | 167745.5 | 0.95 | 5 | 84 |
| 23 | Fen | 84 | 84 | 167935.8 | 0.525 | 0 | 84 |
| 23 | Gus | 84 | 84 | 165474.0 | 0.525 | 0 | 84 |
| 23 | Hana | 84 | 84 | 167559.3 | 0.525 | 0 | 84 |
| 23 | Ivo | 84 | 84 | 167624.6 | 0.625 | 0 | 84 |
| 23 | Juno | 84 | 84 | 167077.9 | 0.55 | 0 | 84 |
| 24 | Ana | 83 | 83 | 165821.9 | 0.55 | 0 | 83 |
| 24 | Bo | 84 | 84 | 165297.1 | 0.55 | 0 | 84 |
| 24 | Cai | 84 | 84 | 166655.2 | 0.55 | 0 | 84 |
| 24 | Dara | 84 | 84 | 167206.8 | 0.55 | 0 | 84 |
| 24 | Eli | 84 | 84 | 166805.3 | 0.55 | 0 | 84 |
| 24 | Fen | 84 | 84 | 166940.3 | 0.55 | 0 | 84 |
| 24 | Gus | 84 | 84 | 167059.4 | 0.625 | 0 | 84 |
| 24 | Hana | 84 | 84 | 167880.4 | 0.525 | 0 | 84 |
| 24 | Ivo | 84 | 84 | 166447.1 | 0.55 | 0 | 84 |
| 24 | Juno | 84 | 84 | 167346.0 | 0.55 | 0 | 84 |
| 25 | Ana | 83 | 83 | 161251.4 | 0.55 | 0 | 83 |
| 25 | Bo | 84 | 84 | 162047.8 | 0.65 | 0 | 84 |
| 25 | Cai | 84 | 84 | 159426.5 | 0.55 | 0 | 84 |
| 25 | Dara | 84 | 84 | 166956.1 | 0.525 | 0 | 84 |
| 25 | Eli | 84 | 84 | 160125.4 | 0.55 | 0 | 84 |
| 25 | Fen | 84 | 84 | 164122.2 | 0.575 | 0 | 84 |
| 25 | Gus | 84 | 84 | 163695.2 | 0.55 | 0 | 84 |
| 25 | Hana | 84 | 84 | 164217.1 | 0.55 | 0 | 84 |
| 25 | Ivo | 84 | 84 | 163750.1 | 0.55 | 0 | 84 |
| 25 | Juno | 85 | 85 | 167690.5 | 0.525 | 0 | 85 |
| 26 | Ana | 83 | 83 | 162211.1 | 0.575 | 5 | 83 |
| 26 | Bo | 84 | 84 | 168415.0 | 0.575 | 4 | 84 |
| 26 | Cai | 84 | 84 | 165106.9 | 0.55 | 3 | 84 |
| 26 | Dara | 84 | 84 | 160582.8 | 0.6 | 5 | 84 |
| 26 | Eli | 85 | 85 | 167342.0 | 0.65 | 4 | 85 |
| 26 | Fen | 83 | 83 | 158202.1 | 0.55 | 4 | 83 |
| 26 | Gus | 85 | 85 | 168662.2 | 0.55 | 4 | 85 |
| 26 | Hana | 84 | 84 | 166597.1 | 0.525 | 6 | 84 |
| 26 | Ivo | 83 | 83 | 159284.4 | 0.525 | 6 | 83 |
| 26 | Juno | 84 | 84 | 159035.8 | 0.55 | 4 | 84 |
| 27 | Ana | 83 | 83 | 164246.9 | 0.55 | 6 | 83 |
| 27 | Bo | 84 | 84 | 166465.5 | 0.875 | 6 | 84 |
| 27 | Cai | 84 | 84 | 163720.0 | 0.875 | 3 | 84 |
| 27 | Dara | 84 | 84 | 165587.3 | 0.55 | 0 | 84 |
| 27 | Eli | 84 | 84 | 163266.0 | 0.625 | 0 | 84 |
| 27 | Fen | 84 | 84 | 168088.4 | 0.55 | 0 | 84 |
| 27 | Gus | 84 | 84 | 164859.7 | 0.55 | 4 | 84 |
| 27 | Hana | 84 | 84 | 168210.2 | 0.525 | 0 | 84 |
| 27 | Ivo | 84 | 84 | 165392.4 | 0.55 | 5 | 84 |
| 27 | Juno | 84 | 84 | 163046.4 | 0.55 | 6 | 84 |
| 28 | Ana | 82 | 82 | 160914.1 | 0.55 | 6 | 82 |
| 28 | Bo | 84 | 84 | 166754.1 | 0.55 | 4 | 84 |
| 28 | Cai | 84 | 84 | 165429.2 | 0.55 | 5 | 84 |
| 28 | Dara | 84 | 84 | 165881.9 | 1.0 | 6 | 84 |
| 28 | Eli | 84 | 84 | 166582.2 | 0.975 | 6 | 84 |
| 28 | Fen | 84 | 84 | 158671.8 | 0.55 | 4 | 84 |
| 28 | Gus | 84 | 84 | 163173.3 | 0.525 | 4 | 84 |
| 28 | Hana | 84 | 84 | 163799.9 | 0.525 | 4 | 84 |
| 28 | Ivo | 84 | 84 | 161302.2 | 0.55 | 5 | 84 |
| 28 | Juno | 84 | 84 | 166059.2 | 0.55 | 9 | 84 |

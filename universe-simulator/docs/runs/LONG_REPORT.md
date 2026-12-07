# Long ordinary runs (pre-registered)

Registered in `docs/runs/LONG_preregistration.json` before these runs. Seeds [21, 22, 23, 24, 25, 26, 27, 28], 90 simulated days each. Run on 2026-12-07 (Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Python 3.13.18). Total wall time 188.6 s.

Outcomes are reported whatever they are. *Defect candidate* means the registered decision rule flagged something to investigate; it is not a verdict on its own.

| Measure | Result | Defect candidate |
|---|---|---|
| M1 relationship saturation | 0 saturated pairs on the last day | False |
| M2 resentment trend | 1 of 8 runs rising > 0.02/week over weeks 9-12 | False |
| M3 subsistence | 0 person-runs with flagged days; 0 with 3+ consecutive | False |
| M4 resources | well minimum 8534 L across runs | False |
| M5 activity stationarity | week 12 / week 4 events: 0.857-1.05 | False |
| M6 emergent counts | in every run: missed_greeting_interpreted, grievance_answered, identity_revised, took_seat, followed_story, read_sign, preference_changed, visited, answered_call, asked_companion, declined_talk; never: glasses_made, lens_order_answer, path_not_as_expected, near_work_difficult | descriptive |
| M7 imported infections | 6 of 8 runs (expected 5.06) | reported |
| M8 determinism | day-30 hash rerun in a new process: equal | False |

## Per-run summary

| Seed | Wall s | Events | Max resentment, last week | Well min L | Week 12 / week 4 |
|---|---|---|---|---|---|
| 21 | 76.3 | 163922 | 0.578 | 8803 | 0.94 |
| 22 | 78.6 | 168351 | 0.568 | 8948 | 0.947 |
| 23 | 84.6 | 170251 | 0.539 | 8703 | 1.011 |
| 24 | 78.5 | 170139 | 0.575 | 9336 | 1.032 |
| 25 | 84.7 | 175156 | 0.55 | 8975 | 1.05 |
| 26 | 84.2 | 171141 | 0.614 | 9924 | 1.026 |
| 27 | 69.9 | 151824 | 0.552 | 8597 | 1.007 |
| 28 | 70.1 | 155833 | 0.566 | 8534 | 0.857 |

## Emergent event counts per run

| Kind | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | runs with any |
|---|---|---|---|---|---|---|---|---|---|
| missed_greeting_interpreted | 135 | 213 | 237 | 200 | 223 | 255 | 176 | 167 | 8 |
| grievance_answered | 56 | 111 | 124 | 95 | 106 | 132 | 96 | 80 | 8 |
| identity_revised | 106 | 64 | 108 | 89 | 82 | 88 | 75 | 60 | 8 |
| infection | 9 | 6 | 1 | 0 | 0 | 2 | 6 | 7 | 6 |
| help_given | 3 | 2 | 0 | 0 | 0 | 0 | 1 | 2 | 4 |
| help_offered | 5 | 3 | 0 | 0 | 0 | 0 | 1 | 3 | 4 |
| help_declined | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 3 |
| glasses_made | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| lens_order_answer | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| took_seat | 80 | 296 | 364 | 284 | 263 | 111 | 236 | 257 | 8 |
| followed_story | 80 | 296 | 364 | 284 | 263 | 111 | 236 | 257 | 8 |
| read_sign | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 8 |
| path_not_as_expected | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| habit_changed | 0 | 1 | 2 | 2 | 4 | 2 | 0 | 1 | 6 |
| preference_changed | 6 | 14 | 19 | 20 | 13 | 7 | 12 | 10 | 8 |
| near_work_difficult | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| felt_unwell | 78 | 54 | 13 | 0 | 0 | 21 | 73 | 94 | 6 |
| visited | 803 | 705 | 462 | 505 | 462 | 368 | 1559 | 2113 | 8 |
| answered_call | 180 | 140 | 139 | 138 | 123 | 151 | 128 | 113 | 8 |
| asked_companion | 123 | 93 | 131 | 111 | 118 | 124 | 80 | 72 | 8 |
| declined_talk | 935 | 1167 | 1267 | 1145 | 1136 | 1360 | 1094 | 1266 | 8 |

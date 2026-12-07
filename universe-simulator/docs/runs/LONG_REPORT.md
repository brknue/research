# Long ordinary runs (pre-registered)

Registered in `docs/runs/LONG_preregistration.json` before these runs. Seeds [21, 22, 23, 24, 25, 26, 27, 28], 90 simulated days each. Run on 2026-12-07 (Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Python 3.13.18). Total wall time 304.2 s.

Outcomes are reported whatever they are. *Defect candidate* means the registered decision rule flagged something to investigate; it is not a verdict on its own.

| Measure | Result | Defect candidate |
|---|---|---|
| M1 relationship saturation | 0 saturated pairs on the last day | False |
| M2 resentment trend | 3 of 8 runs rising > 0.02/week over weeks 9-12 | False |
| M3 subsistence | 0 person-runs with flagged days; 0 with 3+ consecutive | False |
| M4 resources | well minimum 8536 L across runs | False |
| M5 activity stationarity | week 12 / week 4 events: 0.86-1.059 | False |
| M6 emergent counts | in every run: missed_greeting_interpreted, grievance_answered, identity_revised, took_seat, followed_story, read_sign, preference_changed, near_work_difficult, visited, answered_call, asked_companion, declined_talk; never: path_not_as_expected | descriptive |
| M7 imported infections | 6 of 8 runs (expected 5.06) | reported |
| M8 determinism | day-30 hash rerun in a new process: equal | False |

## Per-run summary

| Seed | Wall s | Events | Max resentment, last week | Well min L | Week 12 / week 4 |
|---|---|---|---|---|---|
| 21 | 88.0 | 180620 | 0.642 | 8805 | 0.86 |
| 22 | 101.0 | 194282 | 0.598 | 8948 | 0.917 |
| 23 | 101.9 | 200192 | 0.624 | 8697 | 0.937 |
| 24 | 101.1 | 198130 | 0.628 | 9338 | 1.059 |
| 25 | 101.8 | 201532 | 0.556 | 8975 | 1.016 |
| 26 | 85.1 | 177610 | 0.5 | 9924 | 0.864 |
| 27 | 84.7 | 176804 | 0.587 | 8599 | 0.988 |
| 28 | 67.7 | 155939 | 0.645 | 8536 | 0.996 |

## Emergent event counts per run

| Kind | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | runs with any |
|---|---|---|---|---|---|---|---|---|---|
| missed_greeting_interpreted | 198 | 340 | 305 | 375 | 291 | 269 | 170 | 178 | 8 |
| grievance_answered | 89 | 133 | 116 | 138 | 108 | 124 | 77 | 84 | 8 |
| identity_revised | 72 | 89 | 112 | 101 | 94 | 69 | 93 | 36 | 8 |
| infection | 10 | 2 | 1 | 0 | 0 | 9 | 8 | 10 | 6 |
| help_given | 5 | 1 | 0 | 0 | 0 | 2 | 1 | 2 | 5 |
| help_offered | 6 | 1 | 0 | 0 | 0 | 2 | 3 | 4 | 5 |
| help_declined | 2 | 0 | 0 | 0 | 0 | 0 | 2 | 2 | 3 |
| glasses_made | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 7 |
| lens_order_answer | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 7 |
| took_seat | 134 | 263 | 299 | 239 | 165 | 74 | 145 | 80 | 8 |
| followed_story | 134 | 263 | 299 | 239 | 165 | 74 | 145 | 80 | 8 |
| read_sign | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 8 |
| path_not_as_expected | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| habit_changed | 4 | 3 | 3 | 1 | 0 | 3 | 1 | 2 | 7 |
| preference_changed | 9 | 16 | 10 | 15 | 7 | 7 | 7 | 5 | 8 |
| near_work_difficult | 5 | 6 | 7 | 5 | 7 | 7 | 7 | 2 | 8 |
| felt_unwell | 127 | 25 | 13 | 0 | 0 | 121 | 80 | 101 | 6 |
| visited | 1840 | 580 | 624 | 405 | 413 | 2038 | 2365 | 3529 | 8 |
| answered_call | 148 | 165 | 174 | 188 | 165 | 156 | 141 | 82 | 8 |
| asked_companion | 72 | 108 | 136 | 129 | 124 | 81 | 104 | 43 | 8 |
| declined_talk | 1117 | 1463 | 1259 | 1488 | 1129 | 1213 | 1017 | 1121 | 8 |

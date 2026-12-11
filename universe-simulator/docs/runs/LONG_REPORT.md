# Long ordinary runs (pre-registered)

Registered in `docs/runs/LONG_preregistration.json` before these runs. Seeds [21, 22, 23, 24, 25, 26, 27, 28], 90 simulated days each. Run on 2026-12-11 (Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Python 3.13.18). Total wall time 334.5 s.

Outcomes are reported whatever they are. *Defect candidate* means the registered decision rule flagged something to investigate; it is not a verdict on its own.

| Measure | Result | Defect candidate |
|---|---|---|
| M1 relationship saturation | 0 saturated pairs on the last day | False |
| M2 resentment trend | 1 of 8 runs rising > 0.02/week over weeks 9-12 | False |
| M3 subsistence | 0 person-runs with flagged days; 0 with 3+ consecutive | False |
| M4 resources | well minimum 8536 L across runs | False |
| M5 activity stationarity | week 12 / week 4 events: 0.733-1.089 | False |
| M6 emergent counts | in every run: missed_greeting_interpreted, grievance_answered, identity_revised, took_seat, followed_story, read_sign, preference_changed, near_work_difficult, visited, answered_call, asked_companion, declined_talk; never: path_not_as_expected | descriptive |
| M7 imported infections | 6 of 8 runs (expected 5.06) | reported |
| M8 determinism | day-30 hash rerun in a new process: equal | False |

## Per-run summary

| Seed | Wall s | Events | Max resentment, last week | Well min L | Week 12 / week 4 |
|---|---|---|---|---|---|
| 21 | 100.0 | 184423 | 0.36 | 8781 | 0.81 |
| 22 | 106.9 | 190213 | 0.472 | 8948 | 0.733 |
| 23 | 107.8 | 203895 | 0.639 | 8699 | 0.763 |
| 24 | 118.0 | 206905 | 0.538 | 9338 | 1.018 |
| 25 | 109.8 | 201716 | 0.569 | 8975 | 1.089 |
| 26 | 85.1 | 166525 | 0.515 | 9924 | 0.76 |
| 27 | 85.7 | 168203 | 0.381 | 8585 | 0.93 |
| 28 | 79.7 | 162607 | 0.695 | 8536 | 1.046 |

## Emergent event counts per run

| Kind | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | runs with any |
|---|---|---|---|---|---|---|---|---|---|
| missed_greeting_interpreted | 236 | 309 | 259 | 317 | 273 | 190 | 141 | 197 | 8 |
| grievance_answered | 123 | 130 | 124 | 103 | 119 | 103 | 78 | 106 | 8 |
| identity_revised | 56 | 87 | 108 | 137 | 107 | 55 | 49 | 49 | 8 |
| infection | 2 | 9 | 7 | 0 | 0 | 10 | 8 | 9 | 6 |
| help_given | 0 | 6 | 5 | 0 | 0 | 4 | 4 | 3 | 5 |
| help_offered | 0 | 6 | 7 | 0 | 0 | 9 | 5 | 3 | 5 |
| help_declined | 0 | 0 | 2 | 0 | 0 | 5 | 1 | 1 | 4 |
| glasses_made | 1 | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 6 |
| lens_order_answer | 1 | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 6 |
| took_seat | 107 | 242 | 185 | 203 | 153 | 113 | 157 | 68 | 8 |
| followed_story | 107 | 242 | 185 | 203 | 153 | 113 | 157 | 68 | 8 |
| read_sign | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 8 |
| path_not_as_expected | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| habit_changed | 3 | 4 | 2 | 4 | 4 | 0 | 1 | 4 | 7 |
| preference_changed | 7 | 16 | 12 | 17 | 8 | 10 | 9 | 6 | 8 |
| near_work_difficult | 4 | 6 | 7 | 8 | 7 | 1 | 3 | 2 | 8 |
| felt_unwell | 17 | 141 | 69 | 0 | 0 | 138 | 87 | 102 | 6 |
| visited | 1896 | 1085 | 952 | 482 | 586 | 3013 | 3383 | 3331 | 8 |
| answered_call | 141 | 139 | 156 | 175 | 163 | 104 | 87 | 94 | 8 |
| asked_companion | 70 | 98 | 122 | 138 | 116 | 59 | 62 | 67 | 8 |
| declined_talk | 1234 | 1219 | 1153 | 1170 | 1265 | 1084 | 1022 | 1105 | 8 |

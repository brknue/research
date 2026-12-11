# Long ordinary runs (pre-registered)

Registered in `docs/runs/LONG_preregistration.json` before these runs. Seeds [21, 22, 23, 24, 25, 26, 27, 28], 90 simulated days each. Run on 2026-12-11 (Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Python 3.13.18). Total wall time 310.2 s.

Outcomes are reported whatever they are. *Defect candidate* means the registered decision rule flagged something to investigate; it is not a verdict on its own.

| Measure | Result | Defect candidate |
|---|---|---|
| M1 relationship saturation | 0 saturated pairs on the last day | False |
| M2 resentment trend | 2 of 8 runs rising > 0.02/week over weeks 9-12 | False |
| M3 subsistence | 0 person-runs with flagged days; 0 with 3+ consecutive | False |
| M4 resources | well minimum 8534 L across runs | False |
| M5 activity stationarity | week 12 / week 4 events: 0.706-1.092 | False |
| M6 emergent counts | in every run: missed_greeting_interpreted, grievance_answered, identity_revised, took_seat, followed_story, read_sign, preference_changed, near_work_difficult, visited, answered_call, asked_companion, declined_talk; never: path_not_as_expected | descriptive |
| M7 imported infections | 6 of 8 runs (expected 5.06) | reported |
| M8 determinism | day-30 hash rerun in a new process: equal | False |

## Per-run summary

| Seed | Wall s | Events | Max resentment, last week | Well min L | Week 12 / week 4 |
|---|---|---|---|---|---|
| 21 | 88.3 | 187593 | 0.432 | 8803 | 0.72 |
| 22 | 102.9 | 193703 | 0.556 | 8936 | 0.706 |
| 23 | 102.9 | 196836 | 0.524 | 8691 | 0.722 |
| 24 | 114.4 | 206806 | 0.612 | 9336 | 0.991 |
| 25 | 108.1 | 202931 | 0.652 | 8975 | 1.049 |
| 26 | 87.5 | 173584 | 0.612 | 9924 | 0.877 |
| 27 | 82.6 | 169005 | 0.603 | 8597 | 0.889 |
| 28 | 75.2 | 160072 | 0.517 | 8534 | 1.092 |

## Emergent event counts per run

| Kind | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | runs with any |
|---|---|---|---|---|---|---|---|---|---|
| missed_greeting_interpreted | 252 | 269 | 313 | 296 | 295 | 176 | 226 | 149 | 8 |
| grievance_answered | 120 | 126 | 149 | 136 | 123 | 96 | 120 | 74 | 8 |
| identity_revised | 68 | 88 | 94 | 93 | 100 | 50 | 61 | 45 | 8 |
| infection | 9 | 9 | 9 | 0 | 0 | 8 | 7 | 9 | 6 |
| help_given | 6 | 4 | 7 | 0 | 0 | 8 | 4 | 3 | 6 |
| help_offered | 8 | 5 | 10 | 0 | 0 | 11 | 6 | 6 | 6 |
| help_declined | 2 | 1 | 4 | 0 | 0 | 4 | 2 | 3 | 6 |
| glasses_made | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 1 | 7 |
| lens_order_answer | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 1 | 7 |
| took_seat | 188 | 209 | 257 | 276 | 218 | 77 | 148 | 75 | 8 |
| followed_story | 188 | 209 | 257 | 276 | 218 | 77 | 148 | 75 | 8 |
| read_sign | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 8 |
| path_not_as_expected | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| habit_changed | 1 | 0 | 1 | 2 | 2 | 1 | 1 | 1 | 7 |
| preference_changed | 10 | 12 | 12 | 11 | 9 | 5 | 8 | 4 | 8 |
| near_work_difficult | 8 | 3 | 4 | 5 | 4 | 6 | 2 | 5 | 8 |
| felt_unwell | 55 | 75 | 106 | 0 | 0 | 90 | 81 | 134 | 6 |
| visited | 1648 | 1121 | 989 | 485 | 559 | 2906 | 3186 | 4107 | 8 |
| answered_call | 126 | 141 | 149 | 156 | 156 | 105 | 107 | 93 | 8 |
| asked_companion | 85 | 107 | 113 | 104 | 104 | 62 | 63 | 56 | 8 |
| declined_talk | 1210 | 1190 | 1156 | 1265 | 1256 | 1040 | 1013 | 1008 | 8 |

# Long ordinary runs (pre-registered)

Registered in `docs/runs/LONG_preregistration.json` before these runs. Seeds [21, 22, 23, 24, 25, 26, 27, 28], 90 simulated days each. Run on 2026-12-11 (Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Python 3.13.18). Total wall time 312.7 s.

Outcomes are reported whatever they are. *Defect candidate* means the registered decision rule flagged something to investigate; it is not a verdict on its own.

| Measure | Result | Defect candidate |
|---|---|---|
| M1 relationship saturation | 0 saturated pairs on the last day | False |
| M2 resentment trend | 2 of 8 runs rising > 0.02/week over weeks 9-12 | False |
| M3 subsistence | 0 person-runs with flagged days; 0 with 3+ consecutive | False |
| M4 resources | well minimum 8536 L across runs | False |
| M5 activity stationarity | week 12 / week 4 events: 0.669-0.985 | False |
| M6 emergent counts | in every run: missed_greeting_interpreted, grievance_answered, identity_revised, glasses_made, lens_order_answer, took_seat, followed_story, read_sign, preference_changed, near_work_difficult, visited, answered_call, asked_companion, declined_talk; never: path_not_as_expected | descriptive |
| M7 imported infections | 6 of 8 runs (expected 5.06) | reported |
| M8 determinism | day-30 hash rerun in a new process: equal | False |

## Per-run summary

| Seed | Wall s | Events | Max resentment, last week | Well min L | Week 12 / week 4 |
|---|---|---|---|---|---|
| 21 | 87.3 | 179617 | 0.293 | 8803 | 0.758 |
| 22 | 99.4 | 203418 | 0.461 | 8948 | 0.845 |
| 23 | 101.6 | 195349 | 0.46 | 8691 | 0.669 |
| 24 | 104.8 | 203530 | 0.611 | 9324 | 0.929 |
| 25 | 108.9 | 208792 | 0.533 | 8975 | 0.985 |
| 26 | 100.7 | 198886 | 0.564 | 9924 | 0.974 |
| 27 | 79.6 | 168052 | 0.501 | 8597 | 0.956 |
| 28 | 78.9 | 168133 | 0.488 | 8536 | 0.975 |

## Emergent event counts per run

| Kind | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | runs with any |
|---|---|---|---|---|---|---|---|---|---|
| missed_greeting_interpreted | 176 | 199 | 299 | 375 | 286 | 193 | 163 | 170 | 8 |
| grievance_answered | 71 | 79 | 127 | 143 | 120 | 74 | 92 | 95 | 8 |
| identity_revised | 70 | 92 | 87 | 92 | 112 | 85 | 66 | 50 | 8 |
| infection | 10 | 7 | 9 | 0 | 0 | 1 | 10 | 10 | 6 |
| help_given | 7 | 6 | 5 | 0 | 0 | 1 | 3 | 1 | 6 |
| help_offered | 9 | 7 | 6 | 0 | 0 | 1 | 4 | 3 | 6 |
| help_declined | 2 | 1 | 1 | 0 | 0 | 0 | 2 | 2 | 5 |
| glasses_made | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 8 |
| lens_order_answer | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 8 |
| took_seat | 106 | 296 | 190 | 243 | 205 | 192 | 143 | 100 | 8 |
| followed_story | 106 | 296 | 190 | 243 | 205 | 192 | 143 | 100 | 8 |
| read_sign | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 8 |
| path_not_as_expected | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| habit_changed | 1 | 0 | 2 | 2 | 2 | 1 | 3 | 6 | 7 |
| preference_changed | 6 | 10 | 8 | 12 | 10 | 12 | 6 | 7 | 8 |
| near_work_difficult | 7 | 5 | 3 | 9 | 3 | 4 | 3 | 5 | 8 |
| felt_unwell | 108 | 81 | 75 | 0 | 0 | 16 | 126 | 129 | 6 |
| visited | 2336 | 931 | 847 | 505 | 509 | 1054 | 3689 | 3313 | 8 |
| answered_call | 117 | 130 | 148 | 178 | 156 | 143 | 112 | 115 | 8 |
| asked_companion | 80 | 115 | 115 | 98 | 145 | 101 | 74 | 55 | 8 |
| declined_talk | 1101 | 1029 | 1256 | 1465 | 1133 | 1059 | 1065 | 978 | 8 |

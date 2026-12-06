# Long ordinary runs (pre-registered)

Registered in `docs/runs/LONG_preregistration.json` before these runs. Seeds [21, 22, 23, 24, 25, 26, 27, 28], 90 simulated days each. Run on 2026-12-06 (Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Python 3.13.18). Total wall time 184.5 s.

Outcomes are reported whatever they are. *Defect candidate* means the registered decision rule flagged something to investigate; it is not a verdict on its own.

| Measure | Result | Defect candidate |
|---|---|---|
| M1 relationship saturation | 0 saturated pairs on the last day | False |
| M2 resentment trend | 1 of 8 runs rising > 0.02/week over weeks 9-12 | False |
| M3 subsistence | 0 person-runs with flagged days; 0 with 3+ consecutive | False |
| M4 resources | well minimum 8532 L across runs | False |
| M5 activity stationarity | week 12 / week 4 events: 0.774-1.063 | False |
| M6 emergent counts | in every run: missed_greeting_interpreted, grievance_answered, identity_revised, took_seat, followed_story, read_sign, preference_changed, visited, answered_call, asked_companion, declined_talk; never: glasses_made, lens_order_answer, path_not_as_expected, near_work_difficult | descriptive |
| M7 imported infections | 6 of 8 runs (expected 5.06) | reported |
| M8 determinism | day-30 hash rerun in a new process: equal | False |

## Per-run summary

| Seed | Wall s | Events | Max resentment, last week | Well min L | Week 12 / week 4 |
|---|---|---|---|---|---|
| 21 | 73.9 | 154824 | 0.437 | 8803 | 0.828 |
| 22 | 83.4 | 170684 | 0.5 | 8948 | 0.832 |
| 23 | 82.8 | 166672 | 0.505 | 8701 | 0.774 |
| 24 | 81.3 | 173549 | 0.549 | 9348 | 1.063 |
| 25 | 85.1 | 170796 | 0.58 | 8975 | 1.004 |
| 26 | 69.1 | 155531 | 0.54 | 9924 | 0.877 |
| 27 | 63.6 | 147868 | 0.635 | 8597 | 0.818 |
| 28 | 66.4 | 146781 | 0.484 | 8532 | 0.921 |

## Emergent event counts per run

| Kind | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | runs with any |
|---|---|---|---|---|---|---|---|---|---|
| missed_greeting_interpreted | 237 | 173 | 182 | 164 | 197 | 111 | 137 | 135 | 8 |
| grievance_answered | 133 | 92 | 95 | 85 | 111 | 53 | 76 | 67 | 8 |
| identity_revised | 78 | 85 | 77 | 96 | 98 | 73 | 56 | 53 | 8 |
| infection | 10 | 3 | 4 | 0 | 0 | 4 | 7 | 9 | 6 |
| help_given | 3 | 1 | 1 | 0 | 0 | 2 | 3 | 3 | 6 |
| help_offered | 3 | 1 | 2 | 0 | 0 | 2 | 5 | 4 | 6 |
| help_declined | 1 | 0 | 1 | 0 | 0 | 0 | 3 | 2 | 4 |
| glasses_made | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| lens_order_answer | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| took_seat | 241 | 339 | 265 | 385 | 180 | 175 | 183 | 211 | 8 |
| followed_story | 241 | 339 | 265 | 385 | 180 | 175 | 183 | 211 | 8 |
| read_sign | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 8 |
| path_not_as_expected | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| habit_changed | 0 | 1 | 2 | 5 | 1 | 4 | 2 | 1 | 7 |
| preference_changed | 15 | 19 | 11 | 20 | 12 | 8 | 8 | 12 | 8 |
| near_work_difficult | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| felt_unwell | 143 | 43 | 40 | 0 | 0 | 46 | 78 | 109 | 6 |
| visited | 1267 | 683 | 754 | 492 | 398 | 1661 | 2531 | 2143 | 8 |
| answered_call | 144 | 153 | 129 | 142 | 163 | 136 | 119 | 117 | 8 |
| asked_companion | 101 | 114 | 106 | 133 | 123 | 93 | 72 | 68 | 8 |
| declined_talk | 1320 | 1160 | 1146 | 1067 | 1323 | 1004 | 874 | 1032 | 8 |

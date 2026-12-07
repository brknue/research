# Long ordinary runs (pre-registered)

Registered in `docs/runs/LONG_preregistration.json` before these runs. Seeds [21, 22, 23, 24, 25, 26, 27, 28], 90 simulated days each. Run on 2026-12-07 (Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Python 3.13.18). Total wall time 330.4 s.

Outcomes are reported whatever they are. *Defect candidate* means the registered decision rule flagged something to investigate; it is not a verdict on its own.

| Measure | Result | Defect candidate |
|---|---|---|
| M1 relationship saturation | 0 saturated pairs on the last day | False |
| M2 resentment trend | 4 of 8 runs rising > 0.02/week over weeks 9-12 | False |
| M3 subsistence | 0 person-runs with flagged days; 0 with 3+ consecutive | False |
| M4 resources | well minimum 8522 L across runs | False |
| M5 activity stationarity | week 12 / week 4 events: 0.746-0.997 | False |
| M6 emergent counts | in every run: missed_greeting_interpreted, grievance_answered, identity_revised, took_seat, followed_story, read_sign, preference_changed, near_work_difficult, visited, answered_call, asked_companion, declined_talk; never: glasses_made, lens_order_answer, path_not_as_expected | descriptive |
| M7 imported infections | 6 of 8 runs (expected 5.06) | reported |
| M8 determinism | day-30 hash rerun in a new process: equal | False |

## Per-run summary

| Seed | Wall s | Events | Max resentment, last week | Well min L | Week 12 / week 4 |
|---|---|---|---|---|---|
| 21 | 105.9 | 172661 | 0.451 | 8803 | 0.746 |
| 22 | 109.1 | 175625 | 0.477 | 8948 | 0.815 |
| 23 | 110.9 | 179613 | 0.733 | 8711 | 0.864 |
| 24 | 103.2 | 180527 | 0.573 | 9334 | 0.997 |
| 25 | 103.7 | 181300 | 0.653 | 8975 | 0.948 |
| 26 | 90.2 | 164015 | 0.439 | 9924 | 0.835 |
| 27 | 79.7 | 152787 | 0.533 | 8587 | 0.851 |
| 28 | 88.6 | 167725 | 0.498 | 8522 | 0.86 |

## Emergent event counts per run

| Kind | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | runs with any |
|---|---|---|---|---|---|---|---|---|---|
| missed_greeting_interpreted | 203 | 206 | 278 | 223 | 274 | 165 | 156 | 153 | 8 |
| grievance_answered | 111 | 93 | 121 | 91 | 132 | 80 | 88 | 74 | 8 |
| identity_revised | 70 | 109 | 125 | 120 | 90 | 70 | 66 | 92 | 8 |
| infection | 9 | 7 | 1 | 0 | 0 | 9 | 9 | 9 | 6 |
| help_given | 1 | 5 | 0 | 0 | 0 | 0 | 4 | 3 | 4 |
| help_offered | 1 | 5 | 0 | 0 | 0 | 0 | 5 | 3 | 4 |
| help_declined | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 1 |
| glasses_made | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| lens_order_answer | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| took_seat | 96 | 163 | 138 | 345 | 50 | 147 | 156 | 97 | 8 |
| followed_story | 96 | 163 | 138 | 345 | 50 | 147 | 156 | 97 | 8 |
| read_sign | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 8 |
| path_not_as_expected | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| habit_changed | 5 | 1 | 0 | 3 | 2 | 1 | 1 | 3 | 7 |
| preference_changed | 6 | 9 | 8 | 20 | 6 | 8 | 7 | 6 | 8 |
| near_work_difficult | 5 | 5 | 6 | 4 | 6 | 6 | 2 | 7 | 8 |
| felt_unwell | 80 | 98 | 14 | 0 | 0 | 130 | 96 | 117 | 6 |
| visited | 971 | 697 | 512 | 388 | 376 | 1583 | 2387 | 1593 | 8 |
| answered_call | 154 | 173 | 217 | 158 | 154 | 135 | 106 | 159 | 8 |
| asked_companion | 97 | 115 | 120 | 133 | 106 | 109 | 70 | 99 | 8 |
| declined_talk | 1185 | 1319 | 1407 | 1360 | 1415 | 1135 | 1023 | 1072 | 8 |

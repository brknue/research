# Long ordinary runs (pre-registered)

Registered in `docs/runs/LONG_preregistration.json` before these runs. Seeds [21, 22, 23, 24, 25, 26, 27, 28], 90 simulated days each. Run on 2026-12-11 (Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Python 3.13.18). Total wall time 322.3 s.

Outcomes are reported whatever they are. *Defect candidate* means the registered decision rule flagged something to investigate; it is not a verdict on its own.

| Measure | Result | Defect candidate |
|---|---|---|
| M1 relationship saturation | 0 saturated pairs on the last day | False |
| M2 resentment trend | 1 of 8 runs rising > 0.02/week over weeks 9-12 | False |
| M3 subsistence | 0 person-runs with flagged days; 0 with 3+ consecutive | False |
| M4 resources | well minimum 8534 L across runs | False |
| M5 activity stationarity | week 12 / week 4 events: 0.712-1.256 | False |
| M6 emergent counts | in every run: missed_greeting_interpreted, grievance_answered, identity_revised, took_seat, followed_story, read_sign, preference_changed, near_work_difficult, visited, answered_call, asked_companion, declined_talk; never: path_not_as_expected | descriptive |
| M7 imported infections | 6 of 8 runs (expected 5.06) | reported |
| M8 determinism | day-30 hash rerun in a new process: equal | False |

## Per-run summary

| Seed | Wall s | Events | Max resentment, last week | Well min L | Week 12 / week 4 |
|---|---|---|---|---|---|
| 21 | 94.3 | 181118 | 0.368 | 8803 | 0.714 |
| 22 | 107.6 | 195421 | 0.39 | 8948 | 0.712 |
| 23 | 110.5 | 201758 | 0.411 | 8711 | 0.897 |
| 24 | 111.7 | 206793 | 0.425 | 9338 | 1.019 |
| 25 | 109.2 | 201466 | 0.583 | 8975 | 1.005 |
| 26 | 90.5 | 169285 | 0.677 | 9924 | 0.877 |
| 27 | 83.6 | 166524 | 0.475 | 8583 | 0.793 |
| 28 | 75.1 | 155673 | 0.605 | 8534 | 1.256 |

## Emergent event counts per run

| Kind | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | runs with any |
|---|---|---|---|---|---|---|---|---|---|
| missed_greeting_interpreted | 182 | 232 | 210 | 214 | 312 | 192 | 190 | 125 | 8 |
| grievance_answered | 90 | 107 | 110 | 96 | 128 | 82 | 94 | 62 | 8 |
| identity_revised | 61 | 86 | 94 | 131 | 86 | 66 | 71 | 54 | 8 |
| infection | 10 | 8 | 7 | 0 | 0 | 8 | 9 | 10 | 6 |
| help_given | 5 | 4 | 3 | 0 | 0 | 7 | 4 | 1 | 6 |
| help_offered | 7 | 8 | 3 | 0 | 0 | 9 | 5 | 3 | 6 |
| help_declined | 2 | 4 | 0 | 0 | 0 | 2 | 2 | 2 | 5 |
| glasses_made | 1 | 0 | 0 | 1 | 0 | 1 | 0 | 1 | 4 |
| lens_order_answer | 1 | 0 | 0 | 1 | 0 | 1 | 0 | 1 | 4 |
| took_seat | 221 | 286 | 72 | 324 | 222 | 75 | 50 | 96 | 8 |
| followed_story | 221 | 286 | 72 | 324 | 222 | 75 | 50 | 96 | 8 |
| read_sign | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 8 |
| path_not_as_expected | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| habit_changed | 0 | 1 | 1 | 9 | 3 | 1 | 2 | 3 | 7 |
| preference_changed | 10 | 16 | 7 | 20 | 12 | 7 | 6 | 7 | 8 |
| near_work_difficult | 6 | 2 | 2 | 8 | 2 | 7 | 2 | 5 | 8 |
| felt_unwell | 144 | 115 | 31 | 0 | 0 | 108 | 97 | 131 | 6 |
| visited | 2409 | 1083 | 912 | 541 | 569 | 2991 | 3305 | 4125 | 8 |
| answered_call | 113 | 149 | 159 | 148 | 164 | 102 | 109 | 94 | 8 |
| asked_companion | 75 | 99 | 96 | 140 | 88 | 68 | 83 | 60 | 8 |
| declined_talk | 1067 | 1083 | 985 | 1080 | 1220 | 1030 | 1033 | 987 | 8 |

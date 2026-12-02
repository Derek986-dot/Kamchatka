# hgs test & benchmark report

- date: 2026-12-02 01:23:17, python 3.12.16, Windows-10-10.0.19045-SP0
- solver: `native/hgs/build/hgs.exe`

## (a) Tiny instances vs brute-force optimum

| seed | tasks | veh | optimum | solver | gap | result |
|---|---|---|---|---|---|---|
| 1 | 6 | 1 | 2790.1562 | 2790.1562 | 0.0000% | PASS |
| 2 | 7 | 1 | 198386.0105 | 198386.0105 | 0.0000% | PASS |
| 3 | 8 | 2 | 4595.7079 | 4595.7079 | 0.0000% | PASS |
| 4 | 7 | 1 | 5571.0302 | 5571.0302 | 0.0000% | PASS |
| 5 | 6 | 2 | 136003.9189 | 136003.9189 | 0.0000% | PASS |
| 6 | 7 | 1 | 2649.0754 | 2649.0754 | 0.0000% | PASS |
| 7 | 5 | 2 | 93611.4414 | 93611.4414 | 0.0000% | PASS |
| 8 | 8 | 1 | 17026.7509 | 17026.7509 | 0.0000% | PASS |
| 9 | 8 | 1 | 138874.1743 | 138874.1743 | 0.0000% | PASS |
| 10 | 7 | 1 | 194428.8515 | 194428.8515 | 0.0000% | PASS |

Mean gap 0.00000%, max gap 0.00000%, optimal on 10/10.

## (b) Validity and (c) improvement over baselines

| case | tasks | veh | tl(s) | wall(s) | solver | greedy | random | vs greedy | vs random | result |
|---|---|---|---|---|---|---|---|---|---|---|
| small30-plow | 30 | 3 | 2 | 2.0 | 23475.7 | 567352.7 | 1172345.0 | 95.86% | 98.00% | PASS |
| small30-mixed+ready+dl | 30 | 3 | 2 | 2.0 | 367766.7 | 1417306.3 | 2350898.0 | 74.05% | 84.36% | PASS |
| m100-plow-rgg | 100 | 5 | 3 | 3.0 | 119965.8 | 7256914.2 | 12634438.0 | 98.35% | 99.05% | PASS |
| m100-mixed+ready+dl | 100 | 5 | 3 | 3.0 | 265697.7 | 6918370.2 | 11440018.4 | 96.16% | 97.68% | PASS |
| m300-mixed+ready | 300 | 10 | 5 | 5.1 | 1066043.2 | 34653824.2 | 58460591.4 | 96.92% | 98.18% | PASS |

## (d) Determinism (same seed twice)

| run | total | result |
|---|---|---|
| seed 7 #1 | 367766.7254 | |
| seed 7 #2 | 367766.7254 | IDENTICAL |
| seed 8 | 368366.2106 | (info: different seed) |

Result: PASS

## (e) Scaling: objective vs time limit

| size | tasks | tl(s) | wall(s) | objective | vs greedy | result |
|---|---|---|---|---|---|---|
| m300 | 300 | 1 | 1.1 | 1305664.2 | 96.23% | PASS |
| m300 | 300 | 3 | 3.1 | 1108149.7 | 96.80% | PASS |

## (f) Infeasible case (tasks with no compatible class)

Added tasks [30, 31] with no compatible class: unassigned=[30, 31] status=infeasible -> **PASS** 

## (g) Malformed instances: clean errors instead of crashes

| case | result | detail |
|---|---|---|
| flat numeric matrix | PASS |  |
| string matrix | PASS |  |
| negative nb_close/nb_elite | PASS |  |
| pop_min overflow (clamped) | PASS |  |
| time_limit_s below start | PASS |  |
| --help | PASS | exit 0 |
| --version | PASS | exit 0 |

## Summary

**ALL TESTS PASSED**

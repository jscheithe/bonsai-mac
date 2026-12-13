# 2026-12-04-1540-m1pro-16g-parson-json-pointer-multi-long

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 4h25m wall clock
- bonsai 0.3.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 412 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 10 (1 failed); tasks done: 10/10
- tool calls: 160 (4 errors)
- tokens processed: 131,525 in (+3,471,792 from cache), 70,556 out; peak context 43,318
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 12m51s in total, 1m17s per session
- generation speed: 5.5 tokens/s on average
- memory: wired peak 12.2 GB, available at least 0.8 GB, swap +0.2 GB (peak 0.6 GB in use), model server footprint 3.0 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 15:40 | T0 | done | 33m18s | 16 | 32.9K  33% | 5.7 | 11.1 GB |  | 5m11s |
| 02 | 16:13 | T1 | done | 9m26s | 9 | 24.2K  24% | 6.0 | 11.2 GB |  | 55s |
| 03 | 16:23 | T2 | done | 29m58s | 14 | 35.6K  36% | 5.4 | 11.2 GB |  | 53s |
| 04 | 16:53 | T3 | done | 28m55s | 17 (2✗) | 32.6K  33% | 5.5 | 11.2 GB |  | 52s |
| 05 | 17:22 | T4 | done | 55m16s | 27 (2✗) | 43.3K  44% | 5.1 | 12.2 GB | +0.2 | 41s |
| 06 | 18:17 | T5 | done | 30m53s | 14 | 34.4K  34% | 5.5 | 11.5 GB |  | 51s |
| 07 | 18:48 | T6 | done | 20m22s | 16 | 36.4K  36% | 5.3 | 12.1 GB | +0.1 | 52s |
| 08 | 19:08 | T7 | done | 21m11s | 21 | 34.0K  34% | 5.5 | 11.2 GB |  | 52s |
| 09 | 19:30 | T8 | done | 29m33s | 19 | 39.0K  39% | 5.2 | 11.2 GB |  | 51s |
| 10 | 19:59 | T9 | done | 6m22s | 7 | 24.7K  25% | 6.0 | 11.1 GB |  | 49s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

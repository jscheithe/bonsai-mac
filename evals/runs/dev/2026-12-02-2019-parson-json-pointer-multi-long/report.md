# 2026-12-02-2019-parson-json-pointer-multi-long

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 13h53m wall clock
- bonsai 0.2.0, kilo 7.8.32, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 412 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 12 (3 failed); tasks done: 11/11
- tool calls: 289 (25 errors)
- tokens processed: 305,587 in (+10,248,356 from cache), 184,012 out; peak context 88,211
- compactions: 0
- sessions ended at full context: 1
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 13m22s in total, 1m06s per session
- generation speed: 5.1 tokens/s on average
- memory: wired peak 12.8 GB, available at least 0.6 GB, swap +4.4 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|
| 01 | T0 | done | 37m38s | 14 | 35.9K  36% | 5.3 | 12.8 GB | +4.4 | 5m27s |
| 02 | T1 | done | 6m53s | 8 | 23.4K  23% | 6.0 | 12.2 GB | +2.7 | 44s |
| 03 | T2 | done | 51m11s | 20 | 42.0K  42% | 5.2 | 12.3 GB | +3.4 | 47s |
| 04 | T3 | done | 3h03m | 35 (2✗) | 70.0K  71% | 4.4 | 12.6 GB |  | 41s |
| 05 | T4 | context full | 3h22m | 61 (11✗) | 88.2K  89% | 4.3 | 12.1 GB | +0.5 | 44s |
| 06 | T4 | done | 3h11m | 58 (10✗) | 85.5K  87% | 4.0 | 12.1 GB | +2.7 | 38s |
| 07 | T5 | done | 19m08s | 14 | 33.5K  34% | 5.5 | 12.1 GB |  | 49s |
| 08 | T6 | done | 19m37s | 12 | 35.0K  35% | 5.5 | 12.1 GB |  | 39s |
| 09 | T7 | done | 18m35s | 12 | 31.7K  32% | 5.6 | 12.1 GB | +4.0 | 46s |
| 10 | T8 | done | 38m10s | 21 | 41.2K  41% | 5.2 | 12.2 GB | +2.0 | 36s |
| 11 | T9 | done | 57m02s | 26 (2✗) | 47.3K  48% | 5.0 | 12.1 GB |  | 43s |
| 12 | T10 | done | 6m44s | 8 | 26.0K  26% | 5.8 | 12.0 GB |  | 43s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-04-0307-m1pro-16g-parson-json-pointer-multi-max

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-max` (128K, q4_0 KV, variant high)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 5h15m wall clock
- bonsai 0.3.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 419 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 10 (1 failed); tasks done: 10/10
- tool calls: 183 (8 errors)
- tokens processed: 171,083 in (+4,417,897 from cache), 78,445 out; peak context 50,776
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 16m32s in total, 1m39s per session
- generation speed: 5.4 tokens/s on average
- memory: wired peak 12.7 GB, available at least 0.6 GB, swap +0.2 GB (peak 1.2 GB in use), model server footprint 3.6 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 03:08 | T0 | done | 36m04s | 18 | 38.7K  29% | 5.6 | 12.0 GB | +0.2 | 5m00s |
| 02 | 03:44 | T1 | done | 5m52s | 7 | 23.2K  17% | 5.9 | 12.0 GB |  | 44s |
| 03 | 03:50 | T2 | done | 24m28s | 16 | 32.8K  24% | 5.5 | 12.0 GB |  | 51s |
| 04 | 04:14 | T3 | done | 20m47s | 19 (1✗) | 31.9K  24% | 5.5 | 11.9 GB |  | 52s |
| 05 | 04:35 | T4 | done | 1h15m | 29 (7✗) | 50.8K  38% | 4.8 | 12.1 GB | +0.2 | 52s |
| 06 | 05:51 | T5 | done | 48m07s | 29 | 46.3K  35% | 5.0 | 12.1 GB |  | 5m02s |
| 07 | 06:39 | T6 | done | 24m07s | 16 | 34.9K  26% | 5.4 | 12.0 GB |  | 37s |
| 08 | 07:03 | T7 | done | 44m24s | 25 | 50.3K  38% | 4.8 | 12.3 GB |  | 47s |
| 09 | 07:48 | T8 | done | 26m18s | 13 | 34.9K  26% | 5.4 | 12.7 GB | +0.2 | 53s |
| 10 | 08:14 | T9 | done | 8m56s | 11 | 26.9K  20% | 5.7 | 12.2 GB |  | 49s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-04-1122-m1pro-16g-parson-json-pointer-multi-long

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant medium)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 4h17m wall clock
- bonsai 0.3.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 402 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 9 (0 failed); tasks done: 9/9
- tool calls: 153 (2 errors)
- tokens processed: 138,308 in (+3,675,681 from cache), 64,289 out; peak context 54,886
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 15m42s in total, 1m44s per session
- generation speed: 5.6 tokens/s on average
- memory: wired peak 12.0 GB, available at least 0.8 GB, swap +0.3 GB (peak 0.5 GB in use), model server footprint 3.0 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 11:22 | T0 | done | 26m40s | 16 | 30.1K  30% | 5.9 | 11.6 GB | +0.3 | 5m03s |
| 02 | 11:49 | T1 | done | 5m20s | 8 | 22.7K  23% | 6.0 | 11.2 GB |  | 49s |
| 03 | 11:55 | T2 | done | 20m42s | 9 | 29.2K  29% | 5.7 | 11.2 GB |  | 51s |
| 04 | 12:15 | T3 | done | 23m50s | 17 | 32.9K  33% | 5.5 | 12.0 GB | +0.2 | 41s |
| 05 | 12:39 | T4 | done | 22m44s | 18 | 33.1K  33% | 5.5 | 11.7 GB |  | 50s |
| 06 | 13:02 | T5 | done | 1h30m | 32 (1✗) | 54.9K  55% | 4.7 | 11.6 GB | +0.1 | 48s |
| 07 | 14:32 | T6 | done | 17m28s | 12 | 28.3K  28% | 5.8 | 11.1 GB |  | 4m59s |
| 08 | 14:50 | T7 | done | 43m32s | 32 (1✗) | 45.1K  45% | 5.0 | 11.3 GB |  | 48s |
| 09 | 15:33 | T8 | done | 5m52s | 9 | 24.4K  24% | 5.9 | 11.1 GB |  | 51s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

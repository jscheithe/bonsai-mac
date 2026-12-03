# 2026-12-02-1411-parson-array-find-multi-long

- problem: `parson-array-find` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 2h24m wall clock
- bonsai 0.2.0, kilo 7.8.32, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 390 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 9 (1 failed); tasks done: 9/9
- tool calls: 114 (2 errors)
- tokens processed: 76,226 in, 38,828 out; peak context 40,495
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 6m39s in total, 44s per session
- generation speed: 5.8 tokens/s on average
- memory: wired peak 12.2 GB, available at least 0.7 GB, swap +3.3 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|
| 01 | T0 | done | 28m04s | 20 | 34.2K  34% | 5.7 | 11.9 GB | +0.6 | 44s |
| 02 | T1 | done | 6m41s | 8 | 22.5K  22% | 6.1 | 11.9 GB |  | 45s |
| 03 | T2 | done | 15m44s | 15 (1✗) | 28.5K  29% | 5.8 | 11.9 GB | +1.2 | 44s |
| 04 | T3 | done | 18m13s | 14 (1✗) | 30.2K  30% | 5.7 | 12.0 GB | +2.1 | 42s |
| 05 | T4 | done | 8m48s | 9 | 24.3K  24% | 6.0 | 11.9 GB |  | 44s |
| 06 | T5 | done | 8m48s | 9 | 24.8K  25% | 5.9 | 12.1 GB |  | 43s |
| 07 | T6 | done | 11m01s | 9 | 25.9K  26% | 5.9 | 12.2 GB | +0.9 | 44s |
| 08 | T7 | done | 40m57s | 24 | 40.5K  41% | 5.4 | 12.1 GB | +3.3 | 37s |
| 09 | T8 | done | 5m23s | 6 | 23.1K  23% | 6.0 | 11.8 GB |  | 53s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

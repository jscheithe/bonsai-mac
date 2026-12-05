# 2026-12-04-2006-m1pro-16g-parson-json-pointer-multi-fast

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 4h13m wall clock
- bonsai 0.3.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 435 |
| hidden pointer tests | FAIL (exit 1) | pointer tests: 42 passed, 2 failed |

## Numbers

- sessions: 13 (4 failed); tasks done: 10/10
- tool calls: 212 (8 errors)
- tokens processed: 221,007 in (+4,639,747 from cache), 81,319 out; peak context 44,152
- compactions: 0
- sessions ended at full context: 3
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 13m03s in total, 1m00s per session
- generation speed: 7.6 tokens/s on average
- memory: wired peak 12.8 GB, available at least 0.6 GB, swap +0.3 GB (peak 1.4 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Fri 20:06 | T0 | done | 26m58s | 21 | 37.0K  75% | 7.8 | 12.2 GB | +0.3 | 5m00s |
| 02 | Fri 20:33 | T1 | done | 5m39s | 8 | 24.0K  48% | 7.9 | 12.2 GB |  | 43s |
| 03 | Fri 20:39 | T2 | done | 21m21s | 19 | 34.0K  69% | 7.6 | 12.2 GB |  | 35s |
| 04 | Fri 21:00 | T3 | context full | 36m54s | 26 (5✗) | 44.1K  89% | 7.4 | 12.2 GB |  | 42s |
| 05 | Fri 21:37 | T3 | done | 6m47s | 10 | 26.5K  53% | 7.8 | 12.1 GB |  | 36s |
| 06 | Fri 21:44 | T4 | context full | 28m32s | 19 (1✗) | 43.0K  87% | 7.5 | 12.2 GB |  | 44s |
| 07 | Fri 22:13 | T4 | done | 12m09s | 11 | 31.3K  63% | 7.7 | 12.2 GB |  | 43s |
| 08 | Fri 22:25 | T5 | context full | 31m14s | 25 (2✗) | 44.2K  89% | 7.4 | 12.7 GB | +0.3 | 41s |
| 09 | Fri 22:56 | T5 | done | 13m18s | 14 | 31.2K  63% | 7.7 | 12.7 GB |  | 39s |
| 10 | Fri 23:10 | T6 | done | 14m17s | 17 | 33.1K  67% | 7.6 | 12.8 GB | +0.1 | 38s |
| 11 | Fri 23:24 | T7 | done | 20m41s | 15 | 37.6K  76% | 7.5 | 12.8 GB | +0.3 | 37s |
| 12 | Fri 23:45 | T8 | done | 29m02s | 19 | 35.0K  71% | 7.6 | 12.6 GB |  | 44s |
| 13 | Sat 00:14 | T9 | done | 6m10s | 8 | 26.0K  52% | 7.8 | 12.6 GB |  | 35s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-03-2252-m1pro-16g-parson-json-pointer-multi-long

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 4h15m wall clock
- bonsai 0.3.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 410 |
| hidden pointer tests | FAIL (exit 1) | pointer tests: 43 passed, 1 failed |

## Numbers

- sessions: 13 (0 failed); tasks done: 13/13
- tool calls: 173 (1 errors)
- tokens processed: 204,277 in (+3,507,351 from cache), 60,079 out; peak context 39,677
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 14m23s in total, 1m06s per session
- generation speed: 5.5 tokens/s on average
- memory: wired peak 12.0 GB, available at least 0.7 GB, swap +0.5 GB (peak 1.3 GB in use), model server footprint 2.9 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Thu 22:52 | T0 | done | 39m25s | 13 | 36.0K  36% | 5.6 | 11.8 GB | +0.2 | 4m50s |
| 02 | Thu 23:32 | T1 | done | 6m50s | 9 | 24.3K  24% | 5.9 | 11.6 GB |  | 45s |
| 03 | Thu 23:38 | T2 | done | 12m22s | 10 | 27.9K  28% | 5.7 | 12.0 GB | +0.5 | 53s |
| 04 | Thu 23:51 | T3 | done | 23m04s | 13 | 29.9K  30% | 5.6 | 11.5 GB |  | 48s |
| 05 | Fri 00:14 | T4 | done | 26m59s | 21 (1✗) | 36.8K  37% | 5.3 | 11.8 GB |  | 46s |
| 06 | Fri 00:41 | T5 | done | 28m15s | 17 | 38.3K  38% | 5.3 | 11.3 GB |  | 47s |
| 07 | Fri 01:09 | T6 | done | 17m51s | 17 | 35.3K  35% | 5.4 | 11.2 GB |  | 46s |
| 08 | Fri 01:27 | T7 | done | 12m51s | 10 | 31.5K  32% | 5.5 | 11.2 GB |  | 47s |
| 09 | Fri 01:40 | T8 | done | 12m22s | 12 | 30.5K  30% | 5.6 | 11.3 GB |  | 48s |
| 10 | Fri 01:52 | T9 | done | 12m54s | 13 | 31.7K  32% | 5.5 | 11.2 GB |  | 47s |
| 11 | Fri 02:05 | T10 | done | 19m19s | 14 | 35.1K  35% | 5.5 | 11.2 GB |  | 49s |
| 12 | Fri 02:25 | T11 | done | 36m34s | 18 | 39.7K  40% | 5.2 | 11.3 GB |  | 47s |
| 13 | Fri 03:01 | T12 | done | 5m37s | 6 | 25.7K  26% | 5.8 | 11.2 GB |  | 46s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

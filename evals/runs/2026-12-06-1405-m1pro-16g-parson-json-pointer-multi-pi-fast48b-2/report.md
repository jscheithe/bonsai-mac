# 2026-12-06-1405-m1pro-16g-parson-json-pointer-multi-pi-fast48b-2

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast48b` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 3h56m wall clock
- bonsai 0.3.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 475 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 11 (0 failed); tasks done: 10/10
- tool calls: 197 (7 errors)
- tokens processed: 162,520 in (+3,102,831 from cache), 88,931 out; peak context 39,444
- compactions: 0
- sessions ended at full context: 1
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 5m49s in total, 31s per session
- generation speed: 8.2 tokens/s on average
- model time: 3.1 h generating (88,931 tokens at 8.0 t/s), 50 min reading prompts (162,520 tokens) over 174 requests
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.1, 24–32K 7.7, 32–40K 7.4
- memory: wired peak 13.3 GB, available at least 0.5 GB, swap +0.9 GB (peak 1.8 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: dbg, dbg.c, parson.c, parson.h, tests.c
- **outside the allowed files:** dbg, dbg.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 14:05 | T0 | done | 22m57s | 17 | 25.5K  51% | 8.2 | 13.2 GB | +0.9 | 1m17s |
| 02 | 14:28 | T1 | done | 4m21s | 8 | 10.6K  21% | 8.5 | 13.2 GB | +0.2 | 23s |
| 03 | 14:33 | T2 | done | 39m24s | 23 (1✗) | 33.1K  67% | 7.9 | 13.3 GB |  | 21s |
| 04 | 15:12 | T3 | done | 39m37s | 31 (4✗) | 33.7K  68% | 8.0 | 12.8 GB |  | 20s |
| 05 | 15:52 | T4 | done | 19m05s | 19 | 22.3K  45% | 8.3 | 12.4 GB |  | 21s |
| 06 | 16:11 | T5 | done | 14m35s | 14 | 20.5K  41% | 8.4 | 12.4 GB |  | 20s |
| 07 | 16:25 | T6 | done | 9m08s | 12 | 16.5K  33% | 8.5 | 12.8 GB | +0.2 | 21s |
| 08 | 16:34 | T7 | done | 27m35s | 22 | 30.3K  61% | 8.0 | 13.3 GB | +0.8 | 22s |
| 09 | 17:02 | T8 | context full | 42m24s | 29 (2✗) | 39.4K  80% | 7.8 | 13.1 GB |  | 22s |
| 10 | 17:44 | T8 | done | 13m10s | 15 | 17.9K  36% | 8.4 | 12.8 GB | +0.1 | 1m15s |
| 11 | 17:58 | T9 | done | 3m49s | 7 | 11.8K  24% | 8.6 | 12.8 GB |  | 22s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

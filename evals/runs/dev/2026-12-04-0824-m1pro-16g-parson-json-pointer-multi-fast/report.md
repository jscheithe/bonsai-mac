# 2026-12-04-0824-m1pro-16g-parson-json-pointer-multi-fast

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 2h04m wall clock
- bonsai 0.3.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 371 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 9 (1 failed); tasks done: 8/14
- tool calls: 119 (0 errors)
- tokens processed: 123,016 in (+2,250,906 from cache), 38,229 out; peak context 38,748
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 10m42s in total, 1m11s per session
- generation speed: 7.7 tokens/s on average
- memory: wired peak 13.3 GB, available at least 0.5 GB, swap +0.8 GB (peak 1.9 GB in use), model server footprint 4.1 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 08:24 | T0 | done | 24m23s | 16 | 34.3K  69% | 7.8 | 12.8 GB | +0.8 | 4m57s |
| 02 | 08:48 | T1 | done | 5m09s | 8 | 23.7K  48% | 7.9 | 12.8 GB |  | 42s |
| 03 | 08:53 | T2 | done | 10m05s | 9 | 26.8K  54% | 7.8 | 12.8 GB | +0.5 | 42s |
| 04 | 09:04 | T3 | done | 11m58s | 17 | 28.8K  58% | 7.7 | 13.1 GB | +0.6 | 38s |
| 05 | 09:16 | T4 | done | 11m03s | 10 | 28.7K  58% | 7.7 | 13.1 GB |  | 43s |
| 06 | 09:27 | T5 | done | 16m17s | 15 | 33.4K  67% | 7.6 | 13.3 GB | +0.3 | 45s |
| 07 | 09:43 | T6 | done | 20m46s | 18 | 38.7K  78% | 7.4 | 13.1 GB | +0.2 | 45s |
| 08 | 10:04 | T7 | done | 16m28s | 17 | 36.2K  73% | 7.5 | 13.0 GB | +0.3 | 42s |
| 09 | 10:20 | T8 | interrupted | 8m02s | 9 | 29.8K  60% | 7.8 | 13.1 GB | +0.3 | 44s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

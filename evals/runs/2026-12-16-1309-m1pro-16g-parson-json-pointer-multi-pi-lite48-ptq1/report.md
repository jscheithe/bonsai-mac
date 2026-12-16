# 2026-12-16-1309-m1pro-16g-parson-json-pointer-multi-pi-lite48-ptq1

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-lite48-ptq1` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 1h42m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 410 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 5 (0 failed); tasks done: 5/5
- tool calls: 107 (0 errors)
- tokens processed: 83,133 in (+1,440,054 from cache), 54,285 out; peak context 34,701
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 2m20s in total, 28s per session
- generation speed: 12.8 tokens/s on average
- model time: 1.2 h generating (54,285 tokens at 12.4 t/s), 29 min reading prompts (83,133 tokens) over 87 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.2, 16–24K 12.4, 24–32K 11.5, 32–40K 11.0
- thinking: 93% of the generated text was reasoning; 7 of 87 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.5 GB, available at least 1.3 GB, swap +0.0 GB (peak 0.5 GB in use), model server footprint 4.3 GB, worst pressure normal
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 13:09 | T0 | done | 17m07s | 20 | 23.7K  48% | 13.0 | 11.0 GB |  | 1m25s |
| 02 | 13:26 | T1 | done | 36m47s | 35 | 34.7K  70% | 12.0 | 11.2 GB |  | 15s |
| 03 | 14:03 | T2 | done | 11m18s | 14 | 17.4K  35% | 13.1 | 11.5 GB |  | 12s |
| 04 | 14:14 | T3 | done | 29m39s | 25 | 31.9K  64% | 12.3 | 10.9 GB |  | 14s |
| 05 | 14:44 | T4 | done | 7m35s | 13 | 15.1K  30% | 13.4 | 10.7 GB |  | 12s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

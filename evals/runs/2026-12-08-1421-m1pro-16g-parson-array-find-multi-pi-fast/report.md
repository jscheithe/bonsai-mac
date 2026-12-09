# 2026-12-08-1421-m1pro-16g-parson-array-find-multi-pi-fast

- problem: `parson-array-find` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 39m43s wall clock
- bonsai 0.5.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 378 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 4 (0 failed); tasks done: 4/4
- tool calls: 54 (0 errors)
- tokens processed: 31,221 in (+339,298 from cache), 15,503 out; peak context 16,102
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 2m23s in total, 35s per session
- generation speed: 8.6 tokens/s on average
- model time: 30 min generating (15,503 tokens at 8.5 t/s), 9 min reading prompts (31,221 tokens) over 38 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5
- thinking: 84% of the generated text was reasoning; 1 of 38 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.5 GB, available at least 0.8 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 4.1 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 14:22 | T0 | done | 14m41s | 16 | 15.8K  32% | 8.6 | 12.4 GB |  | 1m18s |
| 02 | 14:36 | T1 | done | 8m06s | 13 | 11.7K  23% | 8.7 | 12.3 GB |  | 21s |
| 03 | 14:44 | T2 | done | 12m48s | 16 | 16.1K  32% | 8.5 | 12.5 GB |  | 21s |
| 04 | 14:57 | T3 | done | 3m43s | 9 | 9.1K  18% | 8.7 | 12.2 GB |  | 21s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

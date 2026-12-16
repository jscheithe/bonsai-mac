# 2026-12-16-0435-m1pro-16g-parson-json-pointer-multi-pi-fast-pq2

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast-pq2` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 1h54m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 417 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 5 (0 failed); tasks done: 5/5
- tool calls: 124 (3 errors)
- tokens processed: 111,245 in (+1,747,036 from cache), 62,062 out; peak context 36,171
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 2m15s in total, 27s per session
- generation speed: 13.3 tokens/s on average
- model time: 1.4 h generating (62,062 tokens at 12.7 t/s), 32 min reading prompts (111,245 tokens) over 100 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 14.1, 16–24K 13.1, 24–32K 12.2, 32–40K 11.5
- thinking: 94% of the generated text was reasoning; 11 of 100 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.0 GB, available at least 1.1 GB, swap +0.0 GB (peak 0.9 GB in use), model server footprint 4.3 GB, worst pressure normal
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 04:35 | T0 | done | 15m28s | 17 | 23.3K  47% | 13.8 | 12.0 GB |  | 1m11s |
| 02 | 04:51 | T1 | done | 38m35s | 35 (2✗) | 35.5K  72% | 12.7 | 12.0 GB |  | 15s |
| 03 | 05:29 | T2 | done | 14m45s | 20 | 20.7K  42% | 13.8 | 12.0 GB |  | 16s |
| 04 | 05:44 | T3 | done | 33m23s | 34 | 36.2K  73% | 12.8 | 12.0 GB |  | 16s |
| 05 | 06:17 | T4 | done | 11m48s | 18 (1✗) | 21.6K  44% | 13.5 | 12.0 GB |  | 15s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

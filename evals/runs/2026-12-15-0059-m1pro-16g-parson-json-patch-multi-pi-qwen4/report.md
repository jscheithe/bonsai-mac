# 2026-12-15-0059-m1pro-16g-parson-json-patch-multi-pi-qwen4

- problem: `parson-json-patch` (multi-session), model `bonsai/bonsai-qwen4` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 1h48m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 595 |
| hidden patch tests | pass | patch tests: 124 passed, 0 failed |

## Numbers

- sessions: 10 (0 failed); tasks done: 10/10
- tool calls: 192 (0 errors)
- tokens processed: 132,310 in (+2,645,926 from cache), 82,461 out; peak context 34,187
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 3m19s in total, 19s per session
- generation speed: 16.6 tokens/s on average
- model time: 1.3 h generating (82,461 tokens at 17.3 t/s), 29 min reading prompts (132,310 tokens) over 162 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 16.9, 16–24K 17.4, 24–32K 17.3, 32–40K 18.2
- thinking: 91% of the generated text was reasoning; 5 of 162 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.0 GB, available at least 0.9 GB, swap +0.0 GB (peak 0.5 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 00:59 | T0 | done | 12m07s | 14 | 23.1K  47% | 17.5 | 12.0 GB |  | 1m07s |
| 02 | 01:11 | T1 | done | 5m39s | 17 | 16.1K  32% | 16.5 | 12.0 GB |  | 14s |
| 03 | 01:17 | T2 | done | 8m33s | 26 | 17.8K  36% | 16.9 | 12.0 GB |  | 14s |
| 04 | 01:25 | T3 | done | 9m41s | 15 | 20.5K  41% | 17.1 | 12.0 GB |  | 11s |
| 05 | 01:35 | T4 | done | 10m10s | 19 | 24.5K  49% | 16.4 | 12.0 GB |  | 13s |
| 06 | 01:45 | T5 | done | 15m01s | 26 | 33.5K  68% | 16.9 | 12.0 GB |  | 14s |
| 07 | 02:00 | T6 | done | 6m24s | 15 | 18.7K  37% | 16.4 | 12.0 GB |  | 13s |
| 08 | 02:07 | T7 | done | 16m44s | 24 | 32.9K  66% | 15.2 | 12.0 GB |  | 20s |
| 09 | 02:23 | T8 | done | 15m48s | 18 | 34.2K  69% | 17.7 | 12.0 GB |  | 13s |
| 10 | 02:39 | T9 | done | 8m38s | 18 | 22.6K  45% | 15.9 | 12.0 GB |  | 14s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

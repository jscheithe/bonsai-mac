# 2026-12-14-0745-m1pro-16g-parson-array-find-multi-long

- problem: `parson-array-find` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- harness: kilo
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 1h00m wall clock
- bonsai 0.6.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 384 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 4 (0 failed); tasks done: 4/4
- tool calls: 59 (1 errors)
- tokens processed: 45,381 in (+552,106 from cache), 17,745 out; peak context 26,829
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 4m12s in total, 1m03s per session
- generation speed: 6.8 tokens/s on average
- model time: 46 min generating (17,745 tokens at 6.4 t/s), 56 min reading prompts (45,381 tokens) over 40 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 7.3, 16–24K 6.2, 24–32K 5.7
- thinking: 89% of the generated text was reasoning; 1 of 40 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.7 GB, available at least 0.6 GB, swap +1.0 GB (peak 4.0 GB in use), model server footprint 2.8 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 08:46 | T0 | done | 25m30s | 18 | 26.8K  27% | 6.6 | 12.7 GB | +1.0 | 2m05s |
| 02 | 09:11 | T1 | done | 16m57s | 22 (1✗) | 23.0K  23% | 6.5 | 12.7 GB | +0.4 | 45s |
| 03 | 09:28 | T2 | done | 14m14s | 12 | 19.5K  19% | 6.8 | 12.4 GB | +0.6 | 37s |
| 04 | 09:42 | T3 | done | 3m41s | 7 | 11.1K  11% | 7.2 | 11.9 GB |  | 44s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-08-1513-m1pro-16g-parson-array-find-multi-pi-lite

- problem: `parson-array-find` (multi-session), model `bonsai/bonsai-lite` (48K, q4_0 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 45m38s wall clock
- bonsai 0.5.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 379 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 3 (0 failed); tasks done: 3/3
- tool calls: 50 (0 errors)
- tokens processed: 25,301 in (+362,942 from cache), 15,734 out; peak context 20,348
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 2m02s in total, 40s per session
- generation speed: 7.2 tokens/s on average
- model time: 38 min generating (15,734 tokens at 6.9 t/s), 7 min reading prompts (25,301 tokens) over 35 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 7.1, 16–24K 6.3
- thinking: 90% of the generated text was reasoning; 1 of 35 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.4 GB, available at least 1.0 GB, swap +0.3 GB (peak 0.7 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 15:13 | T0 | done | 14m45s | 11 | 14.5K  29% | 7.4 | 11.4 GB | +0.2 | 1m15s |
| 02 | 15:28 | T1 | done | 7m49s | 13 | 11.1K  22% | 7.4 | 10.8 GB |  | 24s |
| 03 | 15:35 | T2 | done | 23m00s | 26 | 20.3K  41% | 6.9 | 11.3 GB | +0.3 | 23s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-08-1847-m1pro-16g-parson-json-pointer-multi-pi-fast

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 2h10m wall clock
- bonsai 0.5.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 403 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 7 (0 failed); tasks done: 7/7
- tool calls: 125 (4 errors)
- tokens processed: 70,007 in (+1,690,383 from cache), 53,637 out; peak context 33,728
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 4m06s in total, 35s per session
- generation speed: 8.4 tokens/s on average
- model time: 1.8 h generating (53,637 tokens at 8.2 t/s), 21 min reading prompts (70,007 tokens) over 109 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.1, 24–32K 7.7, 32–40K 7.5
- thinking: 91% of the generated text was reasoning; 4 of 109 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 13.0 GB, available at least 0.5 GB, swap +0.2 GB (peak 0.6 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 18:47 | T0 | done | 21m31s | 17 | 21.2K  43% | 8.4 | 12.8 GB | +0.2 | 1m40s |
| 02 | 19:09 | T1 | done | 3m44s | 8 | 9.1K  18% | 8.7 | 12.5 GB |  | 24s |
| 03 | 19:13 | T2 | done | 42m54s | 36 (2✗) | 33.7K  68% | 7.9 | 12.5 GB |  | 21s |
| 04 | 19:56 | T3 | done | 22m43s | 18 (2✗) | 23.2K  47% | 8.3 | 13.0 GB |  | 26s |
| 05 | 20:18 | T4 | done | 21m22s | 22 | 23.1K  46% | 8.3 | 12.7 GB |  | 24s |
| 06 | 20:40 | T5 | done | 14m16s | 17 | 19.0K  38% | 8.4 | 12.6 GB |  | 26s |
| 07 | 20:54 | T6 | done | 4m03s | 7 | 9.6K  19% | 8.7 | 12.4 GB |  | 24s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

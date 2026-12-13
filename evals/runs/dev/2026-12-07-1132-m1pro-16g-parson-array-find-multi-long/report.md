# 2026-12-07-1132-m1pro-16g-parson-array-find-multi-long

- problem: `parson-array-find` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- harness: kilo
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 2h15m wall clock
- bonsai 0.3.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 414 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 10 (0 failed); tasks done: 10/10
- tool calls: 119 (1 errors)
- tokens processed: 86,653 in (+2,088,372 from cache), 35,369 out; peak context 40,380
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 8m24s in total, 50s per session
- generation speed: 5.8 tokens/s on average
- model time: 1.8 h generating (35,369 tokens at 5.6 t/s), 29 min reading prompts (86,653 tokens) over 90 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 6.6, 16–24K 6.1, 24–32K 5.6, 32–40K 4.9, 40–48K 4.7
- thinking: 88% of the generated text was reasoning; 2 of 90 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.7 GB, available at least 1.1 GB, swap +0.2 GB (peak 0.9 GB in use), model server footprint 3.0 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 11:32 | T0 | done | 39m53s | 25 (1✗) | 40.4K  41% | 5.5 | 11.6 GB | +0.2 | 49s |
| 02 | 12:12 | T1 | done | 5m12s | 8 | 22.2K  22% | 6.0 | 11.3 GB |  | 41s |
| 03 | 12:17 | T2 | done | 8m43s | 11 | 24.6K  25% | 5.9 | 11.3 GB |  | 52s |
| 04 | 12:26 | T3 | done | 12m13s | 15 | 28.1K  28% | 5.8 | 11.2 GB |  | 49s |
| 05 | 12:38 | T4 | done | 12m51s | 9 | 25.7K  26% | 5.9 | 11.6 GB |  | 51s |
| 06 | 12:51 | T5 | done | 12m43s | 10 | 26.8K  27% | 5.8 | 11.7 GB |  | 55s |
| 07 | 13:04 | T6 | done | 7m54s | 10 | 25.6K  26% | 5.9 | 11.5 GB |  | 47s |
| 08 | 13:12 | T7 | done | 10m44s | 10 | 26.2K  26% | 5.9 | 11.5 GB |  | 52s |
| 09 | 13:23 | T8 | done | 17m29s | 12 | 30.8K  31% | 5.7 | 11.7 GB | +0.1 | 53s |
| 10 | 13:40 | T9 | done | 7m06s | 9 | 24.4K  24% | 5.9 | 11.3 GB |  | 51s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

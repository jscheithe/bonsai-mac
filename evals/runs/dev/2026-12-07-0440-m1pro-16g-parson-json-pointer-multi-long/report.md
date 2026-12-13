# 2026-12-07-0440-m1pro-16g-parson-json-pointer-multi-long

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- harness: kilo
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 6h51m wall clock
- bonsai 0.3.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 394 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 9 (0 failed); tasks done: 9/9
- tool calls: 182 (9 errors)
- tokens processed: 174,143 in (+6,054,490 from cache), 96,535 out; peak context 84,449
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 20m08s in total, 2m14s per session
- generation speed: 5.4 tokens/s on average
- model time: 5.8 h generating (96,535 tokens at 4.6 t/s), 1.0 h reading prompts (174,143 tokens) over 153 requests; tools ran 1 min
- generation speed by context (t/s): 0–16K 6.6, 16–24K 6.2, 24–32K 5.5, 32–40K 5.1, 40–48K 4.6, 48–64K 4.0, 64–96K 3.3
- thinking: 94% of the generated text was reasoning; 9 of 153 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.2 GB, available at least 0.8 GB, swap +0.4 GB (peak 0.9 GB in use), model server footprint 3.1 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 04:41 | T0 | done | 29m41s | 11 | 31.9K  32% | 5.8 | 11.2 GB |  | 5m06s |
| 02 | 05:10 | T1 | done | 6m10s | 8 | 22.8K  23% | 6.0 | 11.2 GB |  | 51s |
| 03 | 05:17 | T2 | done | 15m20s | 12 | 29.5K  29% | 5.7 | 11.2 GB |  | 55s |
| 04 | 05:32 | T3 | done | 31m00s | 14 | 33.9K  34% | 5.5 | 11.3 GB |  | 43s |
| 05 | 06:03 | T4 | done | 1h24m | 32 (4✗) | 52.3K  53% | 5.0 | 11.3 GB |  | 51s |
| 06 | 07:27 | T5 | done | 3h08m | 64 (5✗) | 84.4K  85% | 4.0 | 12.1 GB | +0.4 | 5m01s |
| 07 | 10:36 | T6 | done | 28m45s | 15 | 36.4K  37% | 5.4 | 11.6 GB |  | 4m56s |
| 08 | 11:05 | T7 | done | 21m18s | 19 | 33.6K  34% | 5.4 | 12.2 GB | +0.2 | 50s |
| 09 | 11:26 | T8 | done | 5m12s | 7 | 23.9K  24% | 5.9 | 11.5 GB |  | 51s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

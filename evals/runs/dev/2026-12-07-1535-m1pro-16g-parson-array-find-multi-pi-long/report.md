# 2026-12-07-1535-m1pro-16g-parson-array-find-multi-pi-long

- problem: `parson-array-find` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 1h35m wall clock
- bonsai 0.4.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 441 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 8 (0 failed); tasks done: 8/8
- tool calls: 98 (2 errors)
- tokens processed: 61,438 in (+777,358 from cache), 31,979 out; peak context 21,042
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 4m06s in total, 30s per session
- generation speed: 7.3 tokens/s on average
- model time: 1.3 h generating (31,979 tokens at 6.9 t/s), 18 min reading prompts (61,438 tokens) over 77 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 7.2, 16–24K 6.3
- thinking: 86% of the generated text was reasoning; 2 of 77 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.2 GB, available at least 0.7 GB, swap +0.2 GB (peak 2.6 GB in use), model server footprint 3.0 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 15:35 | T0 | done | 26m44s | 16 | 21.0K  21% | 6.7 | 12.1 GB | +0.2 | 1m22s |
| 02 | 16:02 | T1 | done | 4m02s | 8 | 9.2K   9% | 7.7 | 11.5 GB |  | 23s |
| 03 | 16:06 | T2 | done | 8m08s | 12 | 13.0K  13% | 7.3 | 11.4 GB |  | 27s |
| 04 | 16:14 | T3 | done | 11m26s | 14 | 16.1K  16% | 7.1 | 12.2 GB | +0.2 | 22s |
| 05 | 16:25 | T4 | done | 9m50s | 11 | 13.1K  13% | 7.4 | 11.2 GB |  | 22s |
| 06 | 16:35 | T5 | done | 19m16s | 16 (1✗) | 18.1K  18% | 7.1 | 11.3 GB |  | 22s |
| 07 | 16:55 | T6 | done | 11m07s | 12 (1✗) | 13.7K  13% | 7.3 | 11.3 GB |  | 22s |
| 08 | 17:06 | T7 | done | 4m51s | 9 | 10.7K  10% | 7.5 | 11.3 GB |  | 22s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

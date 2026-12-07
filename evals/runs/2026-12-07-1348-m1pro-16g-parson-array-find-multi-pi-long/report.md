# 2026-12-07-1348-m1pro-16g-parson-array-find-multi-pi-long

- problem: `parson-array-find` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 29m05s wall clock
- bonsai 0.3.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 4 (0 failed); tasks done: 3/8
- tool calls: 39 (0 errors)
- tokens processed: 22,188 in (+225,419 from cache), 9,358 out; peak context 18,258
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 2m20s in total, 35s per session
- generation speed: 7.7 tokens/s on average
- model time: 22 min generating (9,358 tokens at 7.0 t/s), 6 min reading prompts (22,188 tokens) over 27 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 7.5, 16–24K 6.6
- thinking: 82% of the generated text was reasoning; 0 of 27 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.7 GB, available at least 1.2 GB, swap +0.0 GB (peak 0.9 GB in use), model server footprint 3.0 GB, worst pressure warn
- files changed: parson.c, parson.h

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 13:48 | T0 | done | 19m33s | 16 | 18.3K  18% | 7.2 | 11.2 GB |  | 1m13s |
| 02 | 14:07 | T1 | done | 3m08s | 9 | 8.6K   8% | 7.8 | 11.3 GB |  | 22s |
| 03 | 14:10 | T2 | done | 5m24s | 11 | 9.9K  10% | 7.6 | 11.2 GB |  | 21s |
| 04 | 14:16 | T3 | interrupted | 57s | 3 | 4.1K   4% | 8.1 | 11.7 GB |  | 23s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

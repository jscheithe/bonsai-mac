# 2026-12-10-2241-m1pro-16g-parson-array-find-multi-pi-fast

- problem: `parson-array-find` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 52m05s wall clock
- bonsai 0.5.1, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 383 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 4 (0 failed); tasks done: 4/4
- tool calls: 61 (1 errors)
- tokens processed: 35,085 in (+533,265 from cache), 20,957 out; peak context 22,005
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 2m33s in total, 38s per session
- generation speed: 8.5 tokens/s on average
- model time: 42 min generating (20,957 tokens at 8.4 t/s), 10 min reading prompts (35,085 tokens) over 49 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.1
- thinking: 88% of the generated text was reasoning; 2 of 49 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.7 GB, available at least 0.6 GB, swap +0.5 GB (peak 0.9 GB in use), model server footprint 4.1 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 22:41 | T0 | done | 22m14s | 15 | 22.0K  44% | 8.4 | 12.7 GB | +0.5 | 1m29s |
| 02 | 23:03 | T1 | done | 10m16s | 19 | 16.2K  32% | 8.5 | 12.5 GB | +0.2 | 21s |
| 03 | 23:14 | T2 | done | 7m55s | 12 | 12.8K  26% | 8.6 | 12.6 GB | +0.2 | 20s |
| 04 | 23:22 | T3 | done | 11m31s | 15 (1✗) | 14.9K  30% | 8.6 | 12.6 GB |  | 21s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

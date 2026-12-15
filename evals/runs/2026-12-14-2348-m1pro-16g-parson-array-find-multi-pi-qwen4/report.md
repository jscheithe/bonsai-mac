# 2026-12-14-2348-m1pro-16g-parson-array-find-multi-pi-qwen4

- problem: `parson-array-find` (multi-session), model `bonsai/bonsai-qwen4` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 12m54s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 393 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 4 (0 failed); tasks done: 4/4
- tool calls: 41 (0 errors)
- tokens processed: 23,016 in (+258,835 from cache), 9,159 out; peak context 12,405
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m27s in total, 21s per session
- generation speed: 18.7 tokens/s on average
- model time: 8 min generating (9,159 tokens at 19.1 t/s), 5 min reading prompts (23,016 tokens) over 34 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 19.1
- thinking: 72% of the generated text was reasoning; 0 of 34 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.2 GB, available at least 0.9 GB, swap +0.0 GB (peak 0.5 GB in use), model server footprint 1.8 GB, worst pressure normal
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 23:48 | T0 | done | 4m12s | 10 | 11.8K  24% | 21.4 | 12.2 GB |  | 49s |
| 02 | 23:52 | T1 | done | 3m59s | 16 | 12.4K  25% | 17.3 | 12.1 GB |  | 12s |
| 03 | 23:56 | T2 | done | 2m16s | 9 | 8.7K  17% | 17.5 | 12.1 GB |  | 12s |
| 04 | 23:59 | T3 | done | 2m18s | 6 | 9.5K  19% | 18.8 | 12.2 GB |  | 12s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

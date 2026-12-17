# 2026-12-16-2336-m1pro-16g-parson-array-find-multi-pi-qwen4-fast

- problem: `parson-array-find` (multi-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 16m43s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 389 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 3 (0 failed); tasks done: 3/3
- tool calls: 39 (0 errors)
- tokens processed: 28,332 in (+286,824 from cache), 10,815 out; peak context 13,840
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 2m39s in total, 53s per session
- generation speed: 17.2 tokens/s on average
- model time: 10 min generating (10,815 tokens at 17.3 t/s), 6 min reading prompts (28,332 tokens) over 35 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 17.3
- thinking: 81% of the generated text was reasoning; 0 of 35 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.1 GB, available at least 0.8 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 23:37 | T0 | done | 6m30s | 10 | 13.8K  28% | 16.6 | 12.1 GB |  | 56s |
| 02 | 23:43 | T1 | done | 4m21s | 16 | 11.9K  24% | 17.2 | 12.0 GB |  | 52s |
| 03 | 23:47 | T2 | done | 5m45s | 13 | 12.8K  26% | 17.9 | 12.1 GB |  | 50s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-16-1923-m1pro-16g-parson-array-find-multi-pi-mtp-qwen4

- problem: `parson-array-find` (multi-session), model `bonsai/bonsai-mtp-qwen4` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 24m30s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 382 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 5 (0 failed); tasks done: 5/5
- tool calls: 52 (0 errors)
- tokens processed: 46,129 in (+374,283 from cache), 12,569 out; peak context 15,434
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 4m40s in total, 56s per session
- generation speed: 15.7 tokens/s on average
- model time: 14 min generating (12,569 tokens at 15.1 t/s), 10 min reading prompts (46,129 tokens) over 46 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 15.1
- thinking: 76% of the generated text was reasoning; 0 of 46 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.8 GB, available at least 0.6 GB, swap +0.1 GB (peak 0.5 GB in use), model server footprint 2.2 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 19:23 | T0 | done | 7m03s | 9 | 14.1K  28% | 13.0 | 12.7 GB | +0.1 | 59s |
| 02 | 19:30 | T1 | done | 6m24s | 15 | 15.4K  31% | 16.3 | 12.8 GB |  | 56s |
| 03 | 19:36 | T2 | done | 3m19s | 8 | 8.9K  18% | 16.6 | 12.6 GB |  | 55s |
| 04 | 19:40 | T3 | done | 4m35s | 12 | 11.1K  22% | 16.3 | 12.6 GB |  | 53s |
| 05 | 19:44 | T4 | done | 2m59s | 8 | 9.1K  18% | 16.5 | 12.7 GB |  | 54s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

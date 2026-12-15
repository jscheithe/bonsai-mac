# 2026-12-15-0001-m1pro-16g-parson-json-pointer-multi-pi-qwen4

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-qwen4` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 57m48s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 446 |
| hidden pointer tests | FAIL (exit 1) | pointer tests: 43 passed, 1 failed |

## Numbers

- sessions: 7 (0 failed); tasks done: 7/7
- tool calls: 110 (1 errors)
- tokens processed: 68,170 in (+1,255,477 from cache), 45,803 out; peak context 29,277
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 2m11s in total, 18s per session
- generation speed: 17.4 tokens/s on average
- model time: 43 min generating (45,803 tokens at 17.8 t/s), 14 min reading prompts (68,170 tokens) over 95 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 18.1, 16–24K 17.4, 24–32K 17.9
- thinking: 90% of the generated text was reasoning; 3 of 95 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.2 GB, available at least 0.9 GB, swap +0.0 GB (peak 0.5 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 00:01 | T0 | done | 6m05s | 9 | 13.5K  27% | 19.5 | 12.2 GB |  | 50s |
| 02 | 00:07 | T1 | done | 6m49s | 17 | 18.7K  38% | 17.9 | 12.2 GB |  | 14s |
| 03 | 00:14 | T2 | done | 9m24s | 18 (1✗) | 19.1K  38% | 16.9 | 12.2 GB |  | 12s |
| 04 | 00:23 | T3 | done | 7m09s | 16 | 17.3K  35% | 17.1 | 12.2 GB |  | 11s |
| 05 | 00:30 | T4 | done | 14m59s | 23 | 29.3K  59% | 17.2 | 12.0 GB |  | 13s |
| 06 | 00:45 | T5 | done | 10m25s | 16 | 23.1K  47% | 16.8 | 12.0 GB |  | 14s |
| 07 | 00:56 | T6 | done | 2m52s | 11 | 10.6K  21% | 16.4 | 12.0 GB |  | 14s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

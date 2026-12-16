# 2026-12-16-0647-m1pro-16g-parson-json-patch-multi-pi-fast-qwen4

- problem: `parson-json-patch` (multi-session), model `bonsai/bonsai-fast-qwen4` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 50m44s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | FAIL (exit 1) | Tests failed: 1 |
| hidden patch tests | FAIL (exit 1) | patch tests: 100 passed, 24 failed |

## Numbers

- sessions: 5 (0 failed); tasks done: 4/9
- tool calls: 102 (1 errors)
- tokens processed: 61,374 in (+1,433,043 from cache), 42,022 out; peak context 27,762
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m32s in total, 18s per session
- generation speed: 18.0 tokens/s on average
- model time: 38 min generating (42,022 tokens at 18.3 t/s), 11 min reading prompts (61,374 tokens) over 93 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 18.1, 16–24K 18.6, 24–32K 17.7
- thinking: 92% of the generated text was reasoning; 1 of 93 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.8 GB, available at least 0.6 GB, swap +0.0 GB (peak 0.4 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 06:48 | T0 | done | 7m01s | 13 | 17.5K  35% | 18.6 | 12.5 GB |  | 42s |
| 02 | 06:55 | T1 | done | 11m32s | 21 | 27.0K  54% | 17.8 | 12.5 GB |  | 13s |
| 03 | 07:06 | T2 | done | 9m55s | 27 (1✗) | 21.8K  44% | 18.4 | 12.5 GB |  | 11s |
| 04 | 07:16 | T3 | done | 9m18s | 17 | 22.0K  44% | 18.0 | 12.5 GB |  | 12s |
| 05 | 07:25 | T4 | interrupted | 12m46s | 24 | 27.8K  56% | 17.0 | 12.8 GB |  | 11s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

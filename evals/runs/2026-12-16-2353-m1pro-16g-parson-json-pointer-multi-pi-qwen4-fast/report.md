# 2026-12-16-2353-m1pro-16g-parson-json-pointer-multi-pi-qwen4-fast

- problem: `parson-json-pointer` (multi-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 53m03s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 482 |
| hidden pointer tests | FAIL (exit 1) | pointer tests: 43 passed, 1 failed |

## Numbers

- sessions: 6 (0 failed); tasks done: 6/6
- tool calls: 97 (2 errors)
- tokens processed: 79,320 in (+1,141,801 from cache), 35,363 out; peak context 23,579
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 5m28s in total, 54s per session
- generation speed: 16.5 tokens/s on average
- model time: 35 min generating (35,363 tokens at 16.9 t/s), 18 min reading prompts (79,320 tokens) over 90 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 16.6, 16–24K 17.2
- thinking: 91% of the generated text was reasoning; 1 of 90 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.2 GB, available at least 0.7 GB, swap +0.1 GB (peak 0.3 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Wed 23:53 | T0 | done | 7m16s | 11 (1✗) | 14.2K  28% | 16.5 | 12.2 GB |  | 52s |
| 02 | Thu 00:01 | T1 | done | 10m43s | 24 (1✗) | 22.4K  45% | 16.8 | 12.2 GB |  | 56s |
| 03 | Thu 00:11 | T2 | done | 5m38s | 10 | 13.3K  26% | 15.4 | 12.2 GB |  | 57s |
| 04 | Thu 00:17 | T3 | done | 9m04s | 17 | 18.5K  37% | 17.1 | 12.0 GB |  | 55s |
| 05 | Thu 00:26 | T4 | done | 10m00s | 20 | 20.5K  41% | 15.6 | 12.0 GB |  | 52s |
| 06 | Thu 00:36 | T5 | done | 10m17s | 15 | 23.6K  47% | 17.6 | 12.0 GB |  | 53s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-19-0325-m1pro-16g-parson-json-patch-multi-pi-qwen4-fast

- problem: `parson-json-patch` (multi-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 4h07m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 590 |
| hidden patch tests | pass | patch tests: 124 passed, 0 failed |

## Numbers

- sessions: 10 (0 failed); tasks done: 7/7
- tool calls: 325 (16 errors)
- tokens processed: 297,428 in (+6,120,237 from cache), 154,152 out; peak context 43,703
- compactions: 0
- sessions ended at full context: 2
- session start-up (until the first answer, mostly prefill of the agent's prompt): 9m02s in total, 54s per session
- generation speed: 16.9 tokens/s on average
- model time: 2.5 h generating (154,152 tokens at 17.3 t/s), 1.1 h reading prompts (297,428 tokens) over 293 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 16.9, 16–24K 17.6, 24–32K 16.9, 32–40K 18.0, 40–48K 18.4
- thinking: 94% of the generated text was reasoning; 18 of 294 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.9 GB, available at least 0.7 GB, swap +0.1 GB (peak 0.3 GB in use), model server footprint 2.0 GB, worst pressure warn
- power (the whole Mac): peak 33 W, average 24 W, 98 Wh
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 03:25 | T0 | done | 8m27s | 15 (1✗) | 15.1K  30% | 16.1 | 11.8 GB |  | 55s |
| 02 | 03:34 | T1 | done | 30m08s | 50 (2✗) | 34.5K  70% | 15.4 | 11.8 GB |  | 55s |
| 03 | 04:04 | T2 | done | 21m04s | 32 | 31.2K  63% | 16.5 | 11.9 GB |  | 54s |
| 04 | 04:25 | T3 | done | 9m13s | 14 | 19.2K  39% | 17.1 | 11.8 GB |  | 54s |
| 05 | 04:34 | T4 | continues | 43m10s | 36 (1✗) | 36.2K  73% | 16.8 | 11.9 GB |  | 53s |
| 06 | 05:18 | T4 | context full | 45m33s | 53 (5✗) | 43.7K  88% | 17.9 | 11.8 GB |  | 54s |
| 07 | 06:03 | T4 | done | 15m23s | 28 (1✗) | 30.8K  62% | 16.5 | 11.8 GB |  | 55s |
| 08 | 06:18 | T5 | context full | 53m04s | 60 (6✗) | 43.5K  88% | 17.3 | 11.8 GB |  | 53s |
| 09 | 07:12 | T5 | done | 8m01s | 17 | 23.6K  48% | 18.5 | 11.8 GB |  | 52s |
| 10 | 07:20 | T6 | done | 13m37s | 20 | 30.8K  62% | 16.8 | 11.8 GB |  | 53s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

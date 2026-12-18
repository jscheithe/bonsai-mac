# 2026-12-18-0234-m1pro-16g-parson-json-patch-multi-pi-bonsai-fast

- problem: `parson-json-patch` (multi-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **stopped** (T4 is still not done 2 sessions after it was re-planned: split it in .bonsai/state.json, or the model can't do it), 6h09m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | FAIL (exit 1) | Tests failed: 21 |
| hidden patch tests | FAIL (exit 1) | patch tests: 108 passed, 16 failed |

## Numbers

- sessions: 9 (0 failed); tasks done: 4/12
- tool calls: 234 (8 errors)
- tokens processed: 358,375 in (+4,860,045 from cache), 165,682 out; peak context 44,006
- compactions: 0
- sessions ended at full context: 3
- session start-up (until the first answer, mostly prefill of the agent's prompt): 3m41s in total, 24s per session
- generation speed: 12.0 tokens/s on average
- model time: 4.0 h generating (165,682 tokens at 11.5 t/s), 2.1 h reading prompts (358,375 tokens) over 207 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.3, 16–24K 12.4, 24–32K 11.5, 32–40K 10.9, 40–48K 10.3
- thinking: 94% of the generated text was reasoning; 28 of 207 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.6 GB, available at least 1.1 GB, swap +0.0 GB (peak 0.3 GB in use), model server footprint 4.3 GB, worst pressure warn
- power (the whole Mac): peak 47 W, average 41 W, 250 Wh
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 02:34 | T0 | done | 19m04s | 12 | 24.0K  48% | 12.9 | 10.9 GB |  | 1m25s |
| 02 | 02:53 | T1 | done | 1h00m | 42 (2✗) | 42.5K  86% | 11.5 | 10.9 GB |  | 14s |
| 03 | 03:54 | T2 | done | 14m31s | 15 | 22.4K  45% | 12.6 | 10.8 GB |  | 10s |
| 04 | 04:08 | T3 | done | 34m46s | 21 | 35.0K  71% | 11.9 | 11.0 GB |  | 25s |
| 05 | 04:43 | T4 | context full | 52m01s | 33 (2✗) | 44.0K  89% | 11.6 | 10.9 GB |  | 14s |
| 06 | 05:35 | T4 | context full | 51m48s | 42 (2✗) | 43.9K  89% | 11.6 | 10.9 GB |  | 24s |
| 07 | 06:27 | T4 | context full | 54m11s | 35 (2✗) | 43.7K  88% | 11.6 | 11.0 GB |  | 16s |
| 08 | 07:21 | T4 | continues | 41m13s | 19 | 35.1K  71% | 12.0 | 11.6 GB |  | 14s |
| 09 | 08:02 | T4 | continues | 41m18s | 15 | 36.9K  75% | 12.2 | 11.0 GB |  | 14s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-18-1810-m1pro-16g-parson-json-patch-multi-pi-bonsai-fast

- problem: `parson-json-patch` (multi-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 6h29m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 639 |
| hidden patch tests | pass | patch tests: 124 passed, 0 failed |

## Numbers

- sessions: 10 (0 failed); tasks done: 7/7
- tool calls: 272 (11 errors)
- tokens processed: 361,548 in (+5,452,170 from cache), 176,093 out; peak context 43,854
- compactions: 0
- sessions ended at full context: 3
- session start-up (until the first answer, mostly prefill of the agent's prompt): 3m56s in total, 23s per session
- generation speed: 12.1 tokens/s on average
- model time: 4.3 h generating (176,093 tokens at 11.4 t/s), 2.2 h reading prompts (361,548 tokens) over 227 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.4, 16–24K 12.4, 24–32K 11.6, 32–40K 10.9, 40–48K 10.3
- thinking: 94% of the generated text was reasoning; 34 of 227 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.2 GB, available at least 1.0 GB, swap +0.1 GB (peak 0.1 GB in use), model server footprint 4.3 GB, worst pressure warn
- power (the whole Mac): peak 51 W, average 41 W, 265 Wh
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Fri 18:10 | T0 | done | 19m39s | 16 | 27.3K  55% | 12.7 | 10.8 GB |  | 1m26s |
| 02 | Fri 18:30 | T1 | done | 55m56s | 41 (3✗) | 39.9K  81% | 11.7 | 10.7 GB |  | 25s |
| 03 | Fri 19:26 | T2 | context full | 56m47s | 50 (3✗) | 43.9K  89% | 11.5 | 10.7 GB |  | 14s |
| 04 | Fri 20:22 | T2 | done | 14m01s | 18 | 25.9K  52% | 12.5 | 10.6 GB |  | 16s |
| 05 | Fri 20:37 | T3 | done | 54m31s | 45 | 42.8K  87% | 11.5 | 10.8 GB |  | 13s |
| 06 | Fri 21:31 | T4 | context full | 52m30s | 23 | 43.6K  88% | 12.2 | 10.7 GB |  | 15s |
| 07 | Fri 22:24 | T4 | done | 59m44s | 32 (4✗) | 42.0K  85% | 11.5 | 11.2 GB |  | 15s |
| 08 | Fri 23:23 | T5 | context full | 54m43s | 30 (1✗) | 43.7K  88% | 11.6 | 11.2 GB |  | 12s |
| 09 | Sat 00:18 | T5 | done | 16m37s | 9 | 34.5K  70% | 12.2 | 10.6 GB |  | 13s |
| 10 | Sat 00:35 | T6 | done | 4m29s | 8 | 12.6K  25% | 13.5 | 10.7 GB |  | 24s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

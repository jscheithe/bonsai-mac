# 2026-12-11-1919-m1pro-16g-parson-json-patch-multi-pi-fast

- problem: `parson-json-patch` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 7h11m wall clock
- bonsai 0.5.1, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 576 |
| hidden patch tests | FAIL (exit 1) | patch tests: 123 passed, 1 failed |

## Numbers

- sessions: 10 (0 failed); tasks done: 8/8
- tool calls: 258 (17 errors)
- tokens processed: 313,886 in (+4,935,718 from cache), 154,914 out; peak context 43,116
- compactions: 0
- sessions ended at full context: 2
- session start-up (until the first answer, mostly prefill of the agent's prompt): 5m59s in total, 35s per session
- generation speed: 8.1 tokens/s on average
- model time: 5.6 h generating (154,914 tokens at 7.7 t/s), 1.6 h reading prompts (313,886 tokens) over 219 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.6, 16–24K 8.1, 24–32K 7.7, 32–40K 7.4, 40–48K 7.1
- thinking: 94% of the generated text was reasoning; 20 of 219 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.9 GB, available at least 0.5 GB, swap +0.8 GB (peak 1.5 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Fri 19:19 | T0 | done | 23m42s | 17 (1✗) | 25.0K  50% | 8.3 | 12.5 GB | +0.8 | 1m36s |
| 02 | Fri 19:42 | T1 | done | 21m05s | 21 | 23.9K  48% | 8.2 | 12.5 GB | +0.6 | 21s |
| 03 | Fri 20:04 | T2 | done | 20m44s | 19 | 25.8K  52% | 8.2 | 12.5 GB |  | 21s |
| 04 | Fri 20:24 | T3 | context full | 1h08m | 41 (4✗) | 43.1K  87% | 7.7 | 12.5 GB | +0.3 | 37s |
| 05 | Fri 21:32 | T3 | done | 12m56s | 15 | 20.0K  40% | 8.3 | 12.4 GB |  | 39s |
| 06 | Fri 21:45 | T4 | context full | 1h26m | 32 (3✗) | 43.0K  87% | 7.9 | 12.9 GB |  | 22s |
| 07 | Fri 23:12 | T4 | done | 1h01m | 29 (4✗) | 39.2K  79% | 7.8 | 12.7 GB |  | 42s |
| 08 | Sat 00:13 | T5 | done | 1h05m | 41 (2✗) | 42.3K  86% | 7.7 | 12.6 GB | +0.2 | 37s |
| 09 | Sat 01:18 | T6 | done | 1h07m | 37 (3✗) | 37.3K  75% | 7.8 | 12.6 GB | +0.2 | 21s |
| 10 | Sat 02:26 | T7 | done | 4m10s | 6 | 11.5K  23% | 8.6 | 12.6 GB |  | 18s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

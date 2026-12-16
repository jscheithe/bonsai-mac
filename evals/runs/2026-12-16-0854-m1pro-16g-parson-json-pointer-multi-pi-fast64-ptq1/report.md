# 2026-12-16-0854-m1pro-16g-parson-json-pointer-multi-pi-fast64-ptq1

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast64-ptq1` (64K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 4h15m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 443 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 6 (0 failed); tasks done: 5/5
- tool calls: 199 (13 errors)
- tokens processed: 233,358 in (+4,728,382 from cache), 113,264 out; peak context 59,563
- compactions: 0
- sessions ended at full context: 1
- session start-up (until the first answer, mostly prefill of the agent's prompt): 3m44s in total, 37s per session
- generation speed: 12.1 tokens/s on average
- model time: 2.8 h generating (113,264 tokens at 11.2 t/s), 1.4 h reading prompts (233,358 tokens) over 176 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.4, 16–24K 12.4, 24–32K 11.6, 32–40K 10.8, 40–48K 10.2, 48–64K 9.6
- thinking: 94% of the generated text was reasoning; 13 of 176 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.4 GB, available at least 0.7 GB, swap +0.1 GB (peak 0.5 GB in use), model server footprint 5.3 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 08:54 | T0 | done | 15m45s | 17 | 26.0K  39% | 13.0 | 11.9 GB |  | 1m25s |
| 02 | 09:10 | T1 | done | 1h00m | 48 (2✗) | 50.7K  77% | 11.4 | 11.9 GB |  | 10s |
| 03 | 10:11 | T2 | done | 11m16s | 15 | 19.3K  29% | 13.2 | 11.8 GB |  | 10s |
| 04 | 10:22 | T3 | done | 17m14s | 19 | 24.8K  37% | 12.7 | 11.8 GB |  | 10s |
| 05 | 10:39 | T4 | context full | 1h27m | 63 (6✗) | 59.6K  90% | 11.1 | 11.8 GB |  | 10s |
| 06 | 12:07 | T4 | done | 1h01m | 37 (5✗) | 48.3K  73% | 11.3 | 12.4 GB |  | 1m36s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

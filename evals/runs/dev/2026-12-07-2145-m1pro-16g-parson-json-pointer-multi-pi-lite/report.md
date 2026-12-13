# 2026-12-07-2145-m1pro-16g-parson-json-pointer-multi-pi-lite

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-lite` (48K, q4_0 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 3h17m wall clock
- bonsai 0.5.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 421 |
| hidden pointer tests | FAIL (exit 1) | pointer tests: 43 passed, 1 failed |

## Numbers

- sessions: 7 (0 failed); tasks done: 7/7
- tool calls: 141 (15 errors)
- tokens processed: 87,014 in (+2,013,774 from cache), 63,428 out; peak context 35,775
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 3m43s in total, 31s per session
- generation speed: 6.7 tokens/s on average
- model time: 2.8 h generating (63,428 tokens at 6.2 t/s), 26 min reading prompts (87,014 tokens) over 121 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 7.1, 16–24K 6.2, 24–32K 5.5, 32–40K 5.1
- thinking: 90% of the generated text was reasoning; 19 of 121 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.0 GB, available at least 0.9 GB, swap +0.2 GB (peak 1.7 GB in use), model server footprint 2.1 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Mon 21:45 | T0 | done | 14m45s | 11 | 15.3K  31% | 7.2 | 11.0 GB | +0.2 | 1m22s |
| 02 | Mon 22:00 | T1 | done | 15m48s | 21 | 19.3K  39% | 6.9 | 10.7 GB | +0.2 | 30s |
| 03 | Mon 22:16 | T2 | done | 25m53s | 25 (7✗) | 21.7K  44% | 6.7 | 10.3 GB |  | 16s |
| 04 | Mon 22:42 | T3 | done | 53m52s | 31 (6✗) | 35.8K  72% | 6.1 | 11.0 GB |  | 22s |
| 05 | Mon 23:36 | T4 | done | 47m20s | 24 (1✗) | 32.0K  65% | 6.2 | 10.4 GB |  | 25s |
| 06 | Tue 00:23 | T5 | done | 33m36s | 19 | 27.0K  54% | 6.6 | 10.5 GB |  | 22s |
| 07 | Tue 00:57 | T6 | done | 6m21s | 10 (1✗) | 12.4K  25% | 7.4 | 10.3 GB |  | 22s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

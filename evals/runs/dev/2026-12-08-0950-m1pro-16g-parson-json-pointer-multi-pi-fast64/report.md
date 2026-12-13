# 2026-12-08-0950-m1pro-16g-parson-json-pointer-multi-pi-fast64

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast64` (64K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 2h52m wall clock
- bonsai 0.5.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 464 |
| hidden pointer tests | FAIL (exit 1) | pointer tests: 40 passed, 4 failed |

## Numbers

- sessions: 7 (0 failed); tasks done: 7/7
- tool calls: 125 (4 errors)
- tokens processed: 86,460 in (+1,462,159 from cache), 57,873 out; peak context 27,229
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 3m25s in total, 29s per session
- generation speed: 7.1 tokens/s on average
- model time: 2.4 h generating (57,873 tokens at 6.6 t/s), 26 min reading prompts (86,460 tokens) over 99 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 6.7, 16–24K 6.6, 24–32K 6.4
- thinking: 90% of the generated text was reasoning; 6 of 99 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 13.5 GB, available at least 0.4 GB, swap +0.9 GB (peak 1.2 GB in use), model server footprint 5.1 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 09:51 | T0 | done | 35m41s | 19 | 27.2K  41% | 6.5 | 13.5 GB | +0.9 | 1m28s |
| 02 | 10:26 | T1 | done | 22m54s | 12 | 19.8K  30% | 6.3 | 13.2 GB |  | 17s |
| 03 | 10:49 | T2 | done | 31m09s | 26 (3✗) | 24.3K  37% | 6.0 | 13.3 GB | +0.4 | 23s |
| 04 | 11:20 | T3 | done | 30m37s | 22 (1✗) | 25.0K  38% | 6.8 | 13.4 GB |  | 22s |
| 05 | 11:51 | T4 | done | 14m25s | 16 | 21.3K  32% | 8.1 | 13.3 GB |  | 18s |
| 06 | 12:06 | T5 | done | 11m11s | 13 | 17.6K  26% | 8.5 | 13.1 GB |  | 16s |
| 07 | 12:17 | T6 | done | 26m38s | 17 | 24.3K  37% | 7.3 | 13.2 GB | +0.4 | 18s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

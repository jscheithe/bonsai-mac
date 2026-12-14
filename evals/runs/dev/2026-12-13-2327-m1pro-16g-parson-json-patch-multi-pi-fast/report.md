# 2026-12-13-2327-m1pro-16g-parson-json-patch-multi-pi-fast

- problem: `parson-json-patch` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **failed** (no progress in the plan, journal or files for two sessions), 6h01m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | FAIL (exit 1) | make: *** [test] Error 1 |
| hidden patch tests | FAIL (exit 134) | FAIL: add: whole document |

## Numbers

- sessions: 7 (0 failed); tasks done: 3/8
- tool calls: 215 (8 errors)
- tokens processed: 241,239 in (+4,039,905 from cache), 131,744 out; peak context 43,566
- compactions: 0
- sessions ended at full context: 4
- session start-up (until the first answer, mostly prefill of the agent's prompt): 4m04s in total, 34s per session
- generation speed: 8.0 tokens/s on average
- model time: 4.8 h generating (131,744 tokens at 7.7 t/s), 1.2 h reading prompts (241,239 tokens) over 170 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.1, 24–32K 7.7, 32–40K 7.4, 40–48K 7.2
- thinking: 96% of the generated text was reasoning; 23 of 170 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.8 GB, available at least 0.6 GB, swap +0.1 GB (peak 0.8 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Sun 23:27 | T0 | done | 25m50s | 16 | 26.2K  53% | 8.2 | 12.8 GB |  | 1m32s |
| 02 | Sun 23:53 | T1 | context full | 1h22m | 51 (3✗) | 43.1K  87% | 7.7 | 12.7 GB | +0.1 | 37s |
| 03 | Mon 01:15 | T1 | done | 11m30s | 12 | 27.7K  56% | 8.0 | 12.6 GB |  | 23s |
| 04 | Mon 01:27 | T2 | done | 11m37s | 13 | 16.9K  34% | 8.5 | 12.7 GB |  | 21s |
| 05 | Mon 01:39 | T3 | context full | 1h17m | 32 | 43.2K  87% | 7.8 | 12.7 GB |  | 21s |
| 06 | Mon 02:56 | T3 | context full | 1h17m | 43 (2✗) | 43.6K  88% | 7.7 | 12.7 GB |  | 23s |
| 07 | Mon 04:14 | T3 | context full | 1h14m | 48 (3✗) | 43.5K  88% | 7.7 | 12.7 GB |  | 24s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

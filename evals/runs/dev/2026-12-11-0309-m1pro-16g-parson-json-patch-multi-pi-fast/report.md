# 2026-12-11-0309-m1pro-16g-parson-json-patch-multi-pi-fast

- problem: `parson-json-patch` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 9h29m wall clock
- bonsai 0.5.1, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 413 |
| hidden patch tests | FAIL (exit 1) | patch tests: 118 passed, 6 failed |

## Numbers

- sessions: 13 (0 failed); tasks done: 9/13
- tool calls: 313 (38 errors)
- tokens processed: 455,208 in (+6,044,684 from cache), 197,931 out; peak context 44,999
- compactions: 0
- sessions ended at full context: 3
- session start-up (until the first answer, mostly prefill of the agent's prompt): 6m25s in total, 29s per session
- generation speed: 8.0 tokens/s on average
- model time: 7.1 h generating (197,931 tokens at 7.7 t/s), 2.3 h reading prompts (455,208 tokens) over 273 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.1, 24–32K 7.7, 32–40K 7.4, 40–48K 7.1
- thinking: 94% of the generated text was reasoning; 15 of 273 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.9 GB, available at least 0.5 GB, swap +0.2 GB (peak 1.2 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 03:09 | T0 | done | 25m04s | 11 | 22.8K  46% | 8.4 | 12.4 GB |  | 1m20s |
| 02 | 03:34 | T1 | done | 3m43s | 8 | 11.4K  23% | 8.6 | 12.4 GB |  | 21s |
| 03 | 03:37 | T2 | done | 38m15s | 32 (5✗) | 34.0K  69% | 7.9 | 12.5 GB |  | 21s |
| 04 | 04:16 | T3 | done | 28m50s | 23 (1✗) | 29.0K  59% | 8.1 | 12.6 GB |  | 22s |
| 05 | 04:44 | T4 | done | 54m23s | 35 (3✗) | 36.5K  74% | 7.9 | 12.5 GB |  | 21s |
| 06 | 05:39 | T5 | done | 1h07m | 30 (2✗) | 42.2K  85% | 7.7 | 12.4 GB |  | 21s |
| 07 | 06:46 | T6 | done | 44m34s | 23 (3✗) | 35.4K  72% | 7.9 | 12.5 GB |  | 22s |
| 08 | 07:31 | T7 | context full | 56m31s | 28 (3✗) | 43.2K  87% | 7.8 | 12.4 GB |  | 38s |
| 09 | 08:27 | T7 | done | 48m14s | 29 (5✗) | 35.9K  72% | 7.8 | 12.7 GB |  | 28s |
| 10 | 09:15 | T8 | context full | 1h17m | 30 (4✗) | 45.0K  91% | 7.8 | 12.8 GB | +0.1 | 38s |
| 11 | 10:33 | T8 | context full | 1h04m | 19 (8✗) | 43.4K  88% | 7.8 | 12.7 GB |  | 22s |
| 12 | 11:37 | T8 | done | 50m21s | 36 (3✗) | 34.5K  70% | 7.9 | 12.8 GB | +0.2 | 24s |
| 13 | 12:27 | T9 | interrupted | 11m03s | 9 (1✗) | 18.0K  36% | 8.4 | 12.9 GB |  | 21s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

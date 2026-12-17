# 2026-12-17-1703-m1pro-16g-sqlite-reports-multi-pi-qwen4-fast

- problem: `sqlite-reports` (multi-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `3f23894`
- status: **interrupted**, 16m58s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report tests | FAIL (exit 1) | report tests: 10 passed, 22 failed |

## Numbers

- sessions: 4 (0 failed); tasks done: 3/15
- tool calls: 33 (2 errors)
- tokens processed: 35,281 in (+279,941 from cache), 8,649 out; peak context 15,542
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 3m34s in total, 53s per session
- generation speed: 16.4 tokens/s on average
- model time: 9 min generating (8,649 tokens at 16.2 t/s), 8 min reading prompts (35,281 tokens) over 30 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 16.2
- thinking: 82% of the generated text was reasoning; 0 of 30 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.4 GB, available at least 0.7 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: migrations/002_member_names.sql, reports/01_stations_by_district.sql

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 17:03 | T0 | done | 8m26s | 13 (2✗) | 15.5K  31% | 16.6 | 12.0 GB |  | 56s |
| 02 | 17:12 | T1 | done | 4m09s | 12 | 12.7K  25% | 15.8 | 12.0 GB |  | 55s |
| 03 | 17:16 | T2 | done | 3m08s | 7 | 11.7K  23% | 15.3 | 12.4 GB |  | 53s |
| 04 | 17:19 | T3 | interrupted | 1m03s | 1 | 4.0K   8% | 18.0 | 12.1 GB |  | 48s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-17-1945-m1pro-16g-sqlite-reports-multi-pi-qwen4-fast

- problem: `sqlite-reports` (multi-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `3f23894`
- status: **interrupted**, 24m14s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report tests | FAIL (exit 1) | report tests: 4 passed, 28 failed |

## Numbers

- sessions: 4 (0 failed); tasks done: 3/15
- tool calls: 28 (2 errors)
- tokens processed: 46,565 in (+210,407 from cache), 7,890 out; peak context 13,018
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 3m10s in total, 47s per session
- generation speed: 18.2 tokens/s on average
- model time: 7 min generating (7,890 tokens at 17.9 t/s), 9 min reading prompts (46,565 tokens) over 26 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 17.9
- thinking: 79% of the generated text was reasoning; 0 of 26 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.3 GB, available at least 0.9 GB, swap +0.0 GB (peak 0.4 GB in use), model server footprint 1.9 GB, worst pressure warn
- power (the whole Mac): peak 34 W, average 21 W, 8.41 Wh
- files changed: reports/01_stations_by_district.sql, reports/02_open_rentals.sql, reports/03_revenue_by_month.sql

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 19:45 | T0 | done | 6m57s | 8 | 12.5K  25% | 18.7 | 12.1 GB |  | 48s |
| 02 | 19:52 | T1 | done | 2m46s | 7 | 11.9K  24% | 17.8 | 12.3 GB |  | 50s |
| 03 | 19:55 | T2 | done | 3m04s | 9 (1✗) | 12.6K  25% | 18.0 | 12.1 GB |  | 47s |
| 04 | 19:58 | T3 | interrupted | 11m12s | 4 (1✗) | 13.0K  26% | 18.2 | 12.2 GB |  | 45s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

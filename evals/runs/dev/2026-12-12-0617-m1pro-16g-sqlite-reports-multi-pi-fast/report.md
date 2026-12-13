# 2026-12-12-0617-m1pro-16g-sqlite-reports-multi-pi-fast

- problem: `sqlite-reports` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `3f23894`
- status: **complete**, 2h05m wall clock
- bonsai 0.5.1, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report tests | FAIL (exit 1) | report tests: 30 passed, 2 failed |

## Numbers

- sessions: 15 (0 failed); tasks done: 15/15
- tool calls: 149 (3 errors)
- tokens processed: 146,611 in (+1,311,361 from cache), 42,312 out; peak context 19,029
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 7m12s in total, 28s per session
- generation speed: 8.4 tokens/s on average
- model time: 1.4 h generating (42,312 tokens at 8.4 t/s), 42 min reading prompts (146,611 tokens) over 114 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.4, 16–24K 8.3
- thinking: 82% of the generated text was reasoning; 2 of 114 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.7 GB, available at least 0.6 GB, swap +0.0 GB (peak 1.4 GB in use), model server footprint 4.1 GB, worst pressure warn
- files changed: migrations/002_member_names.sql, reports/01_stations_by_district.sql, reports/02_open_rentals.sql, reports/03_revenue_by_month.sql, reports/04_top_members.sql, reports/05_duration_by_kind.sql, reports/06_station_balance.sql, reports/07_members_without_rentals.sql, reports/08_busiest_hours.sql, reports/09_daily_revenue.sql, reports/10_frequent_routes.sql, reports/11_bike_usage.sql, reports/12_retention.sql

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 06:17 | T0 | done | 17m36s | 11 | 17.5K  35% | 8.5 | 12.6 GB |  | 1m21s |
| 02 | 06:35 | T1 | done | 4m17s | 11 | 12.1K  24% | 8.6 | 12.5 GB |  | 21s |
| 03 | 06:39 | T2 | done | 4m38s | 9 | 12.6K  25% | 8.6 | 12.5 GB |  | 21s |
| 04 | 06:44 | T3 | done | 11m34s | 10 | 16.1K  32% | 8.4 | 12.5 GB |  | 39s |
| 05 | 06:55 | T4 | done | 8m50s | 8 | 15.1K  30% | 8.5 | 12.5 GB |  | 17s |
| 06 | 07:04 | T5 | done | 6m49s | 10 | 12.7K  25% | 8.6 | 12.6 GB |  | 22s |
| 07 | 07:11 | T6 | done | 7m09s | 10 | 15.0K  30% | 8.5 | 12.6 GB |  | 23s |
| 08 | 07:18 | T7 | done | 6m12s | 9 | 14.8K  30% | 8.5 | 12.5 GB |  | 39s |
| 09 | 07:24 | T8 | done | 7m23s | 10 | 16.0K  32% | 8.4 | 12.6 GB |  | 21s |
| 10 | 07:32 | T9 | done | 6m47s | 10 | 16.0K  32% | 8.4 | 12.5 GB |  | 21s |
| 11 | 07:38 | T10 | done | 11m50s | 12 (2✗) | 19.0K  38% | 8.3 | 12.6 GB |  | 38s |
| 12 | 07:50 | T11 | done | 8m53s | 9 | 18.8K  38% | 8.4 | 12.6 GB |  | 21s |
| 13 | 07:59 | T12 | done | 9m23s | 11 | 18.2K  37% | 8.3 | 12.7 GB |  | 20s |
| 14 | 08:08 | T13 | done | 8m35s | 12 (1✗) | 18.5K  37% | 8.3 | 12.5 GB |  | 20s |
| 15 | 08:17 | T14 | done | 5m55s | 7 | 16.0K  32% | 8.4 | 12.5 GB |  | 21s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

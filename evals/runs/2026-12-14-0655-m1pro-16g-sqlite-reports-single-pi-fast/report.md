# 2026-12-14-0655-m1pro-16g-sqlite-reports-single-pi-fast

- problem: `sqlite-reports` (single-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `3f23894`
- status: **stopped** (the context is nearly full (43.5K)), 50m31s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report tests | pass | report tests: 32 passed, 0 failed |

## Numbers

- sessions: 1 (1 failed); tasks done: n/a
- tool calls: 37 (0 errors)
- tokens processed: 26,878 in (+434,350 from cache), 19,601 out; peak context 43,450
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m01s in total, 1m01s per session
- generation speed: 8.1 tokens/s on average
- model time: 42 min generating (19,601 tokens at 7.8 t/s), 9 min reading prompts (26,878 tokens) over 22 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.2, 24–32K 7.6, 32–40K 7.4, 40–48K 7.2
- thinking: 96% of the generated text was reasoning; 3 of 22 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.7 GB, available at least 0.6 GB, swap +0.0 GB (peak 0.8 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: migrations/002_member_names.sql, reports/01_stations_by_district.sql, reports/02_open_rentals.sql, reports/03_revenue_by_month.sql, reports/04_top_members.sql, reports/05_duration_by_kind.sql, reports/06_station_balance.sql, reports/07_members_without_rentals.sql, reports/08_busiest_hours.sql, reports/09_daily_revenue.sql, reports/10_frequent_routes.sql, reports/11_bike_usage.sql, reports/12_retention.sql

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

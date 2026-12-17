# 2026-12-17-0533-m1pro-16g-sqlite-reports-single-pi-qwen4-fast

- problem: `sqlite-reports` (single-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `3f23894`
- status: **complete**, 11m49s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report tests | pass | report tests: 32 passed, 0 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 21 (0 errors)
- tokens processed: 12,834 in (+95,047 from cache), 9,663 out; peak context 18,060
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 49s in total, 49s per session
- generation speed: 17.1 tokens/s on average
- model time: 9 min generating (9,663 tokens at 17.8 t/s), 3 min reading prompts (12,834 tokens) over 10 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 18.0, 16–24K 17.4
- thinking: 89% of the generated text was reasoning; 2 of 10 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.0 GB, available at least 0.8 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: migrations/002_member_names.sql, reports/01_stations_by_district.sql, reports/02_open_rentals.sql, reports/03_revenue_by_month.sql, reports/04_top_members.sql, reports/05_duration_by_kind.sql, reports/06_station_balance.sql, reports/07_members_without_rentals.sql, reports/08_busiest_hours.sql, reports/09_daily_revenue.sql, reports/10_frequent_routes.sql, reports/11_bike_usage.sql, reports/12_retention.sql

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

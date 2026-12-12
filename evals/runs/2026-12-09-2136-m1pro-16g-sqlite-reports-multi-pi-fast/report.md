# 2026-12-09-2136-m1pro-16g-sqlite-reports-multi-pi-fast

- problem: `sqlite-reports` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `3f23894`
- status: **complete**, 2h47m wall clock
- bonsai 0.5.1, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report tests | pass | report tests: 32 passed, 0 failed |

## Numbers

- sessions: 15 (0 failed); tasks done: 15/15
- tool calls: 183 (9 errors)
- tokens processed: 168,666 in (+2,089,244 from cache), 58,480 out; peak context 29,552
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 6m39s in total, 26s per session
- generation speed: 8.4 tokens/s on average
- model time: 2.0 h generating (58,480 tokens at 8.3 t/s), 49 min reading prompts (168,666 tokens) over 153 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.4, 16–24K 8.2, 24–32K 7.8
- thinking: 85% of the generated text was reasoning; 2 of 153 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.7 GB, available at least 0.6 GB, swap +0.3 GB (peak 0.5 GB in use), model server footprint 4.1 GB, worst pressure warn
- files changed: migrations/002_member_names.sql, reports/01_stations_by_district.sql, reports/02_open_rentals.sql, reports/03_revenue_by_month.sql, reports/04_top_members.sql, reports/05_duration_by_kind.sql, reports/06_station_balance.sql, reports/07_members_without_rentals.sql, reports/08_busiest_hours.sql, reports/09_daily_revenue.sql, reports/10_frequent_routes.sql, reports/11_bike_usage.sql, reports/12_retention.sql

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Wed 21:36 | T0 | done | 20m35s | 11 (1✗) | 19.0K  38% | 8.4 | 12.4 GB | +0.3 | 1m21s |
| 02 | Wed 21:56 | T1 | done | 4m41s | 12 | 12.6K  25% | 8.6 | 12.3 GB |  | 21s |
| 03 | Wed 22:01 | T2 | done | 4m59s | 10 | 13.1K  26% | 8.6 | 12.3 GB |  | 21s |
| 04 | Wed 22:06 | T3 | done | 25m48s | 27 (2✗) | 25.0K  50% | 8.2 | 12.3 GB | +0.2 | 21s |
| 05 | Wed 22:32 | T4 | done | 8m27s | 8 (1✗) | 15.6K  31% | 8.5 | 12.2 GB |  | 21s |
| 06 | Wed 22:40 | T5 | done | 9m47s | 12 | 16.4K  33% | 8.4 | 12.2 GB |  | 22s |
| 07 | Wed 22:50 | T6 | done | 6m05s | 11 | 11.5K  23% | 8.7 | 12.2 GB |  | 20s |
| 08 | Wed 22:56 | T7 | done | 4m56s | 8 | 14.4K  29% | 8.5 | 12.1 GB |  | 21s |
| 09 | Wed 23:01 | T8 | done | 8m03s | 8 (1✗) | 16.9K  34% | 8.4 | 12.1 GB |  | 16s |
| 10 | Wed 23:09 | T9 | done | 13m42s | 13 (3✗) | 24.5K  49% | 8.1 | 12.7 GB | +0.1 | 22s |
| 11 | Wed 23:23 | T10 | done | 9m29s | 10 | 18.3K  37% | 8.3 | 12.6 GB |  | 39s |
| 12 | Wed 23:32 | T11 | done | 12m55s | 13 | 20.5K  41% | 8.3 | 12.5 GB |  | 22s |
| 13 | Wed 23:45 | T12 | done | 11m37s | 13 | 19.9K  40% | 8.3 | 12.6 GB |  | 21s |
| 14 | Wed 23:57 | T13 | done | 11m01s | 15 | 20.3K  41% | 8.2 | 12.4 GB |  | 21s |
| 15 | Thu 00:08 | T14 | done | 15m06s | 12 (1✗) | 29.6K  60% | 8.1 | 12.3 GB |  | 22s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-17-0703-m1pro-16g-sqlite-reports-multi-pi-bonsai-fast

- problem: `sqlite-reports` (multi-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `3f23894`
- status: **complete**, 2h37m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report tests | FAIL (exit 1) | report tests: 30 passed, 2 failed |

## Numbers

- sessions: 15 (0 failed); tasks done: 15/15
- tool calls: 192 (8 errors)
- tokens processed: 182,579 in (+2,254,590 from cache), 71,862 out; peak context 32,949
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 5m06s in total, 20s per session
- generation speed: 12.8 tokens/s on average
- model time: 1.6 h generating (71,862 tokens at 12.7 t/s), 1.0 h reading prompts (182,579 tokens) over 151 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.2, 16–24K 12.5, 24–32K 11.7, 32–40K 11.1
- thinking: 87% of the generated text was reasoning; 2 of 151 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.0 GB, available at least 1.3 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 4.3 GB, worst pressure normal
- files changed: migrations/002_member_names.sql, reports/01_stations_by_district.sql, reports/02_open_rentals.sql, reports/03_revenue_by_month.sql, reports/04_top_members.sql, reports/05_duration_by_kind.sql, reports/06_station_balance.sql, reports/07_members_without_rentals.sql, reports/08_busiest_hours.sql, reports/09_daily_revenue.sql, reports/10_frequent_routes.sql, reports/11_bike_usage.sql, reports/12_retention.sql

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 07:03 | T0 | done | 16m57s | 10 (1✗) | 19.4K  39% | 13.3 | 10.9 GB |  | 1m25s |
| 02 | 07:20 | T1 | done | 3m44s | 11 | 11.2K  22% | 13.6 | 10.9 GB |  | 11s |
| 03 | 07:24 | T2 | done | 5m01s | 9 (1✗) | 14.6K  29% | 13.3 | 10.9 GB |  | 15s |
| 04 | 07:29 | T3 | done | 15m06s | 19 | 23.1K  46% | 12.6 | 10.8 GB |  | 24s |
| 05 | 07:44 | T4 | done | 13m17s | 16 (2✗) | 21.7K  44% | 12.6 | 10.8 GB |  | 13s |
| 06 | 07:57 | T5 | done | 9m59s | 14 | 18.9K  38% | 12.9 | 10.8 GB |  | 13s |
| 07 | 08:07 | T6 | done | 7m03s | 11 | 16.9K  34% | 13.1 | 10.8 GB |  | 13s |
| 08 | 08:14 | T7 | done | 4m44s | 8 | 14.9K  30% | 13.2 | 10.9 GB |  | 13s |
| 09 | 08:19 | T8 | done | 9m09s | 12 (1✗) | 19.4K  39% | 12.9 | 10.9 GB |  | 23s |
| 10 | 08:28 | T9 | done | 14m26s | 13 (2✗) | 32.9K  67% | 12.2 | 10.9 GB |  | 13s |
| 11 | 08:43 | T10 | done | 11m18s | 12 | 22.1K  44% | 12.7 | 11.0 GB |  | 23s |
| 12 | 08:54 | T11 | done | 13m42s | 16 | 25.6K  51% | 12.5 | 10.9 GB |  | 13s |
| 13 | 09:08 | T12 | done | 11m02s | 13 | 22.5K  45% | 12.6 | 10.9 GB |  | 14s |
| 14 | 09:19 | T13 | done | 10m59s | 14 | 22.5K  45% | 12.5 | 10.8 GB |  | 14s |
| 15 | 09:30 | T14 | done | 10m44s | 14 (1✗) | 22.3K  45% | 12.6 | 10.8 GB |  | 13s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

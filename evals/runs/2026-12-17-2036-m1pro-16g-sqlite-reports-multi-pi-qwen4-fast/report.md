# 2026-12-17-2036-m1pro-16g-sqlite-reports-multi-pi-qwen4-fast

- problem: `sqlite-reports` (multi-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `3f23894`
- status: **complete**, 1h07m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report tests | pass | report tests: 32 passed, 0 failed |

## Numbers

- sessions: 15 (0 failed); tasks done: 15/15
- tool calls: 131 (3 errors)
- tokens processed: 193,859 in (+1,145,280 from cache), 27,792 out; peak context 18,072
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 13m09s in total, 52s per session
- generation speed: 16.8 tokens/s on average
- model time: 28 min generating (27,792 tokens at 16.7 t/s), 39 min reading prompts (193,859 tokens) over 109 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 16.6, 16–24K 17.5
- thinking: 74% of the generated text was reasoning; 0 of 109 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.6 GB, available at least 0.6 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 1.9 GB, worst pressure warn
- power (the whole Mac): peak 34 W, average 24 W, 27 Wh
- files changed: migrations/002_member_names.sql, reports/01_stations_by_district.sql, reports/02_open_rentals.sql, reports/03_revenue_by_month.sql, reports/04_top_members.sql, reports/05_duration_by_kind.sql, reports/06_station_balance.sql, reports/07_members_without_rentals.sql, reports/08_busiest_hours.sql, reports/09_daily_revenue.sql, reports/10_frequent_routes.sql, reports/11_bike_usage.sql, reports/12_retention.sql

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 20:37 | T0 | done | 9m09s | 8 | 15.9K  32% | 17.9 | 12.1 GB |  | 54s |
| 02 | 20:46 | T1 | done | 2m57s | 8 | 12.0K  24% | 16.9 | 12.1 GB |  | 50s |
| 03 | 20:49 | T2 | done | 3m52s | 16 (1✗) | 14.1K  28% | 18.2 | 12.1 GB |  | 56s |
| 04 | 20:53 | T3 | done | 5m15s | 10 (1✗) | 14.9K  30% | 15.4 | 12.4 GB |  | 51s |
| 05 | 20:58 | T4 | done | 4m08s | 7 | 13.6K  27% | 15.6 | 12.0 GB |  | 55s |
| 06 | 21:02 | T5 | done | 4m34s | 8 | 14.4K  29% | 15.1 | 12.1 GB |  | 1m02s |
| 07 | 21:07 | T6 | done | 3m47s | 6 | 12.0K  24% | 14.4 | 12.1 GB |  | 57s |
| 08 | 21:10 | T7 | done | 4m00s | 10 | 14.7K  29% | 16.7 | 12.0 GB |  | 56s |
| 09 | 21:14 | T8 | done | 3m55s | 8 | 14.7K  29% | 17.8 | 12.0 GB |  | 52s |
| 10 | 21:18 | T9 | done | 4m19s | 6 | 15.4K  31% | 14.5 | 12.6 GB |  | 55s |
| 11 | 21:23 | T10 | done | 4m05s | 8 | 16.3K  33% | 18.8 | 12.4 GB |  | 51s |
| 12 | 21:27 | T11 | done | 5m15s | 10 | 18.1K  36% | 17.4 | 12.1 GB |  | 48s |
| 13 | 21:32 | T12 | done | 3m33s | 8 | 13.7K  27% | 18.8 | 12.1 GB |  | 49s |
| 14 | 21:35 | T13 | done | 4m47s | 10 (1✗) | 17.2K  34% | 17.8 | 12.1 GB |  | 44s |
| 15 | 21:40 | T14 | done | 3m42s | 8 | 14.3K  29% | 17.1 | 12.2 GB |  | 43s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

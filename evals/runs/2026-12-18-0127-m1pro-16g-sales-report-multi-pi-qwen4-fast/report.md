# 2026-12-18-0127-m1pro-16g-sales-report-multi-pi-qwen4-fast

- problem: `sales-report` (multi-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `b0abe71`
- status: **complete**, 1h07m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report checks | pass | report checks: 25 passed, 0 failed |

## Numbers

- sessions: 9 (0 failed); tasks done: 9/9
- tool calls: 118 (8 errors)
- tokens processed: 106,549 in (+1,255,635 from cache), 41,949 out; peak context 21,855
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 8m27s in total, 56s per session
- generation speed: 16.3 tokens/s on average
- model time: 43 min generating (41,949 tokens at 16.2 t/s), 24 min reading prompts (106,549 tokens) over 104 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 16.2, 16–24K 16.4
- thinking: 85% of the generated text was reasoning; 0 of 104 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.1 GB, available at least 0.8 GB, swap +0.0 GB (peak 0.3 GB in use), model server footprint 1.9 GB, worst pressure warn
- power (the whole Mac): peak 32 W, average 26 W, 29 Wh
- files changed: analysis/aggregate.py, analysis/check.py, analysis/clean.py, analysis/customers.py, analysis/growth.py, analysis/main.py, analysis/report.py, analysis/returns.py, analysis/test_aggregate.py, analysis/test_clean.py, analysis/test_customers.py, analysis/test_growth.py, analysis/test_returns.py, answers.json, report.md

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 01:27 | T0 | done | 8m07s | 8 | 13.7K  27% | 17.3 | 12.0 GB |  | 56s |
| 02 | 01:35 | T1 | done | 4m39s | 8 | 11.7K  23% | 15.6 | 12.0 GB |  | 55s |
| 03 | 01:40 | T2 | done | 11m21s | 25 (3✗) | 20.2K  41% | 15.6 | 12.0 GB |  | 59s |
| 04 | 01:51 | T3 | done | 4m48s | 9 | 13.1K  26% | 16.1 | 12.1 GB |  | 54s |
| 05 | 01:56 | T4 | done | 8m52s | 16 | 18.2K  36% | 14.8 | 12.0 GB |  | 1m00s |
| 06 | 02:05 | T5 | done | 7m08s | 16 (2✗) | 16.8K  34% | 16.8 | 12.0 GB |  | 55s |
| 07 | 02:12 | T6 | done | 5m13s | 10 (2✗) | 14.4K  29% | 16.7 | 12.1 GB |  | 56s |
| 08 | 02:17 | T7 | done | 5m12s | 8 | 15.0K  30% | 17.8 | 12.1 GB |  | 53s |
| 09 | 02:22 | T8 | done | 11m46s | 18 (1✗) | 21.9K  44% | 16.3 | 12.1 GB |  | 55s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

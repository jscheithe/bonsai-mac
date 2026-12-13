# 2026-12-10-0646-m1pro-16g-sales-report-multi-pi-fast

- problem: `sales-report` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `b0abe71`
- status: **complete**, 1h39m wall clock
- bonsai 0.5.1, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report checks | pass | report checks: 25 passed, 0 failed |

## Numbers

- sessions: 7 (0 failed); tasks done: 7/7
- tool calls: 80 (2 errors)
- tokens processed: 63,576 in (+875,416 from cache), 40,608 out; peak context 23,483
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 3m44s in total, 32s per session
- generation speed: 8.4 tokens/s on average
- model time: 1.4 h generating (40,608 tokens at 8.3 t/s), 18 min reading prompts (63,576 tokens) over 71 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.4, 16–24K 8.1
- thinking: 88% of the generated text was reasoning; 3 of 71 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.3 GB, available at least 0.7 GB, swap +0.0 GB (peak 0.5 GB in use), model server footprint 4.2 GB, worst pressure warn
- files changed: analysis/analyze.py, answers.json, report.md

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 06:46 | T0 | done | 15m09s | 8 | 14.5K  29% | 8.6 | 12.2 GB |  | 1m22s |
| 02 | 07:01 | T1 | done | 10m04s | 11 | 14.5K  29% | 8.6 | 12.2 GB |  | 20s |
| 03 | 07:11 | T2 | done | 10m51s | 11 | 14.9K  30% | 8.6 | 12.2 GB |  | 22s |
| 04 | 07:22 | T3 | done | 12m21s | 11 | 16.5K  33% | 8.4 | 12.2 GB |  | 37s |
| 05 | 07:35 | T4 | done | 11m57s | 9 (1✗) | 16.8K  34% | 8.4 | 12.2 GB |  | 19s |
| 06 | 07:47 | T5 | done | 19m11s | 17 (1✗) | 23.3K  47% | 8.3 | 12.2 GB |  | 21s |
| 07 | 08:06 | T6 | done | 20m00s | 13 | 23.5K  47% | 8.3 | 12.3 GB |  | 21s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

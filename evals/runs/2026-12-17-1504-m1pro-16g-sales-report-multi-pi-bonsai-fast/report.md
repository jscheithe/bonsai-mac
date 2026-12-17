# 2026-12-17-1504-m1pro-16g-sales-report-multi-pi-bonsai-fast

- problem: `sales-report` (multi-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `b0abe71`
- status: **complete**, 1h59m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report checks | pass | report checks: 25 passed, 0 failed |

## Numbers

- sessions: 7 (0 failed); tasks done: 7/7
- tool calls: 121 (10 errors)
- tokens processed: 77,235 in (+1,843,237 from cache), 68,964 out; peak context 31,816
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 3m01s in total, 25s per session
- generation speed: 12.8 tokens/s on average
- model time: 1.5 h generating (68,964 tokens at 12.5 t/s), 27 min reading prompts (77,235 tokens) over 100 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.3, 16–24K 12.5, 24–32K 11.7
- thinking: 91% of the generated text was reasoning; 9 of 100 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.0 GB, available at least 1.2 GB, swap +0.0 GB (peak 0.3 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: analysis/check_answers.py, analysis/check_report.py, analysis/clean.py, analysis/main.py, analysis/metrics.py, analysis/report.py, analysis/test_clean.py, analysis/test_metrics.py, analysis/test_metrics2.py, answers.json, report.md

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 15:04 | T0 | done | 13m46s | 8 | 14.7K  30% | 13.6 | 10.9 GB |  | 1m32s |
| 02 | 15:18 | T1 | done | 10m01s | 14 | 16.2K  32% | 13.2 | 10.8 GB |  | 15s |
| 03 | 15:28 | T2 | done | 26m03s | 28 (3✗) | 28.7K  58% | 12.2 | 11.0 GB |  | 15s |
| 04 | 15:54 | T3 | done | 27m21s | 24 (2✗) | 31.8K  64% | 12.1 | 10.9 GB |  | 15s |
| 05 | 16:21 | T4 | done | 15m43s | 15 | 23.1K  47% | 12.7 | 10.8 GB |  | 14s |
| 06 | 16:37 | T5 | done | 22m32s | 26 (5✗) | 30.8K  62% | 12.0 | 10.8 GB |  | 15s |
| 07 | 17:00 | T6 | done | 3m32s | 6 | 12.3K  25% | 13.6 | 10.8 GB |  | 13s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-17-0500-m1pro-16g-sales-report-single-pi-bonsai-fast

- problem: `sales-report` (single-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `b0abe71`
- status: **complete**, 25m33s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report checks | pass | report checks: 25 passed, 0 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 16 (3 errors)
- tokens processed: 15,460 in (+209,778 from cache), 15,480 out; peak context 26,251
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m07s in total, 1m07s per session
- generation speed: 13.0 tokens/s on average
- model time: 20 min generating (15,480 tokens at 12.8 t/s), 5 min reading prompts (15,460 tokens) over 16 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.7, 16–24K 12.4, 24–32K 11.8
- thinking: 86% of the generated text was reasoning; 1 of 16 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 10.9 GB, available at least 1.4 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 4.3 GB, worst pressure normal
- files changed: analysis/analyze.py, answers.json, report.md

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

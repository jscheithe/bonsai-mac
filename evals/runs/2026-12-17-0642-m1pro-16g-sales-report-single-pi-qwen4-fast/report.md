# 2026-12-17-0642-m1pro-16g-sales-report-single-pi-qwen4-fast

- problem: `sales-report` (single-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `b0abe71`
- status: **complete**, 20m51s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report checks | FAIL (exit 1) | report checks: 14 passed, 11 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 22 (1 errors)
- tokens processed: 15,093 in (+325,517 from cache), 18,021 out; peak context 30,621
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 45s in total, 45s per session
- generation speed: 17.1 tokens/s on average
- model time: 17 min generating (18,021 tokens at 17.3 t/s), 3 min reading prompts (15,093 tokens) over 22 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 18.1, 16–24K 17.5, 24–32K 15.8
- thinking: 91% of the generated text was reasoning; 1 of 22 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.1 GB, available at least 0.7 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: analysis/analyze.py, analysis/make_report.py, answers.json, report.md

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

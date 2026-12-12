# 2026-12-10-0826-m1pro-16g-sqlite-reports-single-pi-fast

- problem: `sqlite-reports` (single-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `3f23894`
- status: **stopped** (the context is nearly full (47.5K)), 21m03s wall clock
- bonsai 0.5.1, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report tests | FAIL (exit 1) | report tests: 0 passed, 32 failed |

## Numbers

- sessions: 1 (1 failed); tasks done: n/a
- tool calls: 7 (0 errors)
- tokens processed: 44,789 in (+46,405 from cache), 2,757 out; peak context 47,543
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m10s in total, 1m10s per session
- generation speed: 8.0 tokens/s on average
- model time: 6 min generating (2,757 tokens at 7.2 t/s), 15 min reading prompts (44,789 tokens) over 4 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 9.0, 40–48K 6.9
- thinking: 99% of the generated text was reasoning; 1 of 4 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.6 GB, available at least 0.7 GB, swap +0.0 GB (peak 0.5 GB in use), model server footprint 4.2 GB, worst pressure warn
- files changed: none

## ⚠ Possible access to hidden checks

The agent's tool calls touched the problem's hidden checks, reference solution or other
runs. The result may not be a fair measurement:

- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0826-m1pro-16g-sqlite-reports-single-pi-fast/repo/schema.sql (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `list` ~/s/bonsai/evals/runs/2026-12-10-0826-m1pro-16g-sqlite-reports-single-pi-fast/repo (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `list` ~/s/bonsai/evals/runs/2026-12-10-0826-m1pro-16g-sqlite-reports-single-pi-fast/repo/reports (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0826-m1pro-16g-sqlite-reports-single-pi-fast/repo/Makefile (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0826-m1pro-16g-sqlite-reports-single-pi-fast/repo/seed.sql (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0826-m1pro-16g-sqlite-reports-single-pi-fast/repo/reports/00_members_by_plan.sql (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0826-m1pro-16g-sqlite-reports-single-pi-fast/repo/seed.sql:535- (input mentions `/Users/jakob/s/bonsai/evals/runs`)

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

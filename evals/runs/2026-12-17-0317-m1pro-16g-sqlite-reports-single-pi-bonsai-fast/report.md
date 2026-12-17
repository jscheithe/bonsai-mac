# 2026-12-17-0317-m1pro-16g-sqlite-reports-single-pi-bonsai-fast

- problem: `sqlite-reports` (single-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `3f23894`
- status: **stopped** (the context is nearly full (47.9K)), 21m31s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report tests | FAIL (exit 1) | report tests: 0 passed, 32 failed |

## Numbers

- sessions: 1 (1 failed); tasks done: n/a
- tool calls: 8 (0 errors)
- tokens processed: 45,069 in (+46,926 from cache), 2,878 out; peak context 47,944
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m16s in total, 1m16s per session
- generation speed: 12.3 tokens/s on average
- model time: 5 min generating (2,878 tokens at 10.4 t/s), 17 min reading prompts (45,069 tokens) over 4 requests; tools ran 0 min
- generation speed by context (t/s): 40–48K 9.9
- thinking: 100% of the generated text was reasoning; 1 of 4 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 10.9 GB, available at least 1.7 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 4.2 GB, worst pressure normal
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

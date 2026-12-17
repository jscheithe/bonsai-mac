# 2026-12-17-1855-m1pro-16g-sqlite-reports-multi-pi-qwen4-fast

- problem: `sqlite-reports` (multi-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `3f23894`
- status: **interrupted**, 2m26s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report tests | FAIL (exit 1) | report tests: 0 passed, 32 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: 0/1
- tool calls: 5 (0 errors)
- tokens processed: 7,320 in (+11,382 from cache), 494 out; peak context 7,812
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m07s in total, 1m07s per session
- generation speed: 14.2 tokens/s on average
- model time: 1 min generating (494 tokens at 14.1 t/s), 2 min reading prompts (7,320 tokens) over 3 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 14.1
- thinking: 100% of the generated text was reasoning; 0 of 3 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.2 GB, available at least 0.7 GB, swap +0.5 GB (peak 1.5 GB in use), model server footprint 1.8 GB, worst pressure warn
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

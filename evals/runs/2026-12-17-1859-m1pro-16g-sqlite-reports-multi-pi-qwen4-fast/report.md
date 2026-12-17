# 2026-12-17-1859-m1pro-16g-sqlite-reports-multi-pi-qwen4-fast

- problem: `sqlite-reports` (multi-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `3f23894`
- status: **interrupted**, 9m52s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| hidden report tests | FAIL (exit 1) | report tests: 0 passed, 32 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: 0/1
- tool calls: 10 (0 errors)
- tokens processed: 8,085 in (+26,947 from cache), 2,641 out; peak context 10,722
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 56s in total, 56s per session
- generation speed: 12.4 tokens/s on average
- model time: 4 min generating (2,641 tokens at 10.8 t/s), 2 min reading prompts (8,085 tokens) over 5 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 10.8
- thinking: 97% of the generated text was reasoning; 1 of 5 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.8 GB, available at least 0.6 GB, swap +1.0 GB (peak 2.3 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

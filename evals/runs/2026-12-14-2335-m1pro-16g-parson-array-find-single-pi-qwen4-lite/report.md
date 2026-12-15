# 2026-12-14-2335-m1pro-16g-parson-array-find-single-pi-qwen4-lite

- problem: `parson-array-find` (single-session), model `bonsai/bonsai-qwen4-lite` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 12m56s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 388 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 27 (0 errors)
- tokens processed: 15,246 in (+316,886 from cache), 10,500 out; peak context 25,476
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 31s in total, 31s per session
- generation speed: 17.8 tokens/s on average
- model time: 10 min generating (10,500 tokens at 17.9 t/s), 3 min reading prompts (15,246 tokens) over 22 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 17.5, 16–24K 18.7, 24–32K 15.0
- thinking: 84% of the generated text was reasoning; 0 of 22 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 10.6 GB, available at least 1.8 GB, swap +0.0 GB (peak 0.5 GB in use), model server footprint 1.8 GB, worst pressure normal
- files changed: parson.c, parson.h, tests.c

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

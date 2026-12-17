# 2026-12-16-2110-m1pro-16g-parson-array-find-single-pi-bonsai-lite

- problem: `parson-array-find` (single-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `lite` (48K, q4_0 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 15m36s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 390 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 19 (0 errors)
- tokens processed: 14,602 in (+203,836 from cache), 5,868 out; peak context 19,934
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 54s in total, 54s per session
- generation speed: 10.1 tokens/s on average
- model time: 11 min generating (5,868 tokens at 9.3 t/s), 5 min reading prompts (14,602 tokens) over 17 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 10.9, 16–24K 9.0
- thinking: 82% of the generated text was reasoning; 0 of 17 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 9.0 GB, available at least 2.9 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 2.0 GB, worst pressure normal
- files changed: parson.c, parson.h, tests.c

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

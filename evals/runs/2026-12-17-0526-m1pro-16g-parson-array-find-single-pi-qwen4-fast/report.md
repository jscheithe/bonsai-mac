# 2026-12-17-0526-m1pro-16g-parson-array-find-single-pi-qwen4-fast

- problem: `parson-array-find` (single-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 7m31s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 400 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 18 (0 errors)
- tokens processed: 11,302 in (+131,939 from cache), 4,542 out; peak context 15,688
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 37s in total, 37s per session
- generation speed: 16.2 tokens/s on average
- model time: 5 min generating (4,542 tokens at 16.2 t/s), 3 min reading prompts (11,302 tokens) over 15 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 16.1
- thinking: 75% of the generated text was reasoning; 0 of 15 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.0 GB, available at least 0.7 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

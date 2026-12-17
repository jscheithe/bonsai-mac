# 2026-12-16-2325-m1pro-16g-parson-array-find-single-pi-qwen4-lite

- problem: `parson-array-find` (single-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `lite` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 11m41s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 391 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 22 (0 errors)
- tokens processed: 13,690 in (+249,090 from cache), 7,655 out; peak context 20,941
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 42s in total, 42s per session
- generation speed: 15.8 tokens/s on average
- model time: 8 min generating (7,655 tokens at 16.9 t/s), 4 min reading prompts (13,690 tokens) over 19 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 17.0, 16–24K 16.7
- thinking: 81% of the generated text was reasoning; 0 of 19 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 10.5 GB, available at least 1.5 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 1.9 GB, worst pressure normal
- files changed: parson.c, parson.h, tests.c

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-17-0256-m1pro-16g-parson-array-find-single-pi-bonsai-fast

- problem: `parson-array-find` (single-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 21m09s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 384 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 18 (0 errors)
- tokens processed: 26,380 in (+277,262 from cache), 8,293 out; peak context 32,756
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m11s in total, 1m11s per session
- generation speed: 12.2 tokens/s on average
- model time: 12 min generating (8,293 tokens at 11.8 t/s), 9 min reading prompts (26,380 tokens) over 14 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 14.4, 16–24K 12.2, 24–32K 11.6, 32–40K 11.1
- thinking: 85% of the generated text was reasoning; 1 of 14 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 10.9 GB, available at least 1.6 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 4.1 GB, worst pressure normal
- files changed: parson.c, parson.h, tests.c

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

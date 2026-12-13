# 2026-12-07-1447-m1pro-16g-parson-array-find-single-long

- problem: `parson-array-find` (single-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- harness: kilo
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 47m41s wall clock
- bonsai 0.4.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 384 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 25 (0 errors)
- tokens processed: 40,288 in (+721,608 from cache), 9,222 out; peak context 49,491
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 4m57s in total, 4m57s per session
- generation speed: 4.8 tokens/s on average
- model time: 34 min generating (9,222 tokens at 4.6 t/s), 14 min reading prompts (40,288 tokens) over 20 requests; tools ran 0 min
- generation speed by context (t/s): 16–24K 5.8, 24–32K 5.5, 32–40K 4.7, 40–48K 4.4, 48–64K 4.2
- thinking: 90% of the generated text was reasoning; 1 of 20 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.3 GB, available at least 0.7 GB, swap +2.3 GB (peak 2.8 GB in use), model server footprint 3.0 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

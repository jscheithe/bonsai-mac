# 2026-12-05-0639-m1pro-16g-parson-json-pointer-single-max

- problem: `parson-json-pointer` (single-session), model `bonsai/bonsai-max` (128K, q4_0 KV, variant high)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 6h55m wall clock
- bonsai 0.3.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 410 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 90 (8 errors)
- tokens processed: 166,399 in (+6,552,126 from cache), 67,332 out; peak context 122,994
- compactions: 1 (first in session 1 after 398.1 min, 81 steps and 86 tool calls, at 122,994 tokens of context)
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 4m44s in total, 4m44s per session
- generation speed: 3.5 tokens/s on average
- memory: wired peak 13.5 GB, available at least 0.4 GB, swap +2.4 GB (peak 3.2 GB in use), model server footprint 3.7 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-02-1324-parson-array-find-single-long

- problem: `parson-array-find` (single-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 29m30s wall clock
- bonsai 0.2.0, kilo 7.8.32, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 381 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 16 (0 errors)
- tokens processed: 36,299 in, 4,959 out; peak context 41,249
- compactions: 0
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 5m18s in total, 5m18s per session
- files changed: parson.c, parson.h, tests.c

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

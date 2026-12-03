# 2026-12-03-1757-m1pro-16g-parson-json-pointer-single-max

- problem: `parson-json-pointer` (single-session), model `bonsai/bonsai-max` (128K, q4_0 KV, variant high)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 13m41s wall clock
- bonsai 0.3.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden pointer tests | FAIL (exit 1) | FAIL: pointer tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 1 (1 failed); tasks done: n/a
- tool calls: 4 (0 errors)
- tokens processed: 21,473 in (+33,309 from cache), 377 out; peak context 21,848
- compactions: 0
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 4m54s in total, 4m54s per session
- generation speed: 6.3 tokens/s on average
- memory: wired peak 12.9 GB, available at least 0.5 GB, swap +1.2 GB (peak 2.7 GB in use), model server footprint 3.4 GB, worst pressure warn
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-04-1110-m1pro-16g-parson-json-pointer-multi-long

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant medium)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 6m04s wall clock
- bonsai 0.3.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden pointer tests | FAIL (exit 1) | FAIL: pointer tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 1 (1 failed); tasks done: 0/1
- tool calls: 8 (1 errors)
- tokens processed: 4,481 in (+87,050 from cache), 1,226 out; peak context 21,218
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 34s in total, 34s per session
- generation speed: 6.1 tokens/s on average
- memory: wired peak 12.3 GB, available at least 0.7 GB, swap +0.5 GB (peak 4.3 GB in use), model server footprint 2.8 GB, worst pressure warn
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

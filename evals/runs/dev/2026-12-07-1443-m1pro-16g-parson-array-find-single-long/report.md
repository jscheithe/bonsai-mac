# 2026-12-07-1443-m1pro-16g-parson-array-find-single-long

- problem: `parson-array-find` (single-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- harness: kilo
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 5s wall clock
- bonsai 0.4.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden find tests | FAIL (exit 1) | FAIL: find tests do not link (missing or misdeclared API?) |

## Numbers

- no session logs were recorded for this run
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

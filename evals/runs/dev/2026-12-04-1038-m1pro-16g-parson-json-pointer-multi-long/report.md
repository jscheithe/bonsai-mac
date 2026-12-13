# 2026-12-04-1038-m1pro-16g-parson-json-pointer-multi-long

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant medium)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 4s wall clock
- bonsai 0.3.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden pointer tests | FAIL (exit 1) | FAIL: pointer tests do not link (missing or misdeclared API?) |

## Numbers

- no session logs were recorded for this run
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

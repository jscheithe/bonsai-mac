# 2026-12-08-0946-m1pro-16g-parson-json-pointer-multi-pi-fast64

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast64` (64K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 13s wall clock
- bonsai 0.5.0, pi 1.8.0, Apple M1 Pro · 16 GB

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

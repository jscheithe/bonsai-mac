# 2026-12-02-0019-parson-json-pointer-multi-long

- task: `parson-json-pointer` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 20m55s wall clock
- bonsai 2.0.0, kilo 7.8.32, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden pointer tests | FAIL (exit 1) | FAIL: pointer tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 1 (1 failed); tasks done: 0/1
- tool calls: 13 (0 errors)
- tokens processed: 43,600 in, 2,011 out; peak context 29,373
- compactions: 0
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

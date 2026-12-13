# 2026-12-06-1405-m1pro-16g-parson-json-pointer-multi-pi-fast48b

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast48b` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 4s wall clock
- bonsai 0.3.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden pointer tests | FAIL (exit 1) | FAIL: pointer tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 1 (0 failed); tasks done: 0/1
- tool calls: 0 (0 errors)
- tokens processed: 0 in, 0 out; peak context 0
- compactions: 0
- sessions ended at full context: 0
- memory: wired peak 2.2 GB, available at least 5.5 GB, swap +0.0 GB (peak 0.9 GB in use), model server footprint 4.1 GB, worst pressure normal
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

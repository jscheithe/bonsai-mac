# 2026-12-17-1223-m1pro-16g-semver-tests-multi-pi-bonsai-fast

- problem: `semver-tests` (multi-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `523c9df`
- status: **interrupted**, 26s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Ran 0 tests in 0.000s |
| hidden bugs caught | FAIL (exit 1) | semver checks: 0 passed, 50 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: 0/1
- tool calls: 0 (0 errors)
- tokens processed: 0 in, 0 out; peak context 0
- compactions: 0
- sessions ended at full context: 0
- memory: wired peak 11.1 GB, available at least 1.7 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 3.5 GB, worst pressure normal
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

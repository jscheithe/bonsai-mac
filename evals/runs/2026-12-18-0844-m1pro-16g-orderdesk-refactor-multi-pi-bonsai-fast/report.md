# 2026-12-18-0844-m1pro-16g-orderdesk-refactor-multi-pi-bonsai-fast

- problem: `orderdesk-refactor` (multi-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `9080650`
- status: **interrupted**, 43s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Ran 15 tests in 0.000s |
| hidden shop tests | FAIL (exit 1) | shop tests: 0 passed, 71 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: 0/1
- tool calls: 0 (0 errors)
- tokens processed: 0 in, 0 out; peak context 0
- compactions: 0
- sessions ended at full context: 0
- memory: wired peak 10.8 GB, available at least 1.8 GB, swap +0.0 GB (peak 0.3 GB in use), model server footprint 4.1 GB, worst pressure normal
- power (the whole Mac): peak 46 W, average 42 W, 0.35 Wh
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

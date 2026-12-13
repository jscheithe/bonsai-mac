# 2026-12-06-1802-m1pro-16g-parson-json-pointer-multi-pi-long

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 1m33s wall clock
- bonsai 0.3.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden pointer tests | FAIL (exit 1) | FAIL: pointer tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 1 (0 failed); tasks done: 0/1
- tool calls: 3 (0 errors)
- tokens processed: 4,001 in, 120 out; peak context 4,121
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 1m18s in total, 1m18s per session
- generation speed: 8.3 tokens/s on average
- model time: 0 min generating (120 tokens at 8.6 t/s), 1 min reading prompts (4,001 tokens) over 1 requests
- memory: wired peak 14.3 GB, available at least 0.2 GB, swap +0.2 GB (peak 3.6 GB in use), model server footprint 2.5 GB, worst pressure warn
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-07-1444-m1pro-16g-parson-array-find-multi-pi-long

- problem: `parson-array-find` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 1m31s wall clock
- bonsai 0.4.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden find tests | FAIL (exit 1) | FAIL: find tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 1 (0 failed); tasks done: 0/1
- tool calls: 3 (0 errors)
- tokens processed: 4,007 in, 127 out; peak context 4,134
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m20s in total, 1m20s per session
- generation speed: 8.1 tokens/s on average
- model time: 0 min generating (127 tokens at 7.9 t/s), 1 min reading prompts (4,007 tokens) over 1 requests; tools ran 0 min
- thinking: 100% of the generated text was reasoning; 0 of 1 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.6 GB, available at least 1.4 GB, swap +0.0 GB (peak 0.4 GB in use), model server footprint 2.6 GB, worst pressure normal
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

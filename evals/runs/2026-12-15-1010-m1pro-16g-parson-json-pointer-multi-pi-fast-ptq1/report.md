# 2026-12-15-1010-m1pro-16g-parson-json-pointer-multi-pi-fast-ptq1

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast-ptq1` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 4m31s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden pointer tests | FAIL (exit 1) | FAIL: pointer tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 1 (0 failed); tasks done: 0/1
- tool calls: 7 (0 errors)
- tokens processed: 8,174 in (+10,913 from cache), 829 out; peak context 9,001
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m27s in total, 1m27s per session
- generation speed: 14.1 tokens/s on average
- model time: 1 min generating (829 tokens at 14.1 t/s), 3 min reading prompts (8,174 tokens) over 3 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 14.0
- thinking: 93% of the generated text was reasoning; 0 of 3 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.0 GB, available at least 1.6 GB, swap +0.0 GB (peak 0.0 GB in use), model server footprint 4.1 GB, worst pressure normal
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

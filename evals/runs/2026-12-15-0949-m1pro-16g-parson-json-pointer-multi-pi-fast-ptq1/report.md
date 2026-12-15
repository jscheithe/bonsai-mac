# 2026-12-15-0949-m1pro-16g-parson-json-pointer-multi-pi-fast-ptq1

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast-ptq1` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 6m23s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden pointer tests | FAIL (exit 1) | FAIL: pointer tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 1 (0 failed); tasks done: 0/1
- tool calls: 10 (0 errors)
- tokens processed: 9,299 in (+44,886 from cache), 2,615 out; peak context 11,908
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m23s in total, 1m23s per session
- generation speed: 13.8 tokens/s on average
- model time: 3 min generating (2,615 tokens at 13.5 t/s), 3 min reading prompts (9,299 tokens) over 7 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.5
- thinking: 100% of the generated text was reasoning; 0 of 7 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.7 GB, available at least 0.8 GB, swap +0.0 GB (peak 0.0 GB in use), model server footprint 4.2 GB, worst pressure warn
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

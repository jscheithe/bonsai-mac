# 2026-12-08-1501-m1pro-16g-parson-json-pointer-multi-pi-fast

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 11m50s wall clock
- bonsai 0.5.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden pointer tests | FAIL (exit 1) | FAIL: pointer tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 1 (0 failed); tasks done: 0/1
- tool calls: 11 (0 errors)
- tokens processed: 7,387 in (+33,093 from cache), 3,287 out; peak context 14,284
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 23s in total, 23s per session
- generation speed: 8.7 tokens/s on average
- model time: 6 min generating (3,287 tokens at 8.5 t/s), 2 min reading prompts (7,387 tokens) over 5 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5
- thinking: 98% of the generated text was reasoning; 0 of 5 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.3 GB, available at least 1.0 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 4.1 GB, worst pressure normal
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

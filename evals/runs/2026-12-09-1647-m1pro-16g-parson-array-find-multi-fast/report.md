# 2026-12-09-1647-m1pro-16g-parson-array-find-multi-fast

- problem: `parson-array-find` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: kilo
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 22m36s wall clock
- bonsai 0.5.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden find tests | FAIL (exit 1) | FAIL: find tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 1 (0 failed); tasks done: 0/1
- tool calls: 2 (0 errors)
- tokens processed: 15,798 in, 171 out; peak context 15,969
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 10m56s in total, 10m56s per session
- generation speed: 8.1 tokens/s on average
- model time: 1 min generating (487 tokens at 6.2 t/s), 10 min reading prompts (34,343 tokens) over 2 requests; tools ran 0 min
- generation speed by context (t/s): 16–24K 6.3
- thinking: 100% of the generated text was reasoning; 0 of 1 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.6 GB, available at least 0.6 GB, swap +0.0 GB (peak 1.8 GB in use), model server footprint 3.8 GB, worst pressure warn
- files changed: none

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

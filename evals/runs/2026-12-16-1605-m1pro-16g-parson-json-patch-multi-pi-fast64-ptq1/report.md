# 2026-12-16-1605-m1pro-16g-parson-json-patch-multi-pi-fast64-ptq1

- problem: `parson-json-patch` (multi-session), model `bonsai/bonsai-fast64-ptq1` (64K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 24m02s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden patch tests | FAIL (exit 1) | FAIL: patch tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 2 (0 failed); tasks done: 1/8
- tool calls: 23 (0 errors)
- tokens processed: 19,569 in (+236,847 from cache), 11,271 out; peak context 30,052
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m39s in total, 49s per session
- generation speed: 13.6 tokens/s on average
- model time: 16 min generating (11,271 tokens at 12.0 t/s), 7 min reading prompts (19,569 tokens) over 16 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.6, 16–24K 12.3, 24–32K 11.6
- thinking: 89% of the generated text was reasoning; 0 of 16 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.6 GB, available at least 0.6 GB, swap +0.7 GB (peak 1.2 GB in use), model server footprint 5.3 GB, worst pressure warn
- files changed: none

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 16:06 | T0 | done | 22m06s | 21 | 30.1K  45% | 12.7 | 12.2 GB |  | 1m21s |
| 02 | 16:28 | T1 | interrupted | 1m47s | 2 | 4.3K   6% | 14.4 | 12.6 GB | +0.7 | 17s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

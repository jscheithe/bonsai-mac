# 2026-12-16-0629-m1pro-16g-parson-json-patch-multi-pi-fast-qwen4

- problem: `parson-json-patch` (multi-session), model `bonsai/bonsai-fast-qwen4` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 15m50s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden patch tests | FAIL (exit 1) | FAIL: patch tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 2 (0 failed); tasks done: 1/11
- tool calls: 28 (0 errors)
- tokens processed: 27,921 in (+277,903 from cache), 11,192 out; peak context 27,915
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m00s in total, 30s per session
- generation speed: 18.4 tokens/s on average
- model time: 10 min generating (11,192 tokens at 19.5 t/s), 5 min reading prompts (27,921 tokens) over 22 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 18.2, 16–24K 19.3, 24–32K 20.3
- thinking: 92% of the generated text was reasoning; 2 of 22 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.6 GB, available at least 0.7 GB, swap +0.0 GB (peak 0.9 GB in use), model server footprint 1.8 GB, worst pressure warn
- files changed: none

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 06:29 | T0 | done | 11m46s | 20 | 27.9K  56% | 19.7 | 12.4 GB |  | 47s |
| 02 | 06:41 | T1 | interrupted | 3m52s | 8 | 14.6K  29% | 17.1 | 12.6 GB |  | 13s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

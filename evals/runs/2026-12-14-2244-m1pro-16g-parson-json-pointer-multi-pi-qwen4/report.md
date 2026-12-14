# 2026-12-14-2244-m1pro-16g-parson-json-pointer-multi-pi-qwen4

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-qwen4` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 25m41s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 366 |
| hidden pointer tests | FAIL (exit 1) | FAIL: pointer tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 3 (0 failed); tasks done: 2/5
- tool calls: 50 (2 errors)
- tokens processed: 32,498 in (+579,407 from cache), 21,761 out; peak context 25,997
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m10s in total, 23s per session
- generation speed: 19.4 tokens/s on average
- model time: 19 min generating (21,761 tokens at 18.8 t/s), 6 min reading prompts (32,498 tokens) over 39 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 19.5, 16–24K 18.4, 24–32K 19.9
- thinking: 95% of the generated text was reasoning; 3 of 39 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 13.0 GB, available at least 0.5 GB, swap +0.5 GB (peak 1.1 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 22:45 | T0 | done | 10m18s | 18 | 24.7K  50% | 19.0 | 13.0 GB | +0.5 | 46s |
| 02 | 22:55 | T1 | done | 13m28s | 25 (2✗) | 26.0K  52% | 18.8 | 12.2 GB |  | 10s |
| 03 | 23:08 | T2 | interrupted | 1m38s | 7 | 9.3K  18% | 20.6 | 12.6 GB |  | 13s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

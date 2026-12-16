# 2026-12-16-1452-m1pro-16g-parson-json-pointer-multi-pi-qwen4-lite

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-qwen4-lite` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 1h13m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 448 |
| hidden pointer tests | FAIL (exit 133) | ~/s/bonsai/evals/problems/parson-json-pointer/check/run.sh: line 16: 40031 Trac… |

## Numbers

- sessions: 6 (0 failed); tasks done: 6/6
- tool calls: 102 (1 errors)
- tokens processed: 87,232 in (+1,400,305 from cache), 49,411 out; peak context 35,006
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 2m41s in total, 26s per session
- generation speed: 16.2 tokens/s on average
- model time: 48 min generating (49,411 tokens at 17.2 t/s), 25 min reading prompts (87,232 tokens) over 96 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 16.3, 16–24K 18.0, 24–32K 17.1, 32–40K 18.2
- thinking: 92% of the generated text was reasoning; 4 of 96 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.1 GB, available at least 1.5 GB, swap +0.0 GB (peak 0.5 GB in use), model server footprint 1.9 GB, worst pressure normal
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 14:52 | T0 | done | 8m06s | 11 | 14.8K  30% | 15.4 | 10.5 GB |  | 1m20s |
| 02 | 15:00 | T1 | done | 15m11s | 21 | 25.6K  52% | 15.0 | 10.4 GB |  | 15s |
| 03 | 15:15 | T2 | done | 8m24s | 12 | 16.2K  33% | 15.9 | 11.1 GB |  | 16s |
| 04 | 15:24 | T3 | done | 12m31s | 26 | 24.5K  49% | 16.0 | 10.5 GB |  | 16s |
| 05 | 15:36 | T4 | done | 26m28s | 27 (1✗) | 35.0K  71% | 16.8 | 10.9 GB |  | 19s |
| 06 | 16:03 | T5 | done | 2m39s | 5 | 10.0K  20% | 17.9 | 10.5 GB |  | 13s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-16-2156-m1pro-16g-parson-json-pointer-multi-pi-bonsai-fast

- problem: `parson-json-pointer` (multi-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 1h23m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 436 |
| hidden pointer tests | FAIL (exit 1) | pointer tests: 43 passed, 1 failed |

## Numbers

- sessions: 6 (0 failed); tasks done: 6/6
- tool calls: 99 (0 errors)
- tokens processed: 68,279 in (+1,192,626 from cache), 45,049 out; peak context 28,041
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 2m52s in total, 28s per session
- generation speed: 13.0 tokens/s on average
- model time: 60 min generating (45,049 tokens at 12.6 t/s), 23 min reading prompts (68,279 tokens) over 82 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.4, 16–24K 12.4, 24–32K 11.8
- thinking: 92% of the generated text was reasoning; 7 of 82 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.6 GB, available at least 1.0 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 4.2 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 21:56 | T0 | done | 19m03s | 18 | 24.1K  49% | 12.9 | 11.0 GB |  | 1m25s |
| 02 | 22:15 | T1 | done | 21m00s | 27 | 28.0K  57% | 12.5 | 10.9 GB |  | 15s |
| 03 | 22:36 | T2 | done | 13m57s | 19 | 21.4K  43% | 13.0 | 10.9 GB |  | 14s |
| 04 | 22:50 | T3 | done | 16m30s | 15 | 24.4K  49% | 12.9 | 11.6 GB |  | 15s |
| 05 | 23:06 | T4 | done | 9m31s | 14 | 17.9K  36% | 13.2 | 10.9 GB |  | 16s |
| 06 | 23:16 | T5 | done | 3m20s | 6 | 10.3K  21% | 13.7 | 10.9 GB |  | 23s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

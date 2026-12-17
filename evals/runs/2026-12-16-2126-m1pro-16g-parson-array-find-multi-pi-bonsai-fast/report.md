# 2026-12-16-2126-m1pro-16g-parson-array-find-multi-pi-bonsai-fast

- problem: `parson-array-find` (multi-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 29m47s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 382 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 3 (0 failed); tasks done: 3/3
- tool calls: 49 (0 errors)
- tokens processed: 25,694 in (+372,141 from cache), 16,626 out; peak context 17,779
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 2m03s in total, 41s per session
- generation speed: 13.4 tokens/s on average
- model time: 21 min generating (16,626 tokens at 13.3 t/s), 9 min reading prompts (25,694 tokens) over 36 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.4, 16–24K 12.9
- thinking: 89% of the generated text was reasoning; 1 of 36 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.2 GB, available at least 1.3 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 4.1 GB, worst pressure normal
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 21:26 | T0 | done | 12m50s | 17 | 17.8K  36% | 13.3 | 11.2 GB |  | 1m37s |
| 02 | 21:39 | T1 | done | 6m45s | 18 | 13.1K  26% | 13.5 | 11.1 GB |  | 14s |
| 03 | 21:46 | T2 | done | 10m05s | 14 | 16.0K  32% | 13.4 | 11.0 GB |  | 11s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

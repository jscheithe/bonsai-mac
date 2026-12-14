# 2026-12-13-1809-m1pro-16g-parson-json-pointer-multi-pi-fast

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 1h49m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 454 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 6 (0 failed); tasks done: 6/6
- tool calls: 106 (1 errors)
- tokens processed: 65,091 in (+1,316,294 from cache), 44,117 out; peak context 31,908
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 3m25s in total, 34s per session
- generation speed: 8.4 tokens/s on average
- model time: 1.5 h generating (44,117 tokens at 8.2 t/s), 19 min reading prompts (65,091 tokens) over 86 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.1, 24–32K 7.7
- thinking: 91% of the generated text was reasoning; 7 of 86 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 13.2 GB, available at least 0.5 GB, swap +1.4 GB (peak 1.6 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 18:09 | T0 | done | 19m56s | 16 | 20.2K  41% | 8.5 | 12.7 GB | +0.1 | 1m18s |
| 02 | 18:29 | T1 | done | 28m39s | 24 | 27.2K  55% | 8.1 | 12.3 GB | +0.2 | 21s |
| 03 | 18:58 | T2 | done | 12m51s | 15 | 17.1K  34% | 8.5 | 12.2 GB |  | 22s |
| 04 | 19:11 | T3 | done | 31m12s | 29 (1✗) | 31.9K  64% | 8.0 | 13.2 GB | +1.4 | 21s |
| 05 | 19:42 | T4 | done | 11m56s | 12 | 17.8K  36% | 8.5 | 12.6 GB |  | 23s |
| 06 | 19:54 | T5 | done | 4m57s | 10 | 10.7K  21% | 8.6 | 12.6 GB |  | 37s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

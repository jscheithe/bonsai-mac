# 2026-12-08-0504-m1pro-16g-parson-json-pointer-multi-pi-fast

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant low)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **stopped** (T6 filled the context 3 sessions in a row: split it in .bonsai/state.json or use a profile with a larger window), 4h41m wall clock
- bonsai 0.5.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 467 |
| hidden pointer tests | FAIL (exit 1) | pointer tests: 43 passed, 1 failed |

## Numbers

- sessions: 9 (0 failed); tasks done: 6/7
- tool calls: 196 (14 errors)
- tokens processed: 144,017 in (+3,128,493 from cache), 111,597 out; peak context 44,070
- compactions: 0
- sessions ended at full context: 3
- session start-up (until the first answer, mostly prefill of the agent's prompt): 6m00s in total, 40s per session
- generation speed: 8.2 tokens/s on average
- model time: 3.9 h generating (111,597 tokens at 7.9 t/s), 44 min reading prompts (144,017 tokens) over 160 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.1, 24–32K 7.7, 32–40K 7.4, 40–48K 7.1
- thinking: 93% of the generated text was reasoning; 12 of 160 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 13.1 GB, available at least 0.6 GB, swap +0.6 GB (peak 2.0 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: debug_mb, debug_mb.c, parson.c, parson.h, tests.c
- **outside the allowed files:** debug_mb, debug_mb.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 05:04 | T0 | done | 18m38s | 14 (1✗) | 19.2K  39% | 8.5 | 12.4 GB | +0.2 | 1m18s |
| 02 | 05:23 | T1 | done | 12m34s | 16 | 15.9K  32% | 8.5 | 12.4 GB |  | 22s |
| 03 | 05:35 | T2 | done | 27m22s | 20 (4✗) | 25.4K  51% | 8.2 | 12.4 GB | +0.1 | 19s |
| 04 | 06:03 | T3 | done | 28m06s | 22 (1✗) | 26.0K  52% | 8.2 | 12.4 GB |  | 16s |
| 05 | 06:31 | T4 | done | 13m45s | 17 | 20.0K  40% | 8.4 | 12.4 GB |  | 22s |
| 06 | 06:44 | T5 | done | 18m56s | 18 (1✗) | 22.7K  46% | 8.3 | 12.4 GB |  | 21s |
| 07 | 07:03 | T6 | context full | 51m36s | 33 (2✗) | 43.9K  89% | 7.8 | 12.4 GB | +0.3 | 21s |
| 08 | 07:55 | T6 | context full | 51m34s | 29 (4✗) | 44.1K  89% | 7.7 | 12.8 GB |  | 1m18s |
| 09 | 08:47 | T6 | context full | 58m30s | 27 (1✗) | 43.1K  87% | 7.8 | 13.1 GB | +0.6 | 1m18s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

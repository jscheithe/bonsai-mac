# 2026-12-15-1909-m1pro-16g-parson-json-pointer-multi-pi-fast-ptq1

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast-ptq1` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 1h30m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 396 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 5 (0 failed); tasks done: 4/5
- tool calls: 105 (4 errors)
- tokens processed: 78,937 in (+1,344,173 from cache), 45,578 out; peak context 34,733
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 2m55s in total, 35s per session
- generation speed: 13.0 tokens/s on average
- model time: 1.0 h generating (45,578 tokens at 12.2 t/s), 27 min reading prompts (78,937 tokens) over 77 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.5, 16–24K 12.4, 24–32K 11.6, 32–40K 11.0
- thinking: 94% of the generated text was reasoning; 6 of 77 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.4 GB, available at least 1.1 GB, swap +0.2 GB (peak 0.2 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 19:09 | T0 | done | 13m11s | 14 | 20.2K  41% | 13.2 | 11.2 GB |  | 1m26s |
| 02 | 19:23 | T1 | done | 37m01s | 35 (4✗) | 34.7K  70% | 12.1 | 10.8 GB |  | 20s |
| 03 | 20:00 | T2 | done | 19m05s | 27 | 26.1K  53% | 12.7 | 10.8 GB |  | 29s |
| 04 | 20:19 | T3 | done | 20m02s | 26 | 27.8K  56% | 12.5 | 11.4 GB | +0.2 | 19s |
| 05 | 20:39 | T4 | interrupted | 40s | 3 | 4.2K   8% | 14.3 | 11.0 GB |  | 19s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

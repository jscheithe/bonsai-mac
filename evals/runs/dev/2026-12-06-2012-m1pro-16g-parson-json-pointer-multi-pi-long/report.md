# 2026-12-06-2012-m1pro-16g-parson-json-pointer-multi-pi-long

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 8h28m wall clock
- bonsai 0.3.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 429 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 16 (0 failed); tasks done: 16/16
- tool calls: 302 (21 errors)
- tokens processed: 228,854 in (+5,350,206 from cache), 149,443 out; peak context 53,703
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 11m41s in total, 43s per session
- generation speed: 6.6 tokens/s on average
- model time: 7.3 h generating (149,443 tokens at 5.7 t/s), 1.2 h reading prompts (228,854 tokens) over 260 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 7.0, 16–24K 6.3, 24–32K 5.6, 32–40K 5.0, 40–48K 4.6, 48–64K 4.2
- thinking: 91% of the generated text was reasoning; 15 of 260 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.1 GB, available at least 0.7 GB, swap +0.2 GB (peak 1.0 GB in use), model server footprint 3.0 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Sun 20:12 | T0 | done | 27m38s | 15 | 22.8K  23% | 6.9 | 12.0 GB | +0.2 | 1m20s |
| 02 | Sun 20:40 | T1 | done | 4m52s | 9 | 11.0K  11% | 7.5 | 11.5 GB |  | 23s |
| 03 | Sun 20:44 | T2 | done | 12m47s | 14 | 15.7K  15% | 7.1 | 11.5 GB |  | 22s |
| 04 | Sun 20:57 | T3 | done | 17m10s | 12 | 16.9K  17% | 7.1 | 11.9 GB |  | 39s |
| 05 | Sun 21:14 | T4 | done | 12m22s | 11 | 14.8K  15% | 7.2 | 11.2 GB |  | 24s |
| 06 | Sun 21:27 | T5 | continues | 1h51m | 35 (7✗) | 52.7K  53% | 5.4 | 11.3 GB |  | 39s |
| 07 | Sun 23:18 | T5 | done | 1h59m | 43 (7✗) | 53.7K  54% | 5.4 | 12.1 GB | +0.2 | 1m16s |
| 08 | Mon 01:18 | T5c | done | 41m04s | 23 (5✗) | 29.0K  29% | 6.1 | 11.3 GB |  | 1m33s |
| 09 | Mon 01:59 | T6 | done | 8m49s | 11 | 16.3K  16% | 7.0 | 11.2 GB |  | 22s |
| 10 | Mon 02:08 | T7 | done | 11m25s | 13 | 17.3K  17% | 6.9 | 11.2 GB |  | 22s |
| 11 | Mon 02:19 | T8 | done | 19m34s | 22 | 23.7K  24% | 6.5 | 11.3 GB |  | 40s |
| 12 | Mon 02:39 | T9 | done | 9m57s | 12 | 17.2K  17% | 6.9 | 11.3 GB |  | 39s |
| 13 | Mon 02:49 | T10 | done | 16m35s | 16 | 21.1K  21% | 6.6 | 11.2 GB |  | 21s |
| 14 | Mon 03:06 | T11 | done | 14m37s | 12 | 19.5K  19% | 6.8 | 11.2 GB |  | 22s |
| 15 | Mon 03:20 | T12 | done | 1h07m | 43 (2✗) | 43.8K  44% | 5.5 | 11.3 GB |  | 38s |
| 16 | Mon 04:28 | T13 | done | 12m29s | 11 | 17.5K  17% | 6.9 | 11.2 GB |  | 1m32s |

## ⚠ Possible access to hidden checks

The agent's tool calls touched the problem's hidden checks, reference solution or other
runs. The result may not be a fair measurement:

- iter-11: `grep` "json_array_init|json_array_add_string|json_object_set_array" in . (output mentions `evals/runs`)

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

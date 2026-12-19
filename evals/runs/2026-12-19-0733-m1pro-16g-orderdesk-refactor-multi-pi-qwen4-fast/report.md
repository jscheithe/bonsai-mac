# 2026-12-19-0733-m1pro-16g-orderdesk-refactor-multi-pi-qwen4-fast

- problem: `orderdesk-refactor` (multi-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `9080650`
- status: **complete**, 2h44m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Ran 124 tests in 0.010s |
| hidden shop tests | FAIL (exit 1) | shop tests: 53 passed, 18 failed |

## Numbers

- sessions: 18 (0 failed); tasks done: 18/18
- tool calls: 246 (6 errors)
- tokens processed: 323,717 in (+3,133,983 from cache), 98,452 out; peak context 36,196
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 16m04s in total, 53s per session
- generation speed: 16.9 tokens/s on average
- model time: 1.6 h generating (98,452 tokens at 17.1 t/s), 1.1 h reading prompts (323,717 tokens) over 215 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 16.4, 16–24K 17.1, 24–32K 17.9, 32–40K 17.6
- thinking: 91% of the generated text was reasoning; 9 of 215 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.3 GB, available at least 0.7 GB, swap +0.1 GB (peak 0.3 GB in use), model server footprint 1.9 GB, worst pressure warn
- power (the whole Mac): peak 36 W, average 26 W, 71 Wh
- files changed: orderdesk.py, shop/__init__.py, shop/catalog.py, shop/errors.py, shop/inventory.py, shop/orders.py, shop/pricing.py, shop/storage.py, tests/test_catalog.py, tests/test_errors.py, tests/test_inventory.py, tests/test_orders.py, tests/test_pricing.py, tests/test_storage.py

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 07:33 | T0 | done | 9m50s | 10 | 19.6K  39% | 16.6 | 11.8 GB |  | 56s |
| 02 | 07:43 | T1 | done | 3m23s | 8 | 11.9K  24% | 18.6 | 11.8 GB |  | 53s |
| 03 | 07:46 | T2 | done | 5m07s | 12 (2✗) | 14.2K  28% | 16.6 | 11.8 GB |  | 52s |
| 04 | 07:52 | T3 | done | 5m23s | 13 | 14.5K  29% | 17.2 | 11.8 GB |  | 53s |
| 05 | 07:57 | T4 | done | 6m46s | 10 | 16.9K  34% | 15.2 | 11.9 GB |  | 54s |
| 06 | 08:04 | T5 | done | 7m26s | 12 | 18.7K  37% | 15.3 | 11.8 GB |  | 54s |
| 07 | 08:11 | T6 | done | 9m07s | 16 | 16.5K  33% | 16.1 | 11.9 GB |  | 1m06s |
| 08 | 08:20 | T7 | done | 5m07s | 11 | 15.5K  31% | 16.9 | 11.8 GB |  | 54s |
| 09 | 08:25 | T8 | done | 6m35s | 10 | 16.9K  34% | 14.6 | 11.8 GB |  | 54s |
| 10 | 08:32 | T9 | done | 4m48s | 9 | 15.1K  30% | 15.7 | 11.8 GB |  | 57s |
| 11 | 08:37 | T10 | done | 11m42s | 22 | 24.7K  50% | 16.2 | 12.2 GB | +0.1 | 54s |
| 12 | 08:49 | T11 | done | 6m31s | 9 | 19.9K  40% | 18.9 | 12.3 GB |  | 54s |
| 13 | 08:55 | T12 | done | 4m21s | 9 | 16.4K  33% | 18.9 | 11.9 GB |  | 44s |
| 14 | 08:59 | T13 | done | 8m45s | 16 | 21.5K  43% | 17.3 | 11.9 GB |  | 47s |
| 15 | 09:08 | T14 | done | 26m58s | 25 | 34.5K  70% | 17.4 | 12.2 GB |  | 43s |
| 16 | 09:35 | T15 | done | 23m58s | 18 (1✗) | 36.2K  73% | 17.7 | 11.9 GB |  | 54s |
| 17 | 09:59 | T16 | done | 11m03s | 22 | 25.7K  52% | 17.6 | 12.0 GB |  | 54s |
| 18 | 10:10 | T17 | done | 7m18s | 14 (3✗) | 19.4K  39% | 16.8 | 11.9 GB |  | 52s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-12-0230-m1pro-16g-orderdesk-refactor-multi-pi-fast

- problem: `orderdesk-refactor` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `9080650`
- status: **complete**, 3h47m wall clock
- bonsai 0.5.1, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Ran 180 tests in 0.011s |
| hidden shop tests | FAIL (exit 1) | shop tests: 69 passed, 2 failed |

## Numbers

- sessions: 11 (0 failed); tasks done: 11/11
- tool calls: 161 (4 errors)
- tokens processed: 174,833 in (+2,017,807 from cache), 84,551 out; peak context 35,802
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 5m34s in total, 30s per session
- generation speed: 8.2 tokens/s on average
- model time: 2.9 h generating (84,551 tokens at 8.0 t/s), 51 min reading prompts (174,833 tokens) over 119 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.1, 24–32K 7.7, 32–40K 7.5
- thinking: 91% of the generated text was reasoning; 10 of 119 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.8 GB, available at least 0.6 GB, swap +0.1 GB (peak 1.4 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: orderdesk.py, shop/__init__.py, shop/catalog.py, shop/errors.py, shop/inventory.py, shop/orders.py, shop/pricing.py, shop/storage.py, tests/test_catalog.py, tests/test_errors.py, tests/test_inventory.py, tests/test_orders.py, tests/test_pricing.py, tests/test_storage.py

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 02:30 | T0 | done | 20m35s | 12 | 23.5K  47% | 8.3 | 12.6 GB |  | 1m21s |
| 02 | 02:51 | T1 | done | 8m00s | 14 | 15.2K  30% | 8.5 | 12.6 GB |  | 38s |
| 03 | 02:59 | T2 | done | 13m57s | 13 | 19.4K  39% | 8.3 | 12.6 GB |  | 21s |
| 04 | 03:13 | T3 | done | 20m11s | 15 | 23.5K  47% | 8.2 | 12.7 GB |  | 23s |
| 05 | 03:33 | T4 | done | 19m47s | 15 (1✗) | 23.7K  48% | 8.2 | 12.8 GB |  | 20s |
| 06 | 03:53 | T5 | done | 21m19s | 16 | 25.2K  51% | 8.2 | 12.6 GB |  | 22s |
| 07 | 04:14 | T6 | done | 15m52s | 13 (1✗) | 22.9K  46% | 8.2 | 12.7 GB |  | 37s |
| 08 | 04:30 | T7 | done | 34m33s | 16 | 33.2K  67% | 7.9 | 12.6 GB |  | 22s |
| 09 | 05:04 | T8 | done | 22m45s | 14 | 25.4K  51% | 8.1 | 12.6 GB |  | 20s |
| 10 | 05:27 | T9 | done | 38m51s | 20 (1✗) | 35.8K  72% | 7.9 | 12.6 GB |  | 24s |
| 11 | 06:06 | T10 | done | 11m04s | 13 (1✗) | 20.1K  40% | 8.3 | 12.5 GB |  | 22s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

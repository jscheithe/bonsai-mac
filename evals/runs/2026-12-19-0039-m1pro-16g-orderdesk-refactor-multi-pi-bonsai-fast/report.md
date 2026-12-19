# 2026-12-19-0039-m1pro-16g-orderdesk-refactor-multi-pi-bonsai-fast

- problem: `orderdesk-refactor` (multi-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `9080650`
- status: **complete**, 2h45m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Ran 141 tests in 0.011s |
| hidden shop tests | pass | shop tests: 71 passed, 0 failed |

## Numbers

- sessions: 9 (0 failed); tasks done: 9/9
- tool calls: 154 (1 errors)
- tokens processed: 151,333 in (+2,087,509 from cache), 82,766 out; peak context 37,412
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 3m38s in total, 24s per session
- generation speed: 12.5 tokens/s on average
- model time: 1.9 h generating (82,766 tokens at 12.2 t/s), 52 min reading prompts (151,333 tokens) over 117 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.2, 16–24K 12.4, 24–32K 11.7, 32–40K 10.9
- thinking: 93% of the generated text was reasoning; 14 of 117 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 10.8 GB, available at least 1.4 GB, swap +0.0 GB (peak 0.1 GB in use), model server footprint 4.3 GB, worst pressure normal
- power (the whole Mac): peak 45 W, average 41 W, 112 Wh
- files changed: orderdesk.py, shop/__init__.py, shop/catalog.py, shop/errors.py, shop/inventory.py, shop/orders.py, shop/pricing.py, shop/storage.py, tests/test_catalog.py, tests/test_inventory.py, tests/test_orders.py, tests/test_pricing.py, tests/test_storage.py

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 00:39 | T0 | done | 18m16s | 12 | 22.6K  45% | 12.8 | 10.7 GB |  | 1m27s |
| 02 | 00:57 | T1 | done | 9m55s | 16 | 18.3K  37% | 13.0 | 10.7 GB |  | 14s |
| 03 | 01:07 | T2 | done | 14m42s | 17 | 23.6K  48% | 12.7 | 10.7 GB |  | 14s |
| 04 | 01:22 | T3 | done | 14m48s | 17 | 25.5K  51% | 12.4 | 10.8 GB |  | 13s |
| 05 | 01:37 | T4 | done | 15m31s | 14 | 22.3K  45% | 12.7 | 10.8 GB |  | 24s |
| 06 | 01:52 | T5 | done | 10m18s | 16 | 19.5K  39% | 12.8 | 10.7 GB |  | 13s |
| 07 | 02:03 | T6 | done | 26m51s | 26 | 33.1K  67% | 11.8 | 10.7 GB |  | 24s |
| 08 | 02:30 | T7 | done | 15m19s | 14 | 24.5K  49% | 12.4 | 10.7 GB |  | 14s |
| 09 | 02:45 | T8 | done | 40m12s | 22 (1✗) | 37.4K  76% | 12.0 | 10.8 GB |  | 13s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

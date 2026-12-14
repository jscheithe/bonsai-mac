# 2026-12-13-1959-m1pro-16g-signup-a11y-multi-pi-fast

- problem: `signup-a11y` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `5c4869a`
- status: **complete**, 3h28m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| node tests | pass | ℹ tests 34 |
| hidden signup checks | pass | signup checks: 35 passed, 0 failed |

## Numbers

- sessions: 10 (0 failed); tasks done: 10/10
- tool calls: 180 (3 errors)
- tokens processed: 136,309 in (+2,487,813 from cache), 81,904 out; peak context 32,449
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 4m32s in total, 27s per session
- generation speed: 8.2 tokens/s on average
- model time: 2.8 h generating (81,904 tokens at 8.2 t/s), 40 min reading prompts (136,309 tokens) over 144 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.4, 16–24K 8.2, 24–32K 7.8, 32–40K 7.5
- thinking: 92% of the generated text was reasoning; 11 of 144 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.9 GB, available at least 0.6 GB, swap +0.2 GB (peak 0.8 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: app.js, index.html, styles.css, test/accessibility.test.js, test/app.test.js, test/styles.test.js, test/validate.test.js, validate.js

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 19:59 | T0 | done | 25m35s | 15 | 19.8K  40% | 8.4 | 12.6 GB |  | 1m18s |
| 02 | 20:24 | T1 | done | 11m59s | 14 | 17.1K  34% | 8.4 | 12.3 GB |  | 21s |
| 03 | 20:36 | T2 | done | 20m06s | 20 (2✗) | 22.9K  46% | 8.2 | 12.4 GB |  | 21s |
| 04 | 20:56 | T3 | done | 16m25s | 14 | 19.9K  40% | 8.3 | 12.6 GB | +0.1 | 17s |
| 05 | 21:13 | T4 | done | 34m24s | 25 (1✗) | 30.0K  61% | 8.0 | 12.6 GB |  | 24s |
| 06 | 21:47 | T5 | done | 10m32s | 11 | 15.4K  31% | 8.5 | 12.7 GB | +0.1 | 22s |
| 07 | 21:58 | T6 | done | 36m10s | 25 | 32.4K  66% | 7.9 | 12.8 GB |  | 21s |
| 08 | 22:34 | T7 | done | 16m23s | 17 | 27.5K  55% | 8.1 | 12.7 GB |  | 21s |
| 09 | 22:50 | T8 | done | 26m23s | 26 | 26.7K  54% | 8.1 | 12.9 GB | +0.2 | 20s |
| 10 | 23:17 | T9 | done | 10m01s | 13 | 18.2K  37% | 8.4 | 12.8 GB |  | 21s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

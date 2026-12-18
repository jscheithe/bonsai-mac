# 2026-12-17-2144-m1pro-16g-signup-a11y-multi-pi-qwen4-fast

- problem: `signup-a11y` (multi-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `5c4869a`
- status: **complete**, 1h35m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| node tests | pass | ℹ tests 26 |
| hidden signup checks | pass | signup checks: 35 passed, 0 failed |

## Numbers

- sessions: 12 (0 failed); tasks done: 12/12
- tool calls: 144 (2 errors)
- tokens processed: 170,861 in (+1,788,944 from cache), 63,311 out; peak context 34,620
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 10m34s in total, 52s per session
- generation speed: 17.4 tokens/s on average
- model time: 59 min generating (63,311 tokens at 17.7 t/s), 35 min reading prompts (170,861 tokens) over 123 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 17.6, 16–24K 17.7, 24–32K 18.4, 32–40K 16.8
- thinking: 92% of the generated text was reasoning; 10 of 123 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.5 GB, available at least 0.7 GB, swap +0.1 GB (peak 0.3 GB in use), model server footprint 1.9 GB, worst pressure warn
- power (the whole Mac): peak 35 W, average 28 W, 44 Wh
- files changed: app.js, index.html, styles.css, test/colors.test.js, test/validate.test.js, validate.js

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 21:44 | T0 | done | 14m13s | 17 | 21.7K  44% | 16.9 | 12.0 GB |  | 56s |
| 02 | 21:58 | T1 | done | 3m47s | 7 | 12.5K  25% | 18.8 | 12.0 GB |  | 53s |
| 03 | 22:02 | T2 | done | 4m34s | 7 | 13.9K  28% | 18.1 | 12.0 GB |  | 53s |
| 04 | 22:07 | T3 | done | 5m31s | 11 | 14.0K  28% | 16.8 | 12.4 GB |  | 52s |
| 05 | 22:12 | T4 | done | 4m48s | 10 | 15.5K  31% | 15.8 | 12.1 GB |  | 51s |
| 06 | 22:17 | T5 | done | 6m23s | 10 | 18.3K  37% | 16.4 | 12.2 GB |  | 51s |
| 07 | 22:23 | T6 | done | 6m11s | 11 | 18.0K  36% | 17.9 | 12.2 GB |  | 50s |
| 08 | 22:30 | T7 | done | 20m51s | 16 | 34.6K  70% | 18.1 | 12.1 GB |  | 1m01s |
| 09 | 22:50 | T8 | done | 3m39s | 7 | 14.8K  30% | 16.3 | 12.1 GB |  | 51s |
| 10 | 22:54 | T9 | done | 13m46s | 28 (2✗) | 30.8K  62% | 17.9 | 12.3 GB |  | 46s |
| 11 | 23:08 | T10 | done | 5m34s | 8 | 18.1K  36% | 17.0 | 12.5 GB |  | 54s |
| 12 | 23:13 | T11 | done | 5m43s | 12 | 18.2K  37% | 18.9 | 12.3 GB |  | 51s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

# 2026-12-10-0023-m1pro-16g-signup-a11y-multi-pi-fast

- problem: `signup-a11y` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `5c4869a`
- status: **complete**, 3h18m wall clock
- bonsai 0.5.1, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| node tests | pass | ℹ tests 11 |
| hidden signup checks | pass | signup checks: 35 passed, 0 failed |

## Numbers

- sessions: 12 (0 failed); tasks done: 12/12
- tool calls: 141 (3 errors)
- tokens processed: 146,102 in (+1,763,953 from cache), 76,140 out; peak context 34,080
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 6m24s in total, 32s per session
- generation speed: 8.3 tokens/s on average
- model time: 2.6 h generating (76,140 tokens at 8.1 t/s), 42 min reading prompts (146,102 tokens) over 113 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.4, 16–24K 8.1, 24–32K 7.8, 32–40K 7.5
- thinking: 91% of the generated text was reasoning; 10 of 113 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.3 GB, available at least 0.7 GB, swap +0.0 GB (peak 0.5 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: app.js, index.html, styles.css, test/validate.test.js, validate.js

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 00:23 | T0 | done | 23m33s | 11 | 19.0K  38% | 8.4 | 12.2 GB |  | 1m25s |
| 02 | 00:47 | T1 | done | 13m00s | 10 | 17.8K  36% | 8.4 | 12.2 GB |  | 38s |
| 03 | 01:00 | T2 | done | 11m20s | 10 | 17.9K  36% | 8.4 | 12.1 GB |  | 18s |
| 04 | 01:11 | T3 | done | 7m55s | 8 | 15.5K  31% | 8.5 | 12.2 GB |  | 21s |
| 05 | 01:19 | T4 | done | 8m19s | 9 | 16.3K  33% | 8.4 | 12.2 GB |  | 22s |
| 06 | 01:27 | T5 | done | 6m34s | 8 | 15.2K  30% | 8.5 | 12.1 GB |  | 39s |
| 07 | 01:34 | T6 | done | 41m33s | 17 (3✗) | 34.1K  69% | 8.0 | 12.3 GB |  | 16s |
| 08 | 02:15 | T7 | done | 20m07s | 17 | 23.4K  47% | 8.2 | 12.2 GB |  | 24s |
| 09 | 02:35 | T8 | done | 24m01s | 11 | 25.5K  51% | 8.1 | 12.2 GB |  | 38s |
| 10 | 02:59 | T9 | done | 7m14s | 10 | 18.7K  37% | 8.3 | 12.2 GB |  | 21s |
| 11 | 03:07 | T10 | done | 20m32s | 17 | 26.1K  53% | 8.1 | 12.2 GB |  | 37s |
| 12 | 03:27 | T11 | done | 14m04s | 13 | 23.1K  47% | 8.2 | 12.2 GB |  | 21s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

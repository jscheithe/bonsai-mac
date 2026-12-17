# 2026-12-17-0338-m1pro-16g-signup-a11y-single-pi-bonsai-fast

- problem: `signup-a11y` (single-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `5c4869a`
- status: **complete**, 28m48s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| node tests | pass | ℹ tests 28 |
| hidden signup checks | pass | signup checks: 35 passed, 0 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 21 (1 errors)
- tokens processed: 10,402 in (+271,219 from cache), 19,296 out; peak context 26,711
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m10s in total, 1m10s per session
- generation speed: 12.7 tokens/s on average
- model time: 25 min generating (19,296 tokens at 12.8 t/s), 4 min reading prompts (10,402 tokens) over 17 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.5, 16–24K 12.4, 24–32K 11.7
- thinking: 92% of the generated text was reasoning; 4 of 17 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 10.9 GB, available at least 1.6 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 4.2 GB, worst pressure normal
- files changed: app.js, index.html, styles.css, test/validate.test.js, validate.js

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

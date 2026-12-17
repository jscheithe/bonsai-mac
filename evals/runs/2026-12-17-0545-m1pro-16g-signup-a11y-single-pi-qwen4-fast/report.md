# 2026-12-17-0545-m1pro-16g-signup-a11y-single-pi-qwen4-fast

- problem: `signup-a11y` (single-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `5c4869a`
- status: **complete**, 21m25s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| node tests | pass | ℹ tests 13 |
| hidden signup checks | pass | signup checks: 35 passed, 0 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 28 (0 errors)
- tokens processed: 9,297 in (+386,792 from cache), 19,278 out; peak context 28,553
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 48s in total, 48s per session
- generation speed: 16.4 tokens/s on average
- model time: 19 min generating (19,278 tokens at 16.8 t/s), 2 min reading prompts (9,297 tokens) over 23 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 18.1, 16–24K 16.0, 24–32K 16.2
- thinking: 90% of the generated text was reasoning; 2 of 23 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.1 GB, available at least 0.7 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: app.js, index.html, styles.css, test/validate.test.js, validate.js

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

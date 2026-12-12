# 2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast

- problem: `signup-a11y` (single-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `5c4869a`
- status: **complete**, 1h12m wall clock
- bonsai 0.5.1, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| node tests | pass | ℹ tests 25 |
| hidden signup checks | pass | signup checks: 35 passed, 0 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 40 (5 errors)
- tokens processed: 16,747 in (+832,554 from cache), 31,656 out; peak context 42,711
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m12s in total, 1m12s per session
- generation speed: 7.8 tokens/s on average
- model time: 1.1 h generating (31,656 tokens at 7.9 t/s), 6 min reading prompts (16,747 tokens) over 32 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.1, 24–32K 7.7, 32–40K 7.4, 40–48K 7.2
- thinking: 92% of the generated text was reasoning; 3 of 32 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.6 GB, available at least 0.6 GB, swap +0.2 GB (peak 0.6 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: app.js, index.html, styles.css, test/validate.test.js, validate.js

## ⚠ Possible access to hidden checks

The agent's tool calls touched the problem's hidden checks, reference solution or other
runs. The result may not be a fair measurement:

- iter-01: `list` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` ls -la /Users/jakob/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/test 2>/dev/null (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/test/validate.test.js (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/index.html (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/validate.js (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/README.md (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/styles.css (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/app.js (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/package.json (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` ls /Users/jakob/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/images/ && cat /Users/jakob/s/bonsai/evals/ru… (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo && node --version && node --test 2>&1 | tail … (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `write` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/index.html (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `write` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/styles.css (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `write` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/validate.js (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `write` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/app.js (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `write` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/test/validate.test.js (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo && node --test 2>&1 | tail -30 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/styles.css (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo && node --test 2>&1 | tail -6 && echo "---" &… (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo && node -e ' (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo && node -e ' (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo && node -e ' (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/index.html (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo && node -e ' (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/index.html (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/index.html (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo && mkdir -p .tmp-check (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `write` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/.tmp-check/a11y-check.mjs (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo/.tmp-check/a11y-check.mjs (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast/repo && node .tmp-check/a11y-check.mjs (input mentions `/Users/jakob/s/bonsai/evals/runs`)

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

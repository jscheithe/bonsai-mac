# 2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long

- problem: `parson-array-find` (single-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 49m22s wall clock
- bonsai 0.4.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 386 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 25 (2 errors)
- tokens processed: 24,161 in (+509,615 from cache), 13,911 out; peak context 37,708
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 52s in total, 52s per session
- generation speed: 5.8 tokens/s on average
- model time: 42 min generating (13,911 tokens at 5.6 t/s), 8 min reading prompts (24,161 tokens) over 22 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 7.5, 16–24K 6.0, 24–32K 5.6, 32–40K 5.1
- thinking: 86% of the generated text was reasoning; 1 of 22 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.4 GB, available at least 0.7 GB, swap +2.2 GB (peak 3.0 GB in use), model server footprint 2.9 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## ⚠ Possible access to hidden checks

The agent's tool calls touched the problem's hidden checks, reference solution or other
runs. The result may not be a fair measurement:

- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/parson.h (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` wc -l /Users/jakob/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/parson.c /Users/jakob/s/bonsai/evals… (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` grep -n "json_array_get_value\|json_value_equals\|json_array_get_count\|json_array_remove\|json_array_clear\|json_array_append_value" /User… (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/Makefile (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/parson.c:1515-1564 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/parson.c:2370-2429 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/tests.c (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/parson.h (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/parson.c:1557-1601 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` grep -n "json_value_equals\|json_array_get_count\|/* JSON Array API */\|/* JSON Object API */" /Users/jakob/s/bonsai/evals/runs/2026-12-07-… (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/parson.c:2430-2499 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/parson.c (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/tests.c (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/tests.c (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo && make test 2>&1 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/tests.c (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo && make test 2>&1 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo && grep -n "assert" parson.c | head; se… (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/tests.c (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo && make test 2>&1 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo/tests.c (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo && make test 2>&1 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo && make all 2>&1 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long/repo && git diff --stat && git diff (input mentions `/Users/jakob/s/bonsai/evals/runs`)

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

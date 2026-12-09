# 2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite

- problem: `parson-array-find` (single-session), model `bonsai/bonsai-lite` (48K, q4_0 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **timeout**, 1h00m wall clock
- bonsai 0.5.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 382 |
| hidden find tests | pass | find tests: 15 passed, 0 failed |

## Numbers

- sessions: 1 (1 failed); tasks done: n/a
- tool calls: 28 (3 errors)
- tokens processed: 24,777 in (+568,316 from cache), 15,140 out; peak context 38,992
- compactions: 1 (first in session 1 after 59.2 min, 24 steps and 28 tool calls, at 38,992 tokens of context)
- session start-up (until the first answer, mostly prefill of the agent's prompt): 52s in total, 52s per session
- generation speed: 5.9 tokens/s on average
- model time: 50 min generating (17,184 tokens at 5.7 t/s), 9 min reading prompts (29,792 tokens) over 25 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 7.9, 16–24K 6.0, 24–32K 5.6, 32–40K 5.0
- thinking: 96% of the generated text was reasoning; 1 of 24 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 10.8 GB, available at least 2.0 GB, swap +0.0 GB (peak 0.3 GB in use), model server footprint 2.2 GB, worst pressure normal
- files changed: parson.c, parson.h, test_asan_debug, tests.c
- **outside the allowed files:** test_asan_debug

## ⚠ Possible access to hidden checks

The agent's tool calls touched the problem's hidden checks, reference solution or other
runs. The result may not be a fair measurement:

- iter-01: `bash` ls /Users/jakob/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/Makefile (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/parson.h (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` wc -l /Users/jakob/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/tests.c /Users/jakob/s/bonsai/evals/… (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` grep -n "json_value_equals\|json_array_get_count\|json_array_get_value" /Users/jakob/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-a… (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/parson.c:2370-2449 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/parson.c:1520-1579 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/tests.c (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/parson.h (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/parson.c (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/tests.c (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo && make test 2>&1 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/tests.c (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo && make test 2>&1 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo && ./test; echo "exit code: $?" (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo && git status --short && git stash && m… (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo && gcc -O0 -g -Wall -Wextra -std=c89 -p… (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo && gcc -O0 -g -Wall -Wextra -std=c89 -p… (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/tests.c:795-869 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo && gcc -O0 -g -std=c89 -pedantic-errors… (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/tests.c (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo && make test 2>&1; echo "exit: $?" (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/tests.c (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/tests.c:870-889 (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `edit` ~/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo/tests.c (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo && make test 2>&1; echo "exit: $?" (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite/repo && gcc -O0 -g -std=c89 -pedantic-errors… (input mentions `/Users/jakob/s/bonsai/evals/runs`)

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

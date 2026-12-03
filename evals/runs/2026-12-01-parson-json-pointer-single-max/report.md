# 2026-12-01-parson-json-pointer-single-max

- problem: `parson-json-pointer` (single-session), model `bonsai/bonsai-max` (128K, q4_0 KV, variant high)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**
- bonsai 1.0, Apple M1 Pro · 16 GB

> Imported from bonsai 1.x (evaluation/01-parson-long-compaction): Kilo `code` agent, one session on the 128K q4_0 profile (then called bonsai-long). Session logs were not kept, so there are no metrics or transcript.

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 406 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- no session logs were recorded for this run
- files changed: parson.c, parson.h, tests.c

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.

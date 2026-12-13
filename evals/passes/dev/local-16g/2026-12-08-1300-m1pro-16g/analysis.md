# local-16g, pass `2026-12-08-1300-m1pro-16g`: findings

Written on 9 December 2026 from the runs, benchmarks and logs of this pass
(tables: `report.md` next to this file). M1 Pro, 16 GB, bonsai 0.5.0, Pi 1.8.0.
The questions that span all three December passes (context-full sessions,
checkpoints, scratch programs, `/tmp`, the reasoning budget, q4 vs f16) are
answered in `passes/dev/hard-16g/2026-12-08-2121-m1pro-16g/analysis.md`, which has
the most evidence for them.

## The runs

| line | run | result | wall | tasks (sessions) | out tokens | t/s | ctx-full | wired peak |
|---|---|---|---:|---|---:|---:|---:|---:|
| 1-2 | benchmarks `lite`, `fast` | 8.34 → 5.3 and 8.92 → 7.6 tok/s at 4K → 30K | 21 min | – | – | – | – | 10.2 / 12.7 |
| 3 | array-find, one session, `lite` | 15/15, status `timeout` | 60 min | – | 15K | 5.7 | 0 (+1 compaction) | 10.8 |
| 4 | array-find, task, `fast` | 15/15 | 40 min | 3 (4) | 16K | 8.5 | 0 | 12.5 |
| 5 | json-pointer, task, `fast` | 44/44 | 2h10m | 6 (7) | 54K | 8.2 | 0 | 13.0 |
| – | array-find, task, `lite` (2026-12-08-1513, outside the suite) | 15/15 | 46 min | 2 (3) | 16K | 6.9 | 0 | 11.4 |

`2026-12-08-1501` (json-pointer on `fast`) was stopped by hand after 12 minutes in
T0 and run again as line 5.

## The task loop no longer costs double on a small job

harness-16g's planners padded the one-function problem to 8-10 tasks and took
1h35m-2h15m, against 48-49 minutes in one session. With the plan sized to the
goal (0.5.0) the planners made 3 tasks on `fast` (declare + implement, tests,
full check) and 2 on `lite` (implement, tests), and finished in 40 and 46
minutes: as fast as one session, with every task verified. T0 still takes
14 minutes of the 40.

## The single `lite` session: a compaction at the time limit

The work was done at 59 minutes (tests green at 38.7K context). Pi then
compacted at 39K, the `lite` window less its 8K output reserve, and the
60-minute limit, there to stop runs before a compaction, ended it during the
summary. The hidden tests passed, but the status reads `timeout`. On `long`
(harness-16g) the same job took 48-49 minutes; `lite` decodes at the same q4_0
speed and had a bad stretch: 40 minutes on a use-after-free and a stale
sentinel in its own new test. A fixed time limit can't tell a slow Mac from a
compaction; stopping at a full context can (0.5.1: `--no-compact`, which this
line now uses with a 4-hour limit).

## The reference job on `fast`: 2h10m

44/44 in 2h10m with 54K output tokens, the fewest of any run of this problem
so far (harness-16g's `fast48b`: 3.9 h, 89K). No session filled its context.
Two runs of `fast` on this problem now: 2.2 and 3.9 h, both 44/44; the spread
is the run-to-run variance in output tokens seen before, not the profile.

The two implementation tasks (get and set) wrote 8 throwaway check programs
between them (`debug_tmp.c`, `sanity_check_tmp.c`, …), after 3 refused writes
to `/tmp`; the test tasks wrote none. That pattern is in every pass (see
hard-16g).

## Benchmarks

The same as debug-16g's: `lite` 8.34 tok/s at 4K and 5.3 at 30K, `fast` 8.92 and
7.6, prefill 56-65 tok/s for both, wired 10.2 and 12.7 GB. Note `idle_wired_gb`
13.19 at the start of the `lite` benchmark: `fast64` from next-16g was still
loaded. The benchmark unloads it first, so the numbers are not affected.

## Memory

Wired peaks 10.8 (`lite`), 12.5-13.0 GB (`fast`); at least 0.5 GB available;
swap growth ≤ 0.3 GB; pressure "warn" on `fast`, as in harness-16g.

## What the run analyses say (all 13 new runs)

The AI analyses (DeepSeek V4.1 Flash) of every run in the three passes, section
5, counted by theme. Two runs have none that applies: `2026-12-08-0946`
(the model server refused to start) and `2026-12-09-1402` (the run that crashed
the Mac; its analysis took it for a run still in progress).

| theme | runs | what they propose | general or problem-specific |
|---|---:|---|---|
| `/tmp` is refused; give a scratch place and say so | 7 | tell the agent where scratch files go | general |
| throwaway programs: cap them, keep them out of the repo, delete them | 6 | scratch discipline, an allowed-files check | general |
| split oversized tasks | 5 | split get/set, T5 of json-patch | general, but see below |
| fewer, larger tasks / merge small ones | 4 | merge test tasks, fold "full check" in | general; contradicts the row above |
| the runner should write or inject the handoff | 4 | checkpoint at the end, put the handoff in the session message | general |
| raise the reasoning budget, or nudge to act | 4 | | contradicts the next row |
| lower or cap the reasoning budget (T0 especially) | 3 | | |
| C89 reminders (declarations first, C++ keywords) | 3 | | specific to parson |
| `edit` fails on escaped C strings; use `write` | 3 | | partly general |
| tests with the implementation, or before it | 3 | | general |
| overflow / boundary checklists for numeric parsing | 2 | | specific to the problem |
| leak checks (counting allocator, sanitizers) | 2 | | specific |
| macOS tools: BSD `sed -i`, BSD `grep` | 2 | | general on macOS |
| eval harness: status for infrastructure errors, a run still in progress, `make test` passing with failed tests | 3 | | general (bonsai eval) |
| spec ambiguity: what `set` returns on success | 1 | | a bug in the problem |

What holds up against the logs: the scratch-file and `/tmp` findings (41
refused writes in 33 of 121 Pi sessions), the missing checkpoints, the BSD
`sed` errors (13), and two eval bugs: `make test` passes with failing tests
(parson's `./test` exits 0; run 0504 shows "Tests failed: 8" under a passing
check), and the json-pointer prompt never says `set` returns 1 on success (run
0950 returned 0, and 4 hidden tests failed on that alone).

What doesn't: the budget and task-size advice points both ways, each run
arguing from its own slowest session; C89 and numeric-overflow tips would help
these problems and no other. The analyses rarely asked whether a context-full
session's verify command had already passed, which is the most telling fact
about those sessions (hard-16g). Since 0.5.1 the analysis prompt asks for that,
for general vs problem-specific changes, and for the evidence behind each one,
and the bundle carries per-session facts counted from the logs.

## Next

- The next pass runs line 3 with `--no-compact` and a 4-hour limit, so a slow
  Mac and a compaction are told apart.
- A second pass on another Mac would show how much of `fast`'s 2.2-3.9 h is
  this Mac.

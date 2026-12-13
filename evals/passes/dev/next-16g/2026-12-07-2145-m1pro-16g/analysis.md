# next-16g, pass `2026-12-07-2145-m1pro-16g`: findings

Written on 9 December 2026 from the runs and logs of this pass (tables:
`report.md` next to this file). M1 Pro, 16 GB, bonsai 0.5.0, Pi 1.8.0. All four
lines run the medium problem (parson-json-pointer, 44 hidden tests) as a task
on Pi. The baseline is `fast` with a 2K budget and high effort: 3.9 h, 89K
tokens in harness-16g and 2.2 h, 54K in local-16g, both 44/44.

## The runs

| line | setting | hidden | wall | out tokens | steps | out/step | t/s | tasks (sessions) | ctx-full | budget cut | wired peak |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| 1 | `lite` (q4_0 48K) | 43/44 | 3.3 h | 63K | 121 | 524 | 6.2 | 6 (7) | 0 | 16% | 11.0 |
| 2 | `fast`, 1K budget | 43/44 | 4.0 h | 99K | 188 | 523 | 7.9 | 4 (7) | 2 | 12% | 12.5 |
| 3 | `fast`, effort low | 43/44, stopped (0.5.0 said failed) | 4.7 h | 112K | 160 | 697 | 7.9 | 6 (9) | 3 | 8% | 13.1 |
| 4 | `fast64` (f16 64K) | 40/44 | 2.9 h | 58K | 99 | 584 | 6.6 | 6 (7) | 0 | 6% | 13.5 |
| ref | `fast` (local-16g) | 44/44 | 2.2 h | 54K | 109 | 492 | 8.2 | 6 (7) | 0 | 4% | 13.0 |

`2026-12-08-0946` is line 4's first attempt: llama-server refused to start
("failed to fit params to free device memory: n_gpu_layers already set by user
to 99, abort"), most likely because the previous profile was still being
unloaded. It ended after 13 s and the suite ran line 4 again four minutes later.
llama.cpp's own fit check did its job there.

One run per line, and two runs of the same setting have differed by 35K
output tokens and 1.7 h, so none of these differences ranks a setting. What
the lines can show is whether a setting changes how the model works.

## 1. `lite` as a task profile: works

3.3 h, no session at full context, 11.0 GB wired at most and 0.9 GB available
at least: room for a browser. It decoded at q4_0 speed (7.1 tok/s below 16K,
5.1 at 32-40K) and kept its sessions shallow (peak 36K). The one hidden failure,
a huge array index that overflows, is the same one line 2 missed; the prompt
doesn't state it and the model's parsers don't guard against it. On `long` this
problem took 5.9-8.5 h with Pi (harness-16g). With Pi, `lite` is the better
choice than `long` for a task while you use the Mac, as far as one run on the
medium problem can tell; the hard problem has not run on it.

## 2. A 1K reasoning budget: no saving

Per step the output stayed the same (523 tokens against 492-584 on 2K). The
budget cut off 12% of steps instead of 4-8%, the run took more steps (188, the
most of these five), and two implementation sessions filled the context. Each
had passed `make` and then spent the rest of its window on throwaway check
programs (see hard-16g). Not worth it; the 2K budget stays.

## 3. Low effort: no shorter thinking

Output per step was the highest of the five (697 tokens, 93% reasoning). The
template's low-effort sentence ("Keep your thinking brief") did not shorten
the reasoning, as `medium` did not in debug-16g. The server log does not record
the request, so that Pi passed `low` through is assumed, not checked.

The run stopped (0.5.0 recorded it as failed) because T6 (tests for set) filled the context three sessions
in a row and the loop stops there. The tests T6 wrote exposed a real leak in
set (an intermediate token never freed); the three sessions spent their windows
finding it with debug programs (first suspecting their own test's counter
reset, which was also wrong), and the third named the cause in its last step.
That leak is the hidden failure. The worker rule says a test task that finds a
bug adds a fix task; the agent couldn't tell its own test's bug from the
code's in time. The run's `make test` check passed with 8 tests failing:
parson's `./test` exits 0 either way, so the check only reports "Tests passed:
467" (0.5.1 checks the failure count).

## 4. `fast64`: slower than `fast`, and at the edge

13.5 GB wired at peak (0.4 GB available), swap +0.9 GB, and 6.6 tok/s at
0-32K where `fast` makes 8.5-7.7 and its own benchmark made 8.5 at 4K
(harness-16g). f16 at 64K sits on the wired-memory cliff, and the likeliest
reason for the lost speed is the pressure that comes with it. No session needed more than 27K. Its 40/44 has one
cause: set returns 0 on success. The prompt says set "returns 0 for root "",
malformed pointers, missing paths, or a non-container parent" and never what
it returns on success; parson's own `JSON_Status` uses 0 for success, and the
planner chose that. That is a gap in the problem's prompt, not the model's
mistake alone (0.5.1 says it returns 1). In hard-16g, `fast64` crashed the Mac. It stays
experimental and is not worth another run on a 16 GB Mac.

## Summary

| question | answer |
|---|---|
| `lite` for tasks while the Mac is in use? | yes for Pi, rather than `long`: 3.3 h, 11 GB, 0 context-full (one run, medium problem) |
| 1K budget? | no: same tokens per step, more steps, more context-full sessions |
| low effort? | no: the longest thinking per step of the five |
| `fast64`? | no: slower than `fast` at the same depth, 13.5 GB, and it crashed the Mac on the hard problem |

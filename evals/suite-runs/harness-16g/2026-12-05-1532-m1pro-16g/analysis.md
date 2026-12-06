# harness-16g, pass `2026-12-05-1532-m1pro-16g`: interim findings

**Interim**, written on 6 December 2026 after the benchmarks (lines 1–5) and
lines 6–8; lines 9–13 are still to run (line 14 dropped). Tables: `report.md`
next to this file (`bonsai eval suite harness-16g --report`).

## Benchmarks: what else fits

- **Mixed K/V cache types are a dead end on this build** (llama.cpp 2.83.0,
  Metal). With K and V in different types, attention leaves the GPU
  flash-attention path: prefill 29.5 → 18 tok/s from 4K to 8K (K f16/V q4_0),
  and the 32K prompt was still running after 1.6 h. Decode at 8K: 3.8 tok/s
  (K f16/V q4_0) and 5.2 (K q4_0/V f16), both slower than pure q4_0 (8.4 at 4K and 6.6 at 15K in debug-16g).
  So the question "is it K or V that costs the speed" can't be answered this
  way. Line 14 (an agent run on `kf16-vq4`) should be skipped.
- **`-ub 256` does not save memory.** f16 at 48K: 12.5–12.7 GB, the same as
  `fast` with 512 (12.3–12.9). `max` at 4–113K: 12.2–12.7 GB, against
  11.9–12.9 with 512 in debug-16g. The 0.9 GB "saving" there was noise; `max` is
  back to the default batch. Prefill and decode speed are the same either way.
- **f16 at 64K fits now**: 13.2–13.3 GB wired, 0.4–0.6 GB available, pressure
  "warn", no swap growth; decode 8.5 → 7.1 → 6.2 tok/s at 4K/30K/58K, prefill
  63 → 48. At that depth q4_0 decodes ~4.1 tok/s in task runs, so f16 is about
  50% faster. Before the host-cache fix the same window measured 13.8 GB. It has no headroom for anything else
  running, and there's no task run on it yet. It is the candidate if Pi's
  `fast48b` (line 8) still hits full context.

## Kilo vs Pi on `long` (one run each)

| | Kilo (line 6) | Pi (line 7) |
|---|---|---|
| hidden tests | 42/44 (leak: two memory checks) | 44/44 |
| wall time | 8.9 h | 5.9 h |
| steps · output tokens | 196 · 121K | 206 · 115K |
| generating | 7.4 h at 4.5 tok/s | 5.2 h at 6.1 tok/s |
| reading prompts | 1.4 h, 246K tokens | 0.7 h, 130K tokens |
| peak context | 85K | 45K |
| first session start-up | 4m51s | 1m40s |
| budget hits | 14 / 196 | 9 / 206 |
| wired median / peak | 11.2 / 11.6 GB | 11.2 / 11.4 GB |

- Both did about the same amount of work (≈200 steps, ≈120K tokens). Pi was
  faster because its prompt is small: its sessions stayed shallower, so each
  token decoded faster and each request re-read less. That is the expected
  effect of the harness, and it is large: −34% wall time.
- **Pi's run is confounded:** in every session `bonsai checkpoint` failed with
  `ModuleNotFoundError: No module named 'bonsai'` (Pi's sandbox hid the
  editable install's source directory; fixed in 772ec86 before line 8). The agent
  fell back to editing `state.json` and `JOURNAL.jsonl` by hand, as the prompt
  allows. It still passed, but its 36 tool errors include those calls.
- **Kilo's 8.9 h is mostly two tasks**: T4 (implement get, 1.6 h) and T10
  (ownership tests, 3.1 h at up to 85K context). In T10 the agent found a leak
  in its own resolver and debugged it inside the test task with ad-hoc C
  programs. The new worker rule says to split that off as a fix task; Kilo
  ignored it. It fixed the leak it found, but two hidden memory checks still
  fail.

## Pi on f16 at 48K (`fast48b`, line 8): the fastest pass so far

44/44 hidden tests in **3h56m** (debug-16g's best `long` run: 4h17m; Kilo
`fast`: 4h13m with 42/44). 11 sessions, 174 steps, 89K output tokens,
3.1 h generating at 8.0 tok/s, 50 min reading prompts. The checkpoint CLI
worked (after 772ec86).

- **The window mostly held.** One session (T8) filled it at 39K and the next
  finished T8 in 13 min; Kilo's `fast` had three such restarts and `lite` six.
  Pi's small prompt plus the 8K output reserve and 2K reasoning budget left room
  for this problem's tasks, which peaked at 20–34K otherwise.
- **Reasoning budget:** 10 of 174 steps cut off (6%), against 22 of 167 (13%)
  for Kilo `fast` with its 1K budget.
- **Memory was at the edge:** wired median 12.7 GB, peak 13.3, swap +0.9 GB,
  at least 0.5 GB available, pressure "warn". It worked; with a browser open it
  would not have.
- One run. If line 9 (Pi on `long`, repeated) and this hold up, Pi on f16 48K
  is the candidate task default for 16 GB, with the caveat that the Mac has to
  be otherwise idle.

## The first two runs did ~60% more work than in debug-16g

Every debug-16g multi run took 124–176 steps and 60–95K output tokens; lines 6
and 7 took ~200 steps and 115–121K (line 8, on a different profile: 174 steps,
89K). The only change the agent sees is the
worker-prompt rule from this branch: tests run in the task that writes them,
and a bug found in a test task becomes a fix task. Most kinds of tool call went
up (Kilo: 80 reads vs 48–68, 46 greps vs 13–21). The rule may
cost time, or this is noise (one run per harness). Lines 9 and 10 repeat both
runs. If they also land near 200 steps, compare against a run with the rule
removed before keeping it.

## Next

- Run lines 9–13 as planned.
- Then repeat `fast48b` on Pi. If it holds, test it on a second problem before
  making it a default: `parson-json-pointer` tasks fit in ~35K, larger ones may
  not. `fast64` on Pi is the fallback for those, if memory allows.

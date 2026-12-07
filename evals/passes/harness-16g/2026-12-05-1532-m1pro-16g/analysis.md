# harness-16g, pass `2026-12-05-1532-m1pro-16g`: findings and defaults

Written on 7 December 2026 from the runs, benchmarks and logs of this pass
(tables: `report.md` next to this file). M1 Pro, 16 GB, bonsai 0.3.0–0.4.0,
Kilo 7.8.40, Pi 1.8.0. Replaces the interim analysis of 6 December.

Covered: every line that ran: the benchmarks (lines 1–5), the medium problem
(lines 6–10) and the easy one (lines 11–14). Line 15 (Kilo, one compacting
session) and the mixed-KV agent run were dropped.

## The medium problem: five task runs

| line | harness · profile | hidden | wall | out tokens | t/s | tasks (sessions) | longest task | wired p50 / peak |
|---|---|---|---:|---:|---:|---|---|---|
| 6 | Kilo · `long` | 42/44 | 8.9 h | 121K | 4.5 | 12 (12) | T10 tests, 3.1 h | 11.2 / 11.6 |
| 10 | Kilo · `long` | 44/44 | 6.9 h | 97K | 4.6 | 9 (9) | T5 set, 3.1 h at 84K | 11.2 / 12.0 |
| 7 | Pi · `long` | 44/44 | 5.9 h | 115K | 6.1 | 11 (11) | T4 get, 1.5 h | 11.2 / 11.4 |
| 9 | Pi · `long` | 44/44 | 8.5 h | 149K | 5.7 | 16 (16) | T5 set, 3.8 h in 2 sessions | 11.2 / 12.1 |
| 8 | Pi · `fast48b` (f16 48K) | 44/44 | 3.9 h | 89K | 8.0 | 10 (11) | T8 tests, 0.9 h in 2 sessions | 12.7 / 13.3 |

- **Wall time follows the amount of work, and that varies most.** Output
  tokens ranged 89K–149K. In four of five runs one task took 1.5–3.8 h, usually
  "implement set" (line 9 also split off two fix tasks, T5b and T5c, after it).
  Which task blows up, and by how much, decides the run more than the harness
  or the profile. Five runs cannot rank configurations that differ by less than
  ~2 h.
- **Pi or Kilo: no difference in time, Pi more reliable.** On `long` Pi took
  5.9 and 8.5 h, Kilo 8.9 and 6.9 h. Pi passed both, Kilo one of two (line 6
  leaked in two memory checks). At equal context the two decode at the same
  speed (see the per-context table in `report.md`); Pi's sessions just stay
  shallower (peaks 45–54K vs 84–85K), which is worth ~30% decode speed on
  average and is cancelled out by the variance above. Pi stays the default for
  what it leaves of a 48K window (~39K vs ~24K), which is what makes `fast`
  usable.
- **f16 at 48K is the faster default for tasks.** Line 8 was the fastest run
  of either suite. Part of that is luck (89K tokens, the fewest of the five),
  but the speed is structural: at the same depth f16 decoded 21% faster below
  16K and 48% faster at 32–40K than q4_0. At line 7's 115K tokens, `fast`'s
  8.0 tok/s would be ~4.0 h of generating against 5.2 h on `long`. One session
  filled the window (T8, at 39K) and the next finished T8 in 13 minutes.
- **The window cap may help, too.** `long`'s runaway tasks grew to 52–85K
  context, where q4_0 decodes at 3.3–4.6 tok/s; at 48K a task that outgrows the
  window is ended and resumed from its checkpoint with a fresh context instead.
  One observation, not yet a finding.
- **Memory is the price.** `fast48b` wired 12.7 GB (median) and 13.3 GB (peak),
  0.5 GB available at worst, swap +0.9 GB, pressure "warn". It held on an idle
  Mac; with a browser open it would not have. `long` peaked at 11.4–12.1 GB.

## The easy problem: too many tasks

| line | harness · mode | wall | tasks | out tokens | t/s |
|---|---|---:|---:|---:|---:|
| 12 | Kilo · one session | 48 min | – | 9K | 4.6 |
| 14 | Pi · one session | 49 min | – | 14K | 5.6 |
| 11 | Kilo · task | 2h15m | 10 | 35K | 5.6 |
| 13 | Pi · task | 1h35m | 8 | 32K | 6.9 |

All four passed 15/15. The task loop cost 2–3× the single session and 2–4× the
output tokens. Planning alone (T0) took 27–40 minutes; the other tasks took
4–19 minutes each, among them a declaration alone (4–5 min), test tasks of one
or two cases, and in Pi's plan a final "report changed files" task. Both
planners counted up to the prompt's "8–20 tasks" floor: Kilo's reasoned
"that's 6 tasks total … Should I split it more to get closer to 8", Pi's "The
instructions say usually 8–20" and settled on 8. The floor ("fewer than 8 for
anything bigger than a one-line change: split them"), repeated in the T0
message and in PLAN.md's policy, was read as a target. With 2–4 tasks the loop
would still cost T0 plus a session start per task, but about an hour, not two.

## Benchmarks

Unchanged from the interim: mixed K/V cache types fall off the GPU
flash-attention path in this llama.cpp build (dead end); `-ub 256` saves no
memory (the 0.9 GB seen once in debug-16g was noise); f16 at 64K fits at
13.2–13.3 GB wired with 0.4–0.6 GB available, decoding 8.5 → 6.2 tok/s at
4K → 58K. No task run on 64K f16 yet; task runs wire ~0.5 GB more than a
short benchmark (f16 at 48K: 12.5–12.7 benchmarked, 13.3 in line 8).

## The worker rule

Debug-16g's runs took 124–176 steps; these took 153–260. Tests now run in the
task that writes them and a bug found in a test task becomes a fix task (line
9's T5b/T5c). No plan in this pass has a separate "register the tests" task,
debug-16g's commonest mistake. Whether the
rule costs steps can't be separated from the variance above; keep it.

## Thinking: does the model overthink?

Reasoning is 86–94% of the generated tokens in every run. Per request
(server.log, every run of both suites) the median step generates 160–490
tokens and the longest 10% more than 0.4–1.9K; tokens beyond the first 1,024
of a step are 13–32% of all output.

In this pass's task runs, the 6% of steps with ≥6K characters of reasoning
(≈1.5K tokens) hold 40% of all reasoning. Of the 44 such steps in the Pi runs,
38 were cut off by the 2K budget. Read, they are mostly whole functions drafted in the reasoning and
redrafted ("Wait", "Actually", "Hmm": ~10 per block), and the step that follows
is usually a `read` or a `bash` command, not the edit the draft was for. That
is overthinking, and the budget already stops it at 2K.

Would a lower budget help? debug-16g's 1K budget profiles (`fast`, `lite`,
Kilo) cut off 13–25% of steps at 25–40K and did not produce fewer tokens
(81K and 95K, against 60–71K on `long` with 2K), but those runs were also
restarting tasks at full context, so that is no clean answer. The upper bound
of a 1K cap is ~25% of output tokens; a cut-off step that has to be redone
eats into it. Effort is no lever: medium reasoned as much as high, and low was
never tried. Worth one experiment each (`next-16g`), judged by output tokens
and hidden tests rather than wall time.

## Is `long` good?

It never failed for memory and passed 4 of 5 task runs. But:

- **It slows down as it goes.** q4_0 decodes 7.0 tok/s below 16K, 5.0 at
  32–40K, 4.1 at 48–64K and 3.3 at 64–96K. The 96K window lets a stuck task
  run there: Kilo's T5 (line 10) spent 3.1 h at up to 84K, Pi's T5 (line 9)
  3.8 h at 53K.
- **No measurable loss of quality with depth.** Budget cut-offs (Kilo `long`:
  6–12% per band from 24K to 96K) and reasoning per step (1.4–2.2K characters)
  don't rise past 40K, and deep sessions fixed their own bugs. Depth goes with
  hard tasks, so this can't separate the two, but there is no sign of decline.
- **The window mostly isn't used.** Pi's task sessions peaked at 45–54K. With
  Pi, what `long` buys over a 48K window is the ~1 GB it wires less than
  `fast`, and `lite` (q4_0 at 48K, 10.6 GB) would buy more: the same q4_0 speed
  at the same depth, a window cap that ends a stuck session and resumes it from
  its checkpoint, and room for a browser. `lite` failed as a task profile in
  debug-16g, but on Kilo with a 1K budget; Pi with 2K is untried.

So `long` stays for Kilo, whose prompt doesn't fit 48K. For Pi on a Mac in use,
`lite` may be the better choice; `next-16g` tries it.

## Decisions (bonsai 0.5.0)

- **`bonsai task`: `fast` on Pi, `long` on Kilo.** `fast` takes `fast48b`'s
  settings (48K, f16 KV, 8K output, 2K reasoning budget). Kilo's prompt leaves
  too little of 48K (debug-16g), so Kilo keeps `long`. `long` stays the
  advice for running a task while using the Mac.
- **`bonsai code`: `lite`**, now also with the 8K output and 2K budget (1K cut
  off 13–25% of steps at 25–40K in debug-16g). It leaves ~4 GB for a browser,
  which matters more interactively than decode speed.
- **Profiles shipped:** `lite`, `fast`, `long`, and two experimental ones:
  `fast64` (f16 at 64K, -ub 256; no task run yet) and `max` (128K q4_0).
- **The planner sizes the plan to the goal**: a task should be worth a
  session (~10–40 minutes); one function with tests is 2–4 tasks, a small API
  6–10; too-small tasks (a declaration alone, one or two test cases, a build
  alone) are merged.
- **`local-16g`** replaces `local`: one night, the defaults only, to run and
  share. `hard-16g` holds the hard problem.

## Next

1. `local-16g`: a second run of `fast` on the medium problem (does 3.9 h
   hold?), the new planning rule on the easy one (fewer tasks, about an hour?),
   and `lite`'s first agent run with the 2K budget.
2. `next-16g`: `lite` as a task profile on Pi (instead of `long` while the Mac
   is in use), a 1K reasoning budget on `fast`, and low effort on `fast`.
3. `hard-16g`: the hard problem on `fast` and `fast64`. It shows whether 48K
   holds for larger tasks and whether 64K f16 stays below the wired-memory
   cliff in a real run.
4. The planner's JSON pointer example is the medium problem's own solution
   outline. Fine for comparing bonsai versions, but it flatters that problem
   against others; consider a different example domain before comparing
   problems.

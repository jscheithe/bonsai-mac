# debug-16g, first pass (`legacy`): findings

Written by hand (with Claude) from the runs, benchmarks and logs of this pass,
not from the per-run `analysis.md` files alone. M1 Pro, 16 GB, bonsai 0.3.0,
Kilo 7.8.40, 3–5 December 2026. One run per configuration except `long` (three,
one at medium effort): treat single-run differences as anecdotes.

Statistics below come from `logs/server.log` (per-request prefill and decode
timings) and the session logs; `bonsai eval report` now prints them per run
(`src/bonsai/evals/timing.py`).

## Results

| run | profile | effort | hidden | wall | decode | prefill | out tokens | ctx-full | budget hits | wired p50 / peak |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 2252 | long 96K q4_0 | high | 43/44 | 4.2 h | 3.1 h · 5.4 t/s | 1.1 h | 60K | 0 | 3 / 133 | 11.2 / 12.0 |
| 1122 | long | medium | 44/44 | 4.3 h | 3.5 h · 5.1 t/s | 0.8 h | 64K | 0 | 7 / 124 | 11.1 / 11.7 |
| 1540 | long | high | 44/44 | 4.4 h | 3.7 h · 5.3 t/s | 0.7 h | 71K | 0 | 6 / 125 | 11.1 / 12.2 |
| 0307 | max 128K q4_0 | high | 44/44 | 5.3 h | 4.3 h · 5.1 t/s | 1.0 h | 78K | 0 | 5 / 144 | 11.9 / 12.7 |
| 2006 | fast 48K f16 | high | 42/44 | 4.2 h | 3.0 h · 7.6 t/s | 1.2 h | 81K | 3 | 22 / 167 | 12.1 / 12.8 |
| 0021 | lite 48K q4_0 | high | fails | 6.3 h | 5.1 h · 5.2 t/s | 1.2 h | 95K | 6 (stopped) | 23 / 176 | 10.4 / 10.6 |
| 0639 | max, one session | high | 44/44 | 6.9 h | 5.8 h · 3.2 t/s | 1.1 h | 67K | 1 compaction | 5 / 86 | 12.5 / 13.4 |

Tools ran under a minute per run. **Wall time is model time: ~75% decoding,
~25% reading prompts.** About 90% of the generated text is reasoning in every
run. Session start-up is ~50 s per session after the first (Kilo's prompt stays
in the slot); it is not a big cost.

## Defaults

- **`long` stays the task default.** Same results as `max` multi, an hour
  faster, a GB less wired. The three `long` runs span 4.2–4.4 h and 9–13
  sessions; that is the noise floor for one-run comparisons.
- **48K windows are too small for task runs with Kilo.** Kilo's prompt takes 15K
  and the reserve 4K, leaving ~30K; tasks needed 25–45K. `fast` restarted three
  tasks at full context, `lite` six, and `lite` stopped after T7 filled its
  window three times. `fast` decoded 45% faster at 30–40K than q4_0, but the
  restarts (+25% output tokens and +40% prompt tokens over the `long` average) ate the gain: same wall time
  as `long`. Keep `lite` for `bonsai code`, not for `bonsai task`.
- **Single session (`--mode single -p max`) works but is the slowest**: about
  the same output tokens as multi, decoded deep in the window (2.5–3.1 t/s
  past 70K), wired up to 13.4 GB, swap +2.4 GB.

## Thinking quality vs KV type and context

- Decode speed in agent runs matches the benchmarks. q4_0: 6.5 t/s below 20K,
  5.1 at 30–40K, 4.5 at 40–50K, 3.1 at 70–100K, 2.6 above 100K. f16: 8.3 → 7.1.
- No sign that q4_0 KV degrades reasoning up to ~120K: in `long`/`max` runs,
  reasoning per step and budget hits do not rise with context (budget hits:
  8% of steps at 25–30K, falling to 2% at 40–50K); the 128K single session kept working at
  70–123K (1.8% budget hits) and fixed its own bug there.
- `lite` (q4_0) vs `fast` (f16), the one clean KV comparison: past 35K, `lite`
  steps reasoned ~70% longer (1,600–1,750 vs 840–1,000 characters), hit the
  budget twice as often (21–29% vs 11–13%) and hit the output limit (7–11%).
  Suggestive, but n = 1 and confounded: the steps at 35K+ in `lite` belong to
  the sessions that were already stuck.
- **The visible degradation is the reasoning budget, not the KV cache.** With
  1,024 tokens (48K profiles) 13–25% of steps at 25–40K were cut off and told
  to answer; with 2,048 (`long`/`max`) 2–8%. Kilo drops old reasoning from the
  context, so a larger budget costs decode time, not window.

## Medium effort

Not worth another overnight run on this problem. Medium produced as much
reasoning as high (131K characters vs 110K and 144K), more budget hits (7 vs 3
and 6), the same wall time, and passed. The effort sentence in the template does
not measurably change how much this model thinks. If anything, `low` would show
whether effort does anything at all.

## Compaction

Multi-session runs never compact by design. The one compaction (single `max`,
at 123K after 6.6 h) was survived: the run passed 44/44 in the remaining 25
minutes, though its summary carried a wrong theory of the bug. Where compaction
might beat bonsai's end-and-resume:

- **speed in single mode**: decode at 100K+ is half the speed of 30K, so an
  earlier compaction (single `long`, ~88K) may finish sooner. harness-16g line 6
  measures it.
- **a task bigger than the window**: `lite` T7 filled 48K three sessions in a
  row; each restart re-read the same code. A compaction (or an automatic split)
  on the second fill could keep what was learned. Not implemented; the new
  worker rule (a bug found in a test task becomes a fix task) attacks the cause.

## Memory: it was not tight

With the host caches off (`--cache-ram 0`, 6 checkpoints) every profile ran
without trouble: worst pressure "warn", no "critical", swap growth ≤ 0.5 GB in
multi runs. Wired medians: `lite` 10.4, `long` 11.1, `max` 11.9, `fast` 12.1
GB. The earlier peaks (13.3–13.4 GB) came with the host caches.

- ~~**`-ub 256` is free memory**~~: `max` at 32–120K wired 11.9 GB instead of
  12.8–12.9 GB, at the same speed. *Refuted by harness-16g*: the repeat with
  `-ub 256` wired 12.2–12.7 GB. Peaks vary by ±0.5 GB between equal runs; one
  benchmark is no evidence for a sub-GB difference.
- What to spend it on: speed, not window. Multi runs peaked at 39–55K, so
  128K is rarely used, while f16 KV decodes 45% faster. harness-16g benchmarks
  f16 at 64K and mixed K/V types at 64K (K f16 + V q4_0 needs less memory than
  `fast`'s f16 at 48K).
- `max` stays marked experimental.

## The agents' recurring mistakes

- **Tests written in one task, registered in a later one.** Agents in seven runs
  temporarily registered tests to run them (then reverted); `lite` never ran
  its tests, so `set` shipped creating missing keys and a test double-freed.
  The worker prompt now requires tests to run in the task that writes them.
- **Implementation bugs found late inside test tasks** blew those tasks up
  (1122 T5: 1.5 h; `lite` T7: three full windows).
- Off-spec failures: 2252 accepted an empty array index (`/arr/`); `fast` leaked
  the per-token buffer on every successful step (`token_buf` is freed only on
  error paths). The hidden checks caught both; the agents' own tests did not.

## The tooling

- `report.md` counted sessions the runner ended on purpose as failed; three
  AI analyses then called a finished T0 "aborted". Fixed.
- The AI analyses (DeepSeek v4.1 flash) were mostly right but not reliable:
  one called ~13 min of start-up "2 h", one misdiagnosed the `fast` leak as
  "get allocates", and the analyst read the hidden checks itself (the `ask`
  agent can read outside the run). Spot-check before acting on them; the bundle
  should get the timing statistics and a rule to show the code path behind a
  claimed root cause.
- Assumptions that held: fresh sessions per task (no compactions, bounded
  context), checkpoints (every resumed session finished its task except `lite`
  T7), the hidden-access scan (clean in every run).
- Assumptions that did not: that Kilo's 15K prompt is affordable in 48K; that
  effort controls reasoning length; that start-up dominates small tasks.

## Next

`evals/suites/harness-16g.txt`: Kilo vs Pi on `long`, Pi on f16 48K with a
2K reasoning budget, repeats, the small problem on both harnesses, a single
`long` session for compaction, and benchmarks of `-ub 256` with f16, f16 at 64K
and mixed K/V types.

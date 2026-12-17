# Measurements and design notes

Everything here was measured on a **16 GB Apple M1 Pro** with LM Studio's bundled
llama.cpp (build 12720, commit `33aeb17`) and Kilo 7.x. Speeds are llama-server's
own timings. "Wired" is system-wide wired memory from `vm_stat` (16 KiB pages), so
it includes ~2 GB that macOS wires anyway. Numbers vary from run to run. Run
`bonsai bench` to measure your own Mac.

## The defaults and why

Most of this page was measured on Q2_0 at the windows of the time (lite and fast
at 48K, long at 96K, max at 128K). The current models and profiles, and why, are
in [Models and profiles](#models-and-profiles-16g-profile-design-december-2026).

Each setting, what it is, why, and what the other values cost. "December" means
the eval passes of 2-9 December 2026 (`evals/passes/dev/`); one run each unless
noted, and two identical runs have differed by 35K output tokens and 1.7 h, so
small differences rank nothing.

- **Harness: Pi** (`auto` picks it when installed). Pi's prompt is ~4K tokens,
  Kilo's ~15K, which leaves ~39K against ~24K of a 48K window. In harness-16g,
  Pi passed 3 of 3 task runs, Kilo 1 of 2, with overlapping times. *Kilo*: its
  own agent features and `bonsai watch --tui`, but it needs `long` for tasks.
- **Task profile: `fast` with Pi, `long` with Kilo.** f16 KV decodes 21-48%
  faster than q4_0 at the same depth (8.5 → 7.2 tok/s from <16K to 40-48K,
  against 7.1 → 4.6). Pi on `fast`: the reference job in 2.2 and 3.9 h (44/44),
  the hard one in 5.4 h (124/124). Costs 13.3 GB wired, an otherwise idle Mac.
  *`lite`* (q4_0 48K, 10.6 GB): 3.3 h on the reference job, room for a browser;
  the choice while you use the Mac. *`long`* (q4_0 96K, 12.2 GB): no session
  filled its window, but the hard job took 11.3 h, at 4.0 tok/s at 48-64K.
  *`fast64`* (f16 64K, 13.5 GB): slower than `fast` at the same depth (6.6 vs
  8.5 tok/s below 16K) and crashed a 16 GB Mac. *`max`* (q4_0 128K): no better
  than `long`, an hour slower, 13.4 GB.
- **Context window: 48K** for tasks with Pi. A session ends a little before it
  fills and the next resumes from the checkpoint; a task that fills it twice gets
  a re-plan session. 10 of 47 `fast` sessions in December filled it, all after
  work beyond their task (checks after verify had passed, or debugging inside a
  test task). *Larger* windows cost memory (64K f16 crosses the wired cliff) or
  speed (q4_0), and let such loops run longer: in the hard run on `long`, 47% of
  the output came after the first throwaway check program of a session.
- **KV cache: f16 for `fast`, q4_0 for the others.** q4_0 holds 16 KiB per token
  against 64 KiB, so 96K fits in 12.2 GB, but decodes slower as the context
  grows. Per step, q4_0 and f16 thought the same at the same depth in December
  (output per step, budget cut-offs). *q8_0* is slower than both; *mixed K/V*
  types leave the GPU flash-attention path.
- **Reasoning budget: 2,048 tokens** per step, then "Enough planning. Produce
  the final answer now." It cuts off 4-16% of steps, which hold 27-45% of the
  output; about half of those steps then edit or write a file. *1K* (next-16g):
  the same output per step, more steps, two context-full sessions, and in
  debug-16g 13-25% of steps cut off at 25-40K. *No budget*: a step can spend the
  whole output limit thinking and end without an answer. More than 2K is
  untried.
- **Output limit: 8K** per step, reasoning included. No step reached it in
  December (the largest, a plan written in one go, ~6.5K). With Pi a session's
  limit reserves the budget plus 2K for the next step, not the whole 8K. *4K*
  with no budget let thinking use it all (`finish_reason=length`); *more* would
  cost Kilo window, which it reserves for the output.
- **Effort: high** (`xhigh` in the template) for tasks and evals. *medium*
  (debug-16g) reasoned as much; *low* (next-16g) had the longest thinking per
  step of its pass (697 tokens), so neither saves time.
- **ubatch: llama.cpp's default** (512); `fast64` keeps 256 from its benchmark.
  `-ub 256` looked like 0.9 GB less wired once and made no difference when
  repeated.
- **Sampling: the model card's thinking set** (temperature 1.0, top_p 0.95,
  top_k 20, min_p 0). See [Sampling](#sampling).
- **Host caches: `--cache-ram 0`, `--ctx-checkpoints 6`.** The prompt cache
  never served a session again, and 32 checkpoints a slot is 4.7 GiB in swap.
  See [Host memory](#host-memory-prompt-cache-and-context-checkpoints).
- **Task size: one function, one test group or one fix, 10-40 minutes.** With
  "8-20 tasks" planners padded a one-function job to 8-10 tasks and took 2-3×
  as long as one session; sized to the goal, it took 40-46 minutes in 2-3 tasks.
  In December implementation tasks took a median of 10K tokens and 28 minutes,
  test tasks 6K and 17. *Finer*: every task pays a session start and a fresh
  read of the plan. *Coarser*: more sessions fill their window. Since 0.6.0 an
  implementation task adds a first test of its code, so its verify runs it: all
  five context-full sessions of the 16g-all pass were implementation tasks whose
  verify (`make`) didn't, and spent the window on throwaway check programs.
- **Ending a session: a little before the window is full.** Pi's compaction is
  off for tasks, so a session ends 2K tokens before the next step might not fit
  (window less the 2K budget, 2K for the answer and a 2K margin: ~43K on
  `fast`). At 80% of that bonsai sends one message: mark the task done if it is
  finished and its check passes, else checkpoint the next step. In the 16g-all
  pass the agent mostly finished the check it was in first; what helped was a
  side effect, see [Steering re-reads the session](#steering-re-reads-the-session).
- **Memory guard: 1 GB.** A session ends, and the model server pauses for a
  minute, when wired memory comes within 1 GB of the physical memory or the
  kernel reports critical pressure, for two readings 15 s apart. Normal `fast`
  sessions peak at 12.5-13.1 GB on 16 GB; the guard is for what else wires
  memory (a moving wallpaper's video buffers, see below).
- **Time limits:** `bonsai task` 12 hours per call, eval runs 24 hours, the
  single session in `16g-defaults` (was `local-16g`) 4 hours with `--no-compact`, so the window and
  not the clock ends it on slower Macs.

## Speed and memory

| profile | ctx | KV | prompt tokens | prefill tok/s | decode tok/s | wired | free | kept |
|---|---:|---|---:|---:|---:|---:|---:|---|
| fast | 48K | f16 | 7,498 | ~63 | 8.70 | 13.3 GB | 13-17% | yes |
| fast | 48K | f16 | 23,878 | ~55 | 7.86 | 13.3 GB | 9-17% | yes |
| fast, task run (Pi, harness-16g) | 48K | f16 | 10-39K | – | 8.5 → 7.4 | 12.7 median, 13.3 peak | ≥0.5 GB | task default with Pi |
| lite | 48K | q4_0 | 3,995 | 64.5 | 8.33 | 10.1 GB | 31% | yes |
| lite | 48K | q4_0 | 20,399 | 56.4 | 5.83 | 10.3 GB | 27% | yes |
| lite, browser open | 48K | q4_0 | 23,865 | 54.5 | 5.69 | 11.2 GB peak | 0.01 GB free, 5.2 GB swap | yes |
| max | 128K | q4_0 | 23,878 | 57.4 | 5.79 | 12.1-12.3 GB (13.4 GB in a 1.5 h run) | 14-19% | experimental |
| long | 96K | q4_0 | 15-85K (overnight run) | ~46-56 | 6.5 → 3.1 | 12.0-12.8 GB | – | yes |
| 64K | 64K | q4_0 | – | – | – | ~11.1 GB (est.) | – | removed (see compaction) |
| 192K | 192K | q4_0 | 3,995 | 63.9 | 5.03 | 13.8 GB | 7% | no |
| 128K, K q8 / V q4 | 128K | q8_0/q4_0 | 3,995 | 32.6 | 6.43 | 13.1 GB | 13% | no |
| 64K, K f16 / V q4 (harness-16g) | 64K | f16/q4_0 | 7,537 | 18.0 | 3.77 | 11.9 GB | – | no |
| 64K, K q4 / V f16 (harness-16g) | 64K | q4_0/f16 | 7,535 | 31.2 | 5.20 | 11.8 GB | – | no |
| 64K f16 | 64K | f16 | 7,498 | ~68 | 5.08 | 13.8 GB | 6-10% | no (before the host-cache fix) |
| fast64 (64K f16, -ub 256, harness-16g) | 64K | f16 | 58,167 | 47.7 | 6.19 | 13.2-13.3 GB | 0.4-0.6 GB | experimental |
| fast64, task run (Pi, next-16g) | 64K | f16 | up to 27K | – | 6.7 → 6.4 | 13.0 median, 13.5 peak | ≥0.4 GB | experimental; crashed the Mac in hard-16g |
| 64K q8 | 64K | q8_0 | 15,411 | 60.1 | 4.55 | 11.7 GB | – | no |
| LM Studio app | 32K | f16 | 14,966 | 60.7 | 7.89 | 12.9 GB | 9% | no |

Why the rejected configurations lost:

- **64K f16** crosses the wired-memory cliff (13.8 GB), and decode drops to ~5 tok/s.
- **64K q8** fits (11.7 GB), but dequantizing q8 at long context costs ~40% decode speed.
- **192K q4** reaches 13.8 GB wired with 7% free: slow and fragile.
- **128K K q8 / V q4** keys are more accurate, but prefill halves and memory still reaches 13.1 GB.
- **Mixed K/V types** in general: with K and V in different types this llama.cpp
  build (2.83.0, Metal) leaves the GPU flash-attention path. Prefill fell from 39
  to 5 tok/s by 28K tokens, and decode at 8K was slower than either pure type.
- **LM Studio app**: Electron overhead, and JIT reloads can request the model's full 262K context and run out of memory.

KV cache per token: **64 KiB at f16, 32 KiB at q8, 16 KiB at q4**. Only 16 of
the 64 layers use full attention. The linear-attention layers keep a fixed-size
state, which is why the cache is this small. Weights are 7.1 GiB.

`llama-server` memory-maps the GGUF, so wired memory looks small right after a
load. GPU buffers are wired on the first request, so measure after sending one.
`bonsai bench` does that.

### Choosing profiles

The five profiles sit on the useful frontier:

- f16 KV is the fastest at long context. q4_0 KV saves memory but decodes 20%
  slower at 15K tokens and 35% slower at 43K. q8_0 is slower than both, so it is
  not offered (see the table below).
- 48K is the smallest window that works with Kilo in `bonsai code`: its prompt
  plus tool definitions take ~15K tokens, and the output reserve takes 8K.
  For `bonsai task` on Kilo it is too small (debug-16g: `fast` restarted three
  tasks at full context and `lite` six, and `lite` failed), so Kilo's task
  default is `long`. Pi's ~4K prompt leaves ~39K, and `fast` became the task
  default with Pi (harness-16g: 44/44 in 3.9 h, one restart at full context).
- Above ~13.3 GB wired the machine slows down sharply, so `fast` and `fast64`
  are the most aggressive settings; they need an otherwise idle Mac.
  `lite` and `long` stay at or below ~12.2 GB.

A 14-hour task run on `long` (December 2026) answered the open question about
its memory: wired peaked at 12.0-12.8 GB per session. Its decode speed depended
on how full the context was, not on how long the server had run: 6.5 tok/s at 15K
tokens, 5.0 at 35K, 4.0 at 55K and 3.1 at 85K, the same in the first hour and the
fourteenth. `max` reached 13.4 GB wired, at the cliff, so it is marked
experimental.

### Decode speed by KV type (debug-16g suite)

The `debug-16g` suite's benchmarks (`evals/benches/dev/debug-16g/`, December 2026, with the
host caches off) show that the slowdown with context comes mostly from the
quantized KV cache. f16 hardly slows down; q8_0 slows down the most. Prefill
speed is the same for all three.

| prompt tokens | f16 (`fast`) | q4_0 (`lite`) | q8_0 (64K) |
|---:|---:|---:|---:|
| 3,800 | 8.97 | 8.36 | 7.22 |
| 15,000 | 8.29 | 6.58 | 4.74 |
| 30,000 | 7.61 | 5.36 | 3.21 |
| 43,000 | 7.07 | 4.53 | 2.50 |
| 58,000 | – | – | 2.01 |

Decode tok/s, 128 tokens after one cold prompt. Wired memory peaked at 12.9 GB
(`fast`), 10.6 GB (`lite`) and 11.6 GB (q8_0 64K). Swap stayed under 0.1 GB in
all three, but `fast` ran at "warn" pressure throughout, with 0.5-0.75 GB
available.

The model server's footprint was the KV cache plus about 0.6 GiB: 1.5 GiB for
`lite`, 3.6 for `fast`, 2.8 for q8_0 64K. So that figure counts the GPU-side KV
cache. In a task run, add up to 0.9 GiB of context checkpoints.

## What the eval suites showed (December 2026)

Two suites on a 16 GB M1 Pro, all on `parson-json-pointer` (multi-session
unless noted). The write-ups are in `evals/passes/dev/debug-16g/legacy/analysis.md`
and `evals/passes/dev/harness-16g/<pass>/analysis.md`; the tables in the
`report.md` next to them.

- **Wall time is model time.** About 75% generating, 25% reading prompts,
  under a minute in tools. About 90% of the generated text is reasoning.
  Session start-up after the first is ~50 s with Kilo, ~25 s with Pi.
- **Generation speed depends on the context, as in the benchmarks.** q4_0 in
  task runs: 6.6 tok/s below 16K, 5.0 at 32-40K, 4.5 at 40-48K, 3.3 at 64-96K,
  2.6 above 96K. f16: 8.3 falling to 7.1 at 40-48K. A harness or setting that
  keeps the context shallow is faster for that reason alone.
- **Defaults.** debug-16g kept `long` as the task default (on Kilo): `max`
  gave the same results an hour slower; `fast`'s faster decode was eaten by
  context-full restarts; one session on `max` passed but took 6.9 h (deep
  context) and wired up to 13.4 GB. harness-16g moved the task default to `fast`
  for Pi (below).
- **Effort.** Medium produced as much reasoning as high and took as long; the
  effort level barely changes how much this model thinks.
- **Reasoning budget.** With 1,024 tokens (48K profiles) 13-25% of steps at
  25-40K context were cut off; with 2,048, 2-8%. Kilo drops old reasoning from
  the context, so a larger budget costs time, not window.
- **Quality vs KV type and context.** No sign that q4_0 degrades reasoning up to
  ~120K in `long`/`max` runs. The one q4_0-vs-f16 comparison at 48K (`lite` vs
  `fast`) had longer reasoning and more budget cut-offs past 35K with q4_0, but
  it is one run each and confounded by a stuck task.
- **Memory was not tight** once the host caches were off: wired medians 10.4
  (`lite`), 11.1 (`long`), 11.9 (`max`), 12.1 GB (`fast`); worst pressure
  "warn"; swap growth ≤ 0.5 GB in multi-session runs. Peaks vary by ±0.5 GB
  between otherwise equal measurements, so a single benchmark is no evidence
  for a sub-GB saving: `-ub 256` looked like 0.9 GB less wired for `max` in
  debug-16g and made no difference when repeated in harness-16g.
- **f16 at 64K fits a benchmark** (13.2-13.3 GB wired, 0.4-0.6 GB available, no swap
  growth, 6.2 tok/s at 58K), but at "warn" with little room. Shipped as the
  experimental `fast64`. In its first task run (next-16g) it wired 13.5 GB and
  decoded at 6.7 tok/s below 16K, slower than `fast`; on the hard problem it
  crashed the Mac.
- **Pi vs Kilo** (harness-16g, two runs each on `long`): Pi passed both (5.9 h
  and 8.5 h), Kilo one of two (8.9 h with two hidden tests failing, 6.9 h).
  At equal context they decode at the same speed; Pi's sessions stay shallower
  (peaks 45-54K vs 84-85K), but that gain is lost in the run-to-run variance:
  output tokens ranged 89K-149K, and in four of five runs one task (usually
  "implement set") took 1.5-3.8 h.
- **Pi on f16 at 48K** (`fast48b`, now `fast`: 8K output reserve, 2K reasoning
  budget) was the fastest run of either suite: 44/44 in 3.9 h at 8.0 tok/s,
  one context-full restart. Part of it is luck (89K output tokens, the fewest),
  but at equal depth f16 decoded 21% (below 16K) to 48% (32-40K) faster than
  q4_0. Memory was at the edge (wired peak 13.3 GB, swap +0.9 GB). One run;
  `16g-defaults` (then `local-16g`) repeats it.
- **December passes (local-16g, next-16g, hard-16g; Pi).** `fast` repeated the
  reference job in 2.2 h (44/44, 54K tokens) and finished the hard problem's
  work in 5.4 h (124/124), though the loop stopped it on a task that filled its
  context three times; `long` took 11.3 h there (123/124). `lite` as a task
  profile: 3.3 h, 11 GB. A 1K budget and low effort saved nothing. `fast64` was
  slower than `fast` and crashed the Mac on the hard problem. The ten sessions
  that filled their context all ran checks beyond their task, six after the
  task's verify command had passed. Write-ups:
  `evals/passes/dev/{local,next,hard}-16g/2026-12-0*/analysis.md`.
- **Second round (16g-breadth, 16g-all; Pi on `fast`, 0.5.1).** The four new
  problems work on macOS; a single session did signup-a11y in 1.2 h, the loop in
  3.3-3.5 h, with the same score. Repeats: json-pointer 3.6 h (44/44), json-patch
  7.2 h (123/124). No memory pause; wired at most 13.2 GB. Every context-full
  session was a json-patch implementation task checking its untested code with
  throwaway programs, which found real bugs in at least four sessions. Write-ups:
  `evals/passes/16g-{breadth,all}/*/analysis.md`.
- **Plans were too fine for small jobs.** On the one-function problem the
  planners made 8-10 tasks to reach the prompt's "8-20" and took 1h35m-2h15m
  where one session took 48-49 minutes. The prompt now sizes the plan to the goal.

## Memory, swap and the crash

macOS has no pagefile. It has compressed memory and swap files, and both only
apply to ordinary CPU memory such as browser tabs and app heaps. The model
weights, KV cache and compute buffers are Metal-wired and can never be swapped
out. Going past the wired limit does not degrade gracefully: it stalls the
machine and can panic it. This happened once while a reload was requested
while a previous instance was still resident.

Practical rules:

- Use a still wallpaper and no Aerial screen saver for long runs. macOS's moving
  wallpaper decodes video on the GPU: before two task runs in December,
  `VTDecoderXPCService` held 3.7-3.9 GB and `WallpaperAerialsExtension` ~0.9 GB,
  and with the model loaded wired memory reached 14.4 and 15.1 GB on a 16 GB Mac
  (every other session of those runs: 12.5-12.9 GB). A fullscreen app hides the
  wallpaper and stops the decoding; in one run that crashed the Mac, the
  terminal stuttered until it went fullscreen. `bonsai task` and `bonsai eval`
  warn about it before a run, and `bonsai task` pauses the model server when
  memory gets critical (`task.MemoryGuard`).
- Never run the LM Studio app with the model loaded and bonsai-mac at the same time.
  Some `lms` CLI commands start the LM Studio service in the background.
- Leave ~2 GB free at idle. Use `lite` when a browser is open.
- Swap and compressor usage persist across model reloads. Reboot for a clean
  baseline before you judge a profile.
- macOS keeps "Pages free" near zero by design. `bonsai status` reports
  available memory (free + inactive + purgeable) and the kernel's pressure level.

## Host memory: prompt cache and context checkpoints

Wired memory is only half of it. llama-server also keeps two caches in ordinary
memory, which macOS compresses and swaps:

- **Context checkpoints.** The model's 48 linear-attention layers keep a fixed
  state (f32, 48 × 128 × 128 per layer) that cannot be rolled back like a KV
  cache. To step back, for example when Kilo drops the previous turn's reasoning,
  llama-server copies the whole state, 149.6 MiB, 1-3 times per request. The
  default keeps 32 per slot: 4.7 GiB.
- **The prompt cache** (`--cache-ram`, 8 GiB by default). When a request keeps
  less than half of the slot, as every new bonsai session does, the server saves
  the slot first: its KV plus all its checkpoints, 4.4-6.3 GiB per session.

With ~13 GB wired, about 3 GB is left for everything else. Overnight, llama-server
held 7.5 GB of compressed memory and swap reached 6.6 GB; stopping the server
freed 8.3 GB of it. Stopping both Kilo daemons freed 0.6 GB. The cache never paid
off: in 250 requests over 12 sessions it saved 11 finished sessions and served
none of them again. A new session shares only Kilo's prompt with the last one,
and the live slot already holds that.

bonsai-mac therefore runs llama-server with `--cache-ram 0` and
`--ctx-checkpoints 6` (0.9 GiB). Six checkpoints are enough to step back a turn;
a longer jump back means a new prefill.

The sizes in the server log match this exactly. Each evicted cache entry, less
its KV (18 KiB per token at q4_0) and one live state, is a whole number of
149.6 MiB checkpoints:

| evicted entry | session | tokens | checkpoints |
|---:|---|---:|---:|
| 4,521 MiB | T0 | 35,850 | 25 |
| 5,528 MiB | T2 | 42,021 | 31 |
| 5,872 MiB | T3 | 61,602 | 31 |

### Checking memory yourself

`ps` and RSS cannot show this: RSS leaves out compressed and swapped pages, so a
process whose memory went to swap looks small. These do show it:

- `top -l 1 -o cmprs -n 12 -stats pid,command,mem,cmprs`, or Activity Monitor's
  Memory tab with the Compressed Memory column. MEM is the footprint, compressed
  pages included.
- `vm_stat | grep 'stored in compressor'` (16 KiB pages) and
  `sysctl vm.swapusage` for the whole system.
- To find who holds it: note both, stop one suspect (`kilo daemon stop`, then
  `bonsai stop`), wait 30 seconds and look again. What stays belongs to other apps.

Task runs record the model server's footprint per session as
`peak_server_footprint_gb`, and eval runs keep a reading a minute in
`logs/memory-NN.jsonl`. A model server footprint that keeps growing within a
session would point at a leak; in a healthy run it levels off at the KV cache
plus ~0.6 GiB, plus up to 0.9 GiB of checkpoints.

## Power

On a MacBook, bonsai reads the whole Mac's power draw with memory, every 15 seconds,
from the battery controller's telemetry (`ioreg -r -c AppleSmartBattery`, its
`PowerTelemetryData`; no sudo). It is the draw of the whole machine, screen and other
apps included, on the adapter or on battery. The controller reads the draw about once
a second and publishes once a minute: its latest reading (`SystemLoad`, mW), which is a
single moment and can be 15 W off the minute's average, and a running sum of all
readings with their count (`AccumulatedSystemLoad`, `SystemLoadAccumulatorCount`).
bonsai takes the averages from the sums, so peak means the highest one-minute
average. On an M1 Pro running Qwen4 these matched macmon's `sys_power` within 2 % for
each minute over five minutes, while the latest readings were up to 7 W off.

Each session's summary shows a `power` line (peak, average and the energy used in
Wh), as do the run totals and eval reports; `logs/memory-NN.jsonl` keeps `power_w`, the
latest minute's average, with each reading. The minute under way when a session
starts is left out. A desktop Mac has no battery controller and shows no power line.
Tools that report the chip alone (`sudo powermetrics --samplers cpu_power,gpu_power`,
macmon's `all_power`) read lower: about 16 W of the 27 W in that check.

## The date in Kilo's prompt

Kilo's system prompt includes today's date. The first request after midnight
therefore differs from the cached prompt about 15K tokens in, at the end of Kilo's
prompt. With no checkpoint that early, the whole session is processed again: 22
minutes for 62K tokens in one run. `bonsai task` ends a session at the first step
after the date changes, if it already holds more than 32K tokens. The next session
resumes the task from its checkpoint.

## Sampling

The profiles use the model card's thinking-mode settings: temperature 1.0,
top_p 0.95, top_k 20, min_p 0, no presence or repetition penalty. Until
2 December 2026 they used 0.7 / 0.8 / 20 / 0, the card's non-thinking set
without its presence penalty of 1.5. A `parson-json-pointer` multi run took under
8 hours on the old settings and 13.9 hours on the new ones. Two of its tasks took
9.6 of those hours: one fixed a bug the task before had left, the other needed two
sessions near full context. One run against one can't tell sampling from luck.
The `debug-16g` suite runs that job twice on the same settings to show how much
identical runs differ.

## Reasoning budget and output limits

The output limit Kilo sets includes reasoning tokens, and llama-server does not
report reasoning tokens separately. A 4,096-token cap can therefore be used up
entirely by thinking, and the step ends with `finish_reason=length`. In one
session the model redrafted the same list in a 13K-character reasoning block.

The server-side `--reasoning-budget` fixes this. Per-request budgets are ignored
by this llama-server build. With the budget message "Enough planning. Produce
the final answer now.":

| budget | completion tokens | finish | result |
|---|---:|---|---|
| none | 1,024 | length | no answer |
| 256 | 381 | stop | valid command |
| 1,024 | 1,091 | stop | valid command |

bonsai-mac uses 2,048 for every profile (until 0.5.0 the 48K profiles had 1,024,
which cut off 13-25% of task steps at 25-40K context; see below). next-16g tried
1,024 again on `fast` with Pi: the same output per step (523 tokens against
492-584 on 2,048), more steps (188) and two sessions at full context. To remove the
cap for a profile, set `"reasoning_budget": 0` in `~/.config/bonsai/config.json`.

The model's chat template accepts `low`, `medium` and `xhigh` effort, but Kilo
sends `high`. The bundled `chat_template.jinja` maps `high` to `xhigh`; the stock
template returns HTTP 400 instead.

Effort changes one sentence at the top of the system prompt. `xhigh` asks the
model to think carefully, validate assumptions and consider alternatives. `low`
asks for brief thinking. `medium` adds nothing. `bonsai task` and eval runs pass
effort `high` (Kilo's `--variant high`), so they run at `xhigh`. `bonsai code` opens Kilo without a
variant, so unless you pick one there, the request carries no effort and
llama-server's `--reasoning-effort medium` applies.

How much it matters: in the 13.9-hour `parson-json-pointer` run, reasoning was
392K of the 594K characters the model generated, about two thirds. Most steps
think briefly (median 331 characters), but the 27 steps (11%) that ran into the
2,048-token budget hold half of all reasoning. Decode took 11.9 of the 13.9
hours, so reasoning took roughly half the run's time. `medium` (debug-16g) and
`low` (next-16g, 697 tokens per step, the most of its pass) did not shorten it.

## Steering re-reads the session

llama-server runs with `--no-reasoning-preserve`: the chat template keeps an
assistant turn's reasoning only after the last user message. A task session has
one user message, so its reasoning stays and the prompt cache grows step by step.
A steering message (the context nudge, or `bonsai steer`) is a user message: from
then on every earlier turn is sent without its reasoning, the prompt differs from
the cache right after the system prompt, and the model's recurrent state can't
step back that far, so the server reads the whole session again.

In the 16g-all pass each of the 19 nudges cost 18-30K tokens of prefill, 6-7.5
minutes (2.3 h in all), and shrank the context by 0.7-13.7K (7.6K on average).
That freed room let 5 tasks finish instead of filling their window. A new message
in `bonsai code` with Pi takes the same path (not measured yet).
`--reasoning-preserve` would avoid the re-read and lose the trim; untried.

## Compaction

Kilo compacts a session when the next request would exceed roughly
`context - output` tokens. The summary is written by the local model and is
lossy. In the 64K run that removed the 64K profile:

- 65,536 context minus 8,192 output leaves 57,344 usable tokens.
- Kilo's prompt and tools took 14,949, and the plan files ~3,300.
- Reading `parson.h` and all of `parson.c` added ~39,000, which pushed the
  conversation to 57,430 tokens: compaction triggered before the first edit.
- The summary then told the next turn to "re-read full parson.h and parson.c",
  which would have looped.

The fixes, all built into `bonsai task`:

- fresh sessions per task, so a session rarely gets near the limit;
- the agent reads line ranges (≤250 lines), never whole files;
- small tasks (target ≤10% of the window, ceiling 20%), checked before each session;
- no compaction at all: a session whose context is nearly full (2K tokens
  before Kilo's threshold) is ended, and the next one resumes from the newest
  checkpoint.

## Cold prefill

Prefill runs at ~56-64 tok/s. A fresh Kilo session with its 15K prompt takes
about 4.5 minutes before the first token. Later turns reuse the cached prefix
and answer in 10-13 s. A full 128K prefill takes ~37 minutes, which is why the
Kilo provider timeout is 90 minutes.

## KV cache quality (q4_0)

A community report on a V100 measured q4_0 KV at +0.16% perplexity over f16 and
retrieval at 8/8 for both up to 128K. That run used Prism's llama.cpp fork, which
rotates the K cache and supports a mean-centring bias. Both llama.cpp builds
bonsai uses now rotate Q, K and V (a Hadamard transform) before a quantized
cache by default; `LLAMA_ATTN_ROT_DISABLE=1` turns that off, and a profile's
`"attn_rot": false` sets it. In practice q4_0 works for agent runs; its main
cost is decode speed at long context, and little of that is the rotation
(`16g-showdown-candidates`, 16 December 2026, one benchmark each, decode tok/s):

| cell | rotation | 4K | deep |
|---|---|---:|---:|
| `lite` (Bonsai PTQ1_0, 48K q4_0, PrismML's build) | on | 13.0 | 7.2 at 28K |
| | off | 13.0 | 7.2 at 28K |
| `qwen4-long` (96K q4_0, Homebrew's build 13368) | on | 18.3 | 16.0 at 60K |
| | off | 21.2 | 17.9 at 60K |

On PrismML's build it costs nothing (its log confirms it was off), so `lite`'s
slowdown when deep is the q4_0 cache itself. Qwen4 decodes 12-16% faster without
it; turning it off for `qwen4-long` and `qwen4-max` would first need a task run
to show the answers don't suffer.

## Models and profiles (16g-profile-design, December 2026)

`16g-prismml` and `16g-profile-design` benchmarked each packing and each window
on a 16 GB M1 Pro (`evals/benches/16g-prismml/`, `evals/benches/16g-profile-design/`;
one cold prompt per size, 128 tokens decoded, PrismML's build b12368 for the
PrismML packings, Homebrew's 12977 for Q2_0 and Qwen4).

**Packings at 48K, f16 cache** (decode tok/s at 4K / 15K / 30K tokens):

| file | decode | prefill | wired |
|---|---|---:|---:|
| Q2_0, Homebrew's llama.cpp | 9.3 / 8.5 / 7.8 | 65 → 56 | 12.4-12.5 |
| Q2_0, PrismML's | 12.2 / 10.9 / 9.7 | 66 → 57 | 12.3-12.8 |
| PQ2_0 | 15.5 / 13.5 / 11.8 | 66 → 57 | 12.0-12.1 |
| PTQ1_0 | 14.3 / 12.8 / 11.2 | 55 → 48 | 10.9-11.8 |
| PTQ1_0 + MTP drafts | 13.2 / 12.0 / 10.5 | 53 → 47 | 11.7-11.8 |
| PTQ1_0 + n-gram drafts | 10.8 / 7.9 / 12.3 | 54 → 48 | 11.0-11.7 |

PrismML's kernels alone make Q2_0 30% faster; PQ2_0 is the fastest packing,
PTQ1_0 7% slower but 1.2 GB lighter. Neither kind of draft pays, even on the
bench prompt that flatters n-gram drafts. The same weights give the same
answers: PQ2_0 did the medium problem in 1h54m (44/44, 5/5 tasks), PTQ1_0 had
44/44 at 4 of 5 tasks after 1.5 h when it was stopped; Q2_0 had taken 3.9 h on
an older bonsai. bonsai uses PTQ1_0: one 6 GB file, and the 1.2 GB buys every
profile a larger window.

**PTQ1_0 by window** (decode tok/s from 4K to the deepest size):

| cell | context | cache | decode | wired |
|---|---:|---|---|---:|
| 48K f16 | 48K | f16 | 14.3 → 11.2 at 30K | 10.9-11.8 |
| 48K f16, GPU batch 256 (`fast`) | 48K | f16 | 14.6 → 11.3 at 30K → 10.2 at 43K | 10.8-11.7 |
| 64K f16, GPU batch 256 | 64K | f16 | 14.5 → 11.3 at 30K → 9.1 at 58K | 11.8-12.0 |
| 64K q4_0 | 64K | q4_0 | 13.0 → 7.0 at 30K → 4.7 at 58K | 9.3-10.0 |
| 128K q4_0 (`long`) | 128K | q4_0 | 13.0 → 4.6 at 60K | 10.6-10.7 |
| 192K q4_0 (`max`) | 192K | q4_0 | 13.0 → 2.8 at 113K → 1.9 at 178K | 12.0-12.6 |

PQ2_0 at the same cache wires ~1.2 GB more (48K q4_0 10.1-10.8, 96K q4_0
11.1-11.8, 128K q4_0 12.0-12.2, 2.9 tok/s at 113K). A GPU batch of 256 costs
PTQ1_0 no prefill (54.7 against 54.5 tok/s) and shrinks the compute buffers, so
64K f16 with it wires no more than 48K without it. q8_0 is still the slowest
cache on PrismML's build (PQ2_0, 64K: 10.9 / 6.2 / 3.9 / 3.0 / 2.3 tok/s at 4K
to 54K), as on upstream (see [Decode speed by KV type](#decode-speed-by-kv-type-debug-16g-suite)).

**Qwen4** (Homebrew's llama.cpp; decode tok/s, wired GB):

| cell | decode | wired | read back from SSD |
|---|---|---:|---|
| 48K f16, 10 layers on the CPU (`qwen4-fast`) | 22.8 → 20.8 at 43K | 12.1-12.2 | ~1 GB a prompt |
| 48K f16, 18 layers (`qwen4-lite`) | 20.6 → 13.4 at 43K | 10.5-10.6 | ~2 GB |
| 48K f16, 8 layers | 16.8 → 15.3 at 43K | 12.4, "warn" | 2-4 GB |
| 16K f16, 6 layers | 26.1-26.7 | 12.1 | <1 GB |
| 128K f16, 14 layers | 7.8-8.3 | 13.4, "warn" | 14-115 GB; the server died at 126K |
| 256K q8_0, 14 layers | – | – | did not load ("Compute error") |

Fewer layers on the CPU is not faster once memory runs short: the experts on
the CPU and the n-gram table are mapped files, and they are what macOS evicts.
10 layers at 48K is the sweet spot; long and max need a q4_0 cache and more
layers on the CPU. On the second day those held up:

| cell | decode | wired | read back from SSD |
|---|---|---:|---|
| 96K q4_0, 14 layers (`qwen4-long`) | 15.7 / 14.3 → 14.9 at 88K | 10.9 | ~1.5 GB |
| 192K q4_0, 18 layers (`qwen4-max`) | 12.3 / 11.4 → 11.0 at 178K | 11.1-11.2 | |

**Task runs, second day** (the medium problem, `parson-json-pointer`, Pi):

| profile | result | time | sessions | peak context | output tokens | decode at depth | wired |
|---|---|---|---:|---:|---:|---|---:|
| PTQ1_0 64K f16 | 44/44, hidden tests pass | 4h15m | 6 (1 full) | 59.6K | 113K | 9.6 at 48-64K | 12.4, "warn" |
| PTQ1_0 48K f16 (now `fast`) | 44/44, hidden tests pass | 1h42m | 5 | 34.7K | 54K | 11.0 at 32-40K | 11.5 |
| `qwen4-lite` | make test 448/448; hidden tests crash | 1h13m | 6 | | | 17.2 | 11.1 |

At 64K, T1 took 1h00m (36m at 48K) and the last task 2h28m over two sessions
(7.5m at 48K): its new tests crashed, and the session debugged that up to a
full window at 9.5 tok/s, then the next one again for an hour. One bad task is
partly luck, but the deeper window made it dearer (later nudge, slower decode,
13 of 176 steps at the reasoning budget against 7 of 87) and kept memory at
"warn" with ~1 GB free, and nothing finished sooner for it: `fast` went back to
48K. `lite` keeps 48K (Kilo's prompt needs it) on a q4_0 cache, ~2 GB lighter
and slower when deep. Qwen4's crash was a real bug: setting a missing key
added it instead of failing, so the tree owned a value the caller then freed.

## Ornith 35B-A3B (dropped)

Tried in 0.6.x and dropped after one run: Ornith-1.5 35B-A3B, a mixture of
experts that reads 3B of its 35B parameters a token, at IQ2_XXS
([bartowski's GGUF](https://huggingface.co/bartowski/Ornith-1.5-35B-A3B-GGUF),
10.3 GB, the smallest file, "very low quality" by bartowski's own table). Its
vendor reports 79.0 on SWE-bench Verified at full precision, against PrismML's
75.6 for Bonsai 2.5. It ran with its card's sampling for general use
(temperature 0.6, top_p 0.95, top_k 20), the GGUF's own chat template, and the
experts of 4 of its 40 layers on the CPU.

**Speed, as hoped** (16g-new-models, 14 December 2026, M1 Pro): the benchmark
decoded 28.6 tok/s at 4K and 25.0 at 32K, and read prompts at 276-316 tok/s;
in the task run 25-32 tok/s, about three times Bonsai's 8.5, with 12.4 GB
wired at the peak (estimate 12.7) and 0.7 GB left available.

**Quality, not** (one task run, since deleted): 7 sessions and 2.5 hours
on the first task of the medium problem, which Bonsai finishes in one or two,
until the run was interrupted. It pasted new functions inside an existing
function's body, wrote a test that expects `/a~0b` to find the key `a~0b`
(RFC 6901 decodes it to `a~b`), then spent five sessions on that test and a
tokenizer that never split on `/`. 51 of 277 steps hit the 2K reasoning budget
(Bonsai: 2-8%), mostly in "wait, let me re-read" loops. Bonsai's 2 bits are
trained into it; Ornith's come from compressing it after training, and at
IQ2_XXS that cost too much.

**Why not a larger file.** IQ2_M (12.5 GB) and Q2_K (13.1 GB) are only a
little better; IQ3_XXS (15.3 GB) is the step that matters, and it doesn't fit
in 16 GB: with most experts on the CPU, read from the SSD where the page cache
misses (read-only, so no wear), decode would fall to an estimated 8-15 tok/s,
about where Bonsai is. Qwen4, below, tests the same idea with a 2-bit file
that loses little on Unsloth's accuracy mix, and keeps part of itself on the
SSD already.

## Qwen4 35B-A3B

Qwen4-35B-A3B (3 December 2026, Apache 2.0) is a mixture of experts that reads
3B of its 35B parameters a token: 40 layers, of which 10 keep a KV cache (2
heads of 256, so 20 KiB a token at f16: 48K is 0.94 GiB, a third of
Bonsai's), plus a 20B-parameter n-gram table ("engram") that is
looked up, not multiplied. Its vendor puts it ahead of Qwen3.8-27B, Bonsai's
base, in 10 of 12 benchmarks. On Unsloth's accuracy mix its 2-bit files lose
little: UD-IQ2_XXS 93.6% and UD-IQ2_XS 93.8% against 95.3% for BF16; the
1-bit ones loop (IQ1_S 89.6%). bonsai pins
[Unsloth's UD-IQ2_XXS](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF),
two files: the model (11.9 GB, 11.06 GiB) and the table (IQ4_NL, 11.5 GB, the
same in every quant and the smallest version of it).

**Fitting it.** llama.cpp keeps the table on the CPU and reads it from the SSD
as needed (`-ot per_layer_token_embd=CPU --load-mode mmap --lazy-mode on`, from
Unsloth's guide), so only the first file goes to the GPU. With every layer there,
48K f16 would wire ~14 GB, past the cliff, so `--n-cpu-moe N` keeps the
experts of the first N layers in ordinary memory and runs them on the CPU
(~0.23 GiB less wired a layer). That memory is a mapped file, not wired, so
macOS can evict it under pressure and read it back from the SSD: slower, but
no stall. The estimate is weights on the GPU + KV cache + 3.0 GiB (what the
Bonsai profiles wire beyond weights and cache: 2.4-3.5). The
one 16 GB M1 Pro report kept every layer on the GPU: it loaded at most 24K with
an f16 cache, ran at 19.4 tok/s, read 164-583 MB/s from the SSD and had 9.5 GB
of swap ([Unsloth discussion 71](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/discussions/71)).
The KV cache wasn't the problem: 24K at f16 is 0.47 GiB.

| profile | ctx | KV | experts on CPU | wired (est.) | use |
|---|---:|---|---:|---:|---|
| qwen4 | 48K | f16 | 10 layers | 12.7 GB | tasks with Pi, like `fast` |
| qwen4-lite | 48K | f16 | 18 layers | 10.9 GB | the least wired |
| qwen4-long | 96K | f16 | 14 layers | 12.7 GB | Kilo's task profile, like `long` |

The risk is the memory that isn't wired. The experts on the CPU (2.3 GiB on
`qwen4`) and the table's hot rows share the ~3 GB macOS leaves, so a request
may keep reading from the SSD: slower, not a stall. `bonsai bench` warns when
that happens, and `16g-qwen4` benchmarks 6 layers on the CPU against 10.

**Settings.** It needs llama.cpp b12969 or later (Homebrew's 1.1.1 has it;
LM Studio's bundled build doesn't), and bonsai says so before starting it.
Sampling is the model card's thinking set, as for Bonsai, with min_p 0.01, which
Unsloth advises for its 2-bit and smaller files because they can loop (it also
advises presence_penalty 1.5, left out here because it would push the model away
from repeating identifiers in code). Its template knows the efforts xhigh, high,
low and off, not medium, so the server's default effort is high for it. The
GGUF's own chat template; the 2K reasoning budget, the output limit and the
other server flags are Bonsai's.

**Drafting with its MTP head: slower.** Every Unsloth file carries Qwen4's MTP
head, and upstream llama.cpp drafts with it (builds before 13005 fed the head
the wrong hidden input; #33702, #33778). Unsloth recommends 2 tokens a draft
with no probability cut; one M5 24 GB report went from 33 to 43 tok/s at 98K
with 1. On the M1 Pro (`16g-showdown-candidates`, 16 December 2026, build 13368,
`qwen4-fast` with and without; decode tok/s at 4K / 24K / 43K):

| drafts | 4K | 24K | 43K | accepted | wired | read back a prompt |
|---|---:|---:|---:|---:|---:|---|
| none | 21.1 | 22.4 | 20.5 | | 12.1 | 0.7-1.4 GB |
| 2 tokens | 16.9 | 18.3 | 14.2 | 61% | 12.7-12.8, "warn" | 2.7-4.2 GB |
| 1 token | 12.7 | 17.8 | 15.9 | 76% | 12.7-12.8, "warn" | 2.6-4.7 GB |

The easy problem with drafts of 2 passed as before (15/15) but generated at
15.1 tok/s against 19.1 and took 24m30s against 12m54s, its prompts read
slower too (56 s of start-up a session against 21). The drafts are accepted
often enough even on this repeated-paragraph prompt; what costs is memory: the
head's layer and its experts stay on the GPU (+0.6 GB wired), which pushes the
mapped experts and the n-gram table out, so every prompt reads gigabytes back
from the SSD. A newer head (Unsloth updated it on 7 December) wouldn't change
that; on a Mac with more memory it should pay, as on the M5. Without drafts,
build 13368 decodes as 12977 did (22.8 → 20.8); its "Flash Attention over K/V
rows not supported" warning for one layer costs nothing measurable.

## AitherZeal 35B-A3B (didn't load)

[AitherZeal-35B v2](https://huggingface.co/Aitherium/AitherZeal-35B-Orchestrator-v2-PTQ1_0-MoTE)
(Aitherium, Apache 2.0) is Qwen4-35B-A3B with its routed experts trained to
ternary weights (quantization-aware), as Bonsai's are, in PrismML's PTQ1_0:
8.8 GiB on the GPU against 11.1 GiB for Qwen4's IQ2_XXS, so every expert would
fit there at `qwen4-fast`'s memory. Its vendor reports scores from its own suite
only and runs it in its own engine (CUDA, Vulkan, NEON; no Metal). v2 because
the vendor's v2.1 card reports 2 of 5 tool calls and loops without its engine's
loop steering, and Engineer-v1-Mixed puts 14.3 GiB on the GPU.

No llama.cpp loads it on a Mac (16 December 2026). Upstream runs PTQ1_0 on the
CPU only; PrismML's release lacks Qwen4's tokenizer. On PrismML's Qwen4 branch
(commit 938a15ff, built by hand) the file fails at its header: it has
`prism.hadamard.block_size` twice, which every llama.cpp refuses. Past that,
PrismML's branch also refuses Hadamard-folded weights on Qwen4, which upstream
allowed on 15 December (#34647, two lines). Patching llama.cpp for a candidate
was too much, so bonsai dropped it; worth another look once a llama.cpp release
loads it on Metal and the file is fixed.

## Why not MLX

The MLX pack (`prism_hadamard_qwen35`) needs Prism's own Python loader; stock
MLX and LM Studio cannot load it. Community benchmarks put MLX within ±10% of
llama.cpp on Apple Silicon (+11% on an M3 Max, -8% on an M4 Pro). The gain does
not justify maintaining a custom server.

Checked again in December 2026, for Bonsai 2.5: PrismML's demo serves the 27B
MLX pack, text only, through its own loader; mlx-lm 0.32.0 can't load the packs
yet (PrismML's formats page), and has no path for the model's MTP head. In
PrismML's community table the closest pair on one chip is an M4 Pro, Bonsai 2:
PQ2_0 on Metal decodes 20.5 tok/s, MLX 2-bit 18.9. llama.cpp keeps everything
bonsai has built on: llama-swap, the API key, context checkpoints, the
reasoning budget. PrismML's llama.cpp build (next section) gets the faster
kernels without leaving it.

## PrismML's llama.cpp, other packings, speculative decoding

Written before we measured it; our numbers, and the choice of PTQ1_0, are in
[Models and profiles](#models-and-profiles-16g-profile-design-december-2026).
What was known from others:

| file | size | loads on | known speed on Apple Silicon |
|---|---:|---|---|
| Q2_0 (default) | 7.67 GB | Homebrew's llama.cpp, PrismML's | ours: 8.7-9.0 tok/s decode, ~60 prefill (M1 Pro) |
| PQ2_0 | 7.25 GB | PrismML's | Bonsai 2 27B: faster than PTQ1_0 on M3 Max, M4 Pro and M5 Air (decode +11%, +18%, +11%) |
| PTQ1_0 | 5.99 GB | PrismML's | M1 Pro, llama-bench: 11.7 tok/s decode, 62 prefill (one blog post, q4_0 KV) |
| any, `-mtp` | +0.24 GB | PrismML's | MTP drafting on an M4 Pro: about 1.1x decode, prefill a little slower |

Sources: PrismML's model card and formats page, the community-benchmarks table
in github.com/PrismML-Eng/Bonsai-demo (Bonsai 2, same packings), its
SPECULATIVE.md and `presets/llama.cpp/mtp-metal.json`, and a dev.to write-up of
Bonsai 2.5 on a 16 GB M1 Pro. PrismML's demo uses PQ2_0 on Metal and PTQ1_0 on
CUDA; the M1 Pro number for PTQ1_0 has no PQ2_0 or Q2_0 figure from the same
tool beside it, so which packing decodes fastest on an M1 Pro is open.

What is certain is memory: PTQ1_0 is 1.56 GiB smaller than Q2_0, which moves
`fast` from 13.3 to about 11.7 GB wired, and `fast64` (f16 at 64K, crashed a
Mac at 13.5 GB) to about 11.9. bonsai adjusts a profile's wired estimate by the
difference in file size when `"weights"` switches it.

How bonsai runs it (`config.MODELS`, `server.swap_config`): each profile
names a file (`model`) and may name a runtime; each llama-swap entry gets the
llama-server that file needs, so one server can hold Q2_0 profiles on Homebrew's
build and PTQ1_0 profiles on PrismML's. PrismML's build is a pinned release
archive (prism-b12368-cefef7c, the one PrismML's demo pins), checked against
its SHA-256 and unpacked into `~/.local/share/bonsai/runtimes/`. Profiles whose
file or runtime is missing are left out of llama-swap's config, and asking for
one says which `bonsai setup --download` fetches it.

**Speculative decoding** is a profile key, `spec`:

- `ngram-mod` (upstream llama.cpp too): drafts 48-64 tokens when the last 24
  tokens already appeared in the context, as when an edit repeats the code it
  changes. ~16 MB. On this hybrid model a draft can't be rolled back token by
  token, so llama-server copies the 48 linear-attention layers' state (~150 MiB)
  before each draft and restores it when part of the draft is rejected. How
  often agent sessions repeat 24-token runs decides whether that pays.
- `draft-mtp` (PrismML's build, an `-mtp` file): the model's own head drafts 1
  token, kept only at p >= 0.6 (PrismML's Metal preset; `spec_draft` changes
  the length). Rollback is per token: the recurrent state keeps a second copy
  (+~150 MiB), and the head's layer has its own KV cache. Estimate: +0.5-0.6 GB
  wired. On CUDA PrismML measures 1.5-1.8x with 3-token drafts; on Metal 1.1x.
  A llama.cpp issue (#23752) saw MTP make a Qwen3.5 9B up to 28% slower on an
  M1 Max, so the M1 Pro may lose.

Output is the same with and without drafts; the server samples at
temperature 1, which lowers acceptance compared with the greedy numbers above.
llama-server logs a line per verified draft ("accepted 1/1 draft tokens");
bonsai drops those from eval logs and server-log excerpts, and keeps the
per-request "draft acceptance" summary. `bonsai bench` records drafted and
accepted tokens from the response's `timings`. Its prompt asks for a summary of
a repeated paragraph, so `ngram-mod` numbers from it overstate what an agent
session gets; use the task runs in `16g-prismml` for that.

## Overnight runs

`bonsai task` keeps the Mac awake (`caffeinate -i -m`) for as long as it runs.
`caffeinate` does not prevent sleep when the lid closes, so keep the lid open or
use clamshell mode with power and an external display. Plug in the charger.

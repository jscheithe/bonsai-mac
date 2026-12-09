# Measurements and design notes

Everything here was measured on a **16 GB Apple M1 Pro** with LM Studio's bundled
llama.cpp (build 12720, commit `33aeb17`) and Kilo 7.x. Speeds are llama-server's
own timings. "Wired" is system-wide wired memory from `vm_stat` (16 KiB pages), so
it includes ~2 GB that macOS wires anyway. Numbers vary from run to run. Run
`bonsai bench` to measure your own Mac.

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

The `debug-16g` suite's benchmarks (`evals/benches/debug-16g/`, December 2026, with the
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
unless noted). The write-ups are in `evals/passes/debug-16g/legacy/analysis.md`
and `evals/passes/harness-16g/<pass>/analysis.md`; the tables in the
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
- **f16 at 64K now fits** (13.2-13.3 GB wired, 0.4-0.6 GB available, no swap
  growth, 6.2 tok/s at 58K), but at "warn" with little room. Shipped as the
  experimental `fast64`; untested in a task run, where wired runs ~0.5 GB
  above a benchmark.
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
  `local-16g` repeats it.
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
which cut off 13-25% of task steps at 25-40K context; see below). To remove the
cap for a profile, set `"reasoning_budget": 0` in `~/.config/bonsai/config.json`.

The model's chat template accepts `low`, `medium` and `xhigh` effort, but Kilo
sends `high`. The bundled `chat_template.jinja` maps `high` to `xhigh`; the stock
template returns HTTP 400 instead.

Effort changes one sentence at the top of the system prompt. `xhigh` asks the
model to think carefully, validate assumptions and consider alternatives. `low`
asks for brief thinking. `medium` adds nothing. `bonsai task` and eval runs pass
`--variant high`, so they run at `xhigh`. `bonsai code` opens Kilo without a
variant, so unless you pick one there, the request carries no effort and
llama-server's `--reasoning-effort medium` applies.

How much it matters: in the 13.9-hour `parson-json-pointer` run, reasoning was
392K of the 594K characters the model generated, about two thirds. Most steps
think briefly (median 331 characters), but the 27 steps (11%) that ran into the
2,048-token budget hold half of all reasoning. Decode took 11.9 of the 13.9
hours, so reasoning took roughly half the run's time. Whether `medium` saves that
without costing quality is what the `debug-16g` suite's `--variant medium` run tests.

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
rotates the K cache and supports a mean-centring bias. Stock llama.cpp has
neither, so q4 keys may be slightly worse here. In practice q4_0 works for agent
runs; its main cost is decode speed at long context.

## Why not MLX

The MLX pack (`prism_hadamard_qwen35`) needs Prism's own Python loader; stock
MLX and LM Studio cannot load it. Community benchmarks put MLX within ±10% of
llama.cpp on Apple Silicon (+11% on an M3 Max, -8% on an M4 Pro). The gain does
not justify maintaining a custom server.

## Overnight runs

`bonsai task` keeps the Mac awake (`caffeinate -i -m`) for as long as it runs.
`caffeinate` does not prevent sleep when the lid closes, so keep the lid open or
use clamshell mode with power and an external display. Plug in the charger.

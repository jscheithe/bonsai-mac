# Measurements and design notes

Everything here was measured on a **16 GB Apple M1 Pro** with LM Studio's bundled
llama.cpp (build 12720, commit `33aeb17`) and Kilo 7.x. Speeds are llama-server's
own timings. "Wired" is system-wide wired memory from `vm_stat` (16 KiB pages), so
it includes ~2 GB that macOS wires anyway. Numbers vary from run to run. Run
`bonsai bench` to measure your own Mac.

Profile names changed in 0.2.0. The names in earlier versions map like this:

| 0.2.0 | earlier | context | KV |
|---|---|---:|---|
| `fast` | `bonsai` (default) | 48K | f16 |
| `lite` | `bonsai-browser` | 48K | q4_0 |
| `long` | `bonsai-96k` | 96K | q4_0 |
| `max` | `bonsai-long` | 128K | q4_0 |
| (removed) | `bonsai-64k` | 64K | q4_0 |

## Speed and memory

| profile | ctx | KV | prompt tokens | prefill tok/s | decode tok/s | wired | free | kept |
|---|---:|---|---:|---:|---:|---:|---:|---|
| fast | 48K | f16 | 7,498 | ~63 | 8.70 | 13.3 GB | 13-17% | yes |
| fast | 48K | f16 | 23,878 | ~55 | 7.86 | 13.3 GB | 9-17% | yes |
| lite | 48K | q4_0 | 3,995 | 64.5 | 8.33 | 10.1 GB | 31% | yes |
| lite | 48K | q4_0 | 20,399 | 56.4 | 5.83 | 10.3 GB | 27% | yes |
| lite, browser open | 48K | q4_0 | 23,865 | 54.5 | 5.69 | 11.2 GB peak | 0.01 GB free, 5.2 GB swap | yes |
| max | 128K | q4_0 | 23,878 | 57.4 | 5.79 | 12.1-12.3 GB | 14-19% | yes |
| long | 96K | q4_0 | – | ~56 (est.) | ~5.8 (est.) | ~11.6 GB (est.) | – | yes, not yet measured |
| 64K | 64K | q4_0 | – | – | – | ~11.1 GB (est.) | – | removed (see compaction) |
| 192K | 192K | q4_0 | 3,995 | 63.9 | 5.03 | 13.8 GB | 7% | no |
| 128K, K q8 / V q4 | 128K | q8_0/q4_0 | 3,995 | 32.6 | 6.43 | 13.1 GB | 13% | no |
| 64K f16 | 64K | f16 | 7,498 | ~68 | 5.08 | 13.8 GB | 6-10% | no |
| 64K q8 | 64K | q8_0 | 15,411 | 60.1 | 4.55 | 11.7 GB | – | no |
| LM Studio app | 32K | f16 | 14,966 | 60.7 | 7.89 | 12.9 GB | 9% | no |

Why the rejected configurations lost:

- **64K f16** crosses the wired-memory cliff (13.8 GB), and decode drops to ~5 tok/s.
- **64K q8** fits (11.7 GB), but dequantizing q8 at long context costs ~40% decode speed.
- **192K q4** reaches 13.8 GB wired with 7% free: slow and fragile.
- **128K K q8 / V q4** keys are more accurate, but prefill halves and memory still reaches 13.1 GB.
- **LM Studio app**: Electron overhead, and JIT reloads can request the model's full 262K context and run out of memory.

KV cache per token: **64 KiB at f16, 32 KiB at q8, 16 KiB at q4**. Only 16 of
the 64 layers use full attention. The linear-attention layers keep a fixed-size
state, which is why the cache is this small. Weights are 7.1 GiB.

`llama-server` memory-maps the GGUF, so wired memory looks small right after a
load. GPU buffers are wired on the first request, so measure after sending one.
`bonsai bench` does that.

### Choosing profiles

The four profiles sit on the useful frontier:

- f16 KV is the fastest at long context. q4_0 KV saves memory but decodes ~25%
  slower past 20K tokens. q8_0 is slower than both, so it is not offered.
- 48K is the smallest window that works with Kilo: its prompt plus tool
  definitions take ~15K tokens, and the output reserve takes 4-8K.
- Above ~13.3 GB wired the machine slows down sharply, so `fast` is the most
  aggressive setting. Everything else stays at or below ~12.3 GB.

Open questions that `bonsai bench long max` would answer: the real wired memory
of `long`, and whether `max` still decodes at ~5.8 tok/s beyond 60K tokens.

## Memory, swap and the crash

macOS has no pagefile. It has compressed memory and swap files, and both only
apply to ordinary CPU memory such as browser tabs and app heaps. The model
weights, KV cache and compute buffers are Metal-wired and can never be swapped
out. Going past the wired limit does not degrade gracefully: it stalls the
machine and can panic it. This happened once while a reload was requested
while a previous instance was still resident.

Practical rules:

- Never run the LM Studio app with the model loaded and bonsai-mac at the same time.
  Some `lms` CLI commands start the LM Studio service in the background.
- Leave ~2 GB free at idle. Use `lite` when a browser is open.
- Swap and compressor usage persist across model reloads. Reboot for a clean
  baseline before you judge a profile.
- macOS keeps "Pages free" near zero by design. `bonsai status` reports
  available memory (free + inactive + purgeable) and the kernel's pressure level.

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

bonsai-mac uses 1,024 for the 48K profiles and 2,048 for `long`/`max`. To remove the
cap for a profile, set `"reasoning_budget": 0` in `~/.config/bonsai/config.json`.

The model's chat template accepts `low`, `medium` and `xhigh` effort, but Kilo
sends `high`. The bundled `chat_template.jinja` maps `high` to `xhigh`; the stock
template returns HTTP 400 instead.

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

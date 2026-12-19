# Changelog

## Unreleased

- New suite `16g-repeats`: second samples for the showdown cells where one
  run decides the most, in order of how much they tell, so a pass can stop
  anywhere. Its lines name each model's profile (`-p qwen4:fast`), so one
  pass runs both models.
- A task whose checkpoint names another unfinished task as its next step
  ("T4b: fix the tests") waits for it: the loop runs that task first, then
  goes back. In the json-patch run of 2026-12-18 the re-plan kept T4 (verify
  `make test`) and moved the fix for its 21 broken test assertions to T4b;
  the next two sessions on T4 would not do T4b's work, could not mark T4
  done, changed nothing, and the run stopped after 6 h with 4 of 12 tasks
  done. The re-plan prompt now also asks for the parts of a split in an
  order where each part's verify can pass without the parts after it.
- A tool call that runs over 10 minutes ends the session (Pi), and the next
  session on the task is told which command hung and to give such commands a
  timeout. Pi's bash has no timeout of its own: on 2026-12-17 a recursive CTE
  whose next month came out as `2024--01` never ended, and the session sat
  idle for 8 minutes until Ctrl-C, with the run's limit at 480. bonsai asks Pi
  to abort the call, which kills its process tree, and stops Pi 5 seconds
  later if it hasn't. `tool_minutes` in config.json sets the limit (0 = off);
  a single-session eval run stops there. The status line names a tool call
  that has run over a minute, and session logs record each call's start
  (`tool_start`).
- Sessions on a MacBook show a `power` line: the whole Mac's peak and average
  draw and the energy used, in Wh, from the battery controller's one-minute
  averages, read every 15 seconds without sudo. Run totals, eval reports and `run.json` (`peak_power_w`,
  `avg_power_w`, `energy_wh`) have them too, and `logs/memory-NN.jsonl` keeps
  `power_w` with each reading.
- A new suite pass gives lines without `--harness` today's harness (Pi
  first), as intended. It gave them Kilo: `eval run` looked the pass up by
  its id before its record was written, and a pass with no record counts as
  one from before Pi. Every pass file so far says `"harness": "kilo"`; the
  showdown's lines all name `--harness pi`, so its runs ran on Pi as recorded
  in their run.json.
- The check for hidden-check access no longer flags a run's own working copy
  named by a relative path, or by the id it had before
  `tools/migrate_names.py` renamed it: Node's "Did you mean to import
  ../../s/bonsai/evals/runs/<this run>/repo/validate.js?" flagged a
  signup-a11y run of the showdown.
- **Model and profile are named apart everywhere.** Run ids name both
  (`…-single-pi-bonsai-fast`, `…-single-pi-qwen4-fast`), as do benchmark
  files and the ids of a suite's passes (`…-m1pro-16g-bonsai`). run.json
  records `"model": "qwen4"`, `"model_name": "Qwen4 35B-A3B"`, `"quant":
  "UD-IQ2_XXS"` and `"profile": "fast"` (it was `"model":
  "bonsai/bonsai-qwen4-fast"`, `"profile": "qwen4-fast"`, and the file only
  when it wasn't the model's own); `iterations.jsonl` records model and
  profile. The banners of `bonsai task` and `eval run` show "model: Qwen4
  35B-A3B · UD-IQ2_XXS" and the profile on its own line, report.md says
  "model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast`", and every
  table of runs or benchmarks shows "qwen4 UD-IQ2_XXS · fast", so runs on
  Q2_0 and PTQ1_0 no longer share a row. Runs and passes from before read as
  before (a Bonsai run that recorded no file ran on Q2_0 with Homebrew's
  llama.cpp, on PTQ1_0 with PrismML's); `tools/migrate_names.py` renames
  them and fills in the new fields.
- Two experiment switches for a profile, neither a default: `"spec":
  "draft-mtp"` on a Qwen4 profile drafts with Qwen4's own MTP head on
  Homebrew's llama.cpp (build 13005 or later; bonsai names an older build),
  and `"attn_rot": false` turns off llama.cpp's rotation of a quantized KV
  cache. On a 16 GB M1 Pro, MTP made Qwen4 slower (the easy problem at 15.1
  against 19.1 tok/s), and rotation costs Bonsai nothing and Qwen4's q4_0
  cache 12-16% (`16g-showdown-candidates`, retired after its one pass).
- **`-m qwen4`** runs one command on a model other than the chosen one:
  `bonsai code -m qwen4`, `bonsai task -m qwen4`, and `bonsai eval run
  16g-defaults -m qwen4`, which starts or continues that suite's Qwen4 pass
  (suites accept no other option). `-m` still takes a cloud model, whose id
  names its provider (`anthropic/…`). In a suite's lines a model's profile
  is `-p qwen4:fast`.
- **`fast` is 48K again**, at f16 with a GPU batch of 256 (11.7 GB, 14.6 →
  10.2 tok/s at 43K): at 64K the medium problem took 4h15m against 1h42m at
  48K, with sessions to 59.6K, twice the output and memory at "warn". `lite`
  keeps 48K and saves ~2 GB on a q4_0 cache (~9.6 GB, 13.0 → 7.0 tok/s at
  30K; to be benchmarked), as `qwen4-lite` does with experts on the CPU. `qwen4-long` (96K, 10.9 GB, 15.7 →
  14.9 tok/s) is measured and no longer experimental; `qwen4-max` (192K, 11.2
  GB, 12.3 → 11.0 tok/s) is measured and stays experimental, like `max`.
- The parson hidden tests print their failures before a crash, and say when
  the tests crashed (a double free used to show only as exit 133).
- **Models and profiles are separate.** bonsai runs one of two models, each
  with four profiles: `lite`, `fast`, `long` and `max`. `bonsai model` lists
  them and `bonsai model qwen4` switches, after which `-p fast` means Qwen4's
  fast; `-p qwen4:fast` picks another model's profile once, `BONSAI_MODEL`
  for one shell, and `bonsai setup --model qwen4` downloads and switches.
- **Bonsai runs on PrismML's PTQ1_0** (6.0 GB) and PrismML's llama.cpp, which
  setup downloads; Homebrew's llama.cpp is needed only for Qwen4. PTQ1_0
  decodes 7% slower than PQ2_0 but wires 1.2 GB less, and 50-60% faster than
  Q2_0 on Homebrew's build. New profiles: `lite` 48K f16 (GPU batch 256,
  ~11.0 GB), `fast` 64K f16 (12.0 GB), `long` 128K q4_0 (10.7 GB), `max`
  192K q4_0 (experimental). `fast64` is gone. Qwen4's: `qwen4-lite`,
  `qwen4-fast` (was `qwen4`), `qwen4-long` (now 96K q4_0) and `qwen4-max`.
- `bonsai setup --weights` and the `weights` setting are gone; `--download`
  still fetches another file for profiles and suites that name it.
- Suites: `-p lite` … `-p max` lines follow the chosen model, and each model
  gets passes of its own (ids end in `-qwen4`), so the main suites run on
  either. `16g-prismml`, `16g-new-models` and `16g-qwen4` are retired, and
  `16g-profile-benchmarks` measures the four new windows.
- `16g-profile-design`, second day: benchmarks of the cells still estimated
  (lite at 48K f16 with a GPU batch of 256, Qwen4's long and max on q4_0),
  then the medium problem at 48K and at 64K on PTQ1_0 (does the later
  context nudge cost?), on `qwen4-lite`, and the hard one at 64K. Qwen4's
  hard run on 8 CPU layers is dropped: it decoded slower than on 10.
- New suite `16g-profile-design`: the lite, fast, long and max cells for
  Bonsai on PQ2_0 and PTQ1_0 and for Qwen4, benchmarked before they become
  built-in profiles, then the medium problem on PQ2_0 (the default
  candidate), Qwen4's hard problem on 8 CPU layers and its medium one on
  `qwen4-lite`, and PTQ1_0 at 64K on a q4_0 cache. `16g-prismml` drops its
  n-gram task run (the bench decoded slower than no drafts) and hands its
  64K PTQ1_0 bench to the new suite. `16g-harness` is gone; it never ran.
- No more LM Studio or Hugging Face cache lookups. Models live in one
  folder, `~/.local/share/bonsai/models` unless `bonsai setup --model-dir
  <folder>` picks another; that choice is now remembered (`model_dir` in
  config.json, `BONSAI_MODEL_DIR` for one shell). The old `model` path
  setting and `BONSAI_MODEL` are gone: a model that lived elsewhere is
  downloaded again unless you move it into the folder or point `--model-dir`
  at it. Before a download, setup names LM Studio's and Hugging Face's
  model folders if you have them. LM Studio's bundled llama-server isn't
  used either; Homebrew's is.
- `bonsai eval run` with several names keeps the Mac awake for the whole
  queue. Each suite released its own caffeinate when it ended, and a Mac idle
  for hours went to sleep in the seconds before the next suite took one: on
  2026-12-15 16g-prismml then ran only in the Mac's short maintenance wakes,
  from 02:48 until someone woke it at about 9:00. That pass's `fast`
  benchmark (prefill 3 tok/s) is deleted, so the pass measures it again.
- A benchmark prompt the Mac slept through is an error ("the Mac slept …; its
  speeds are not valid"): llama-server's timings include the sleep.
- `bonsai eval run` takes several suites or problems and runs them one after
  another: `bonsai eval run 16g-new-models 16g-hard -y`. It checks every name
  first and asks once (or not, with `-y`), so the queue doesn't wait at a
  question overnight. Ctrl-C stops the rest; a failed one doesn't. Problem
  options (`-p`, `--mode` …) go to every problem, and are refused when a suite
  is among the names, as for one suite.
- Ornith-1.5 35B-A3B is dropped: its model pin, the `ornith`, `ornith-lite` and
  `ornith-long` profiles and the `16g-ornith` suite (which had no runs). At
  IQ2_XXS, the only file that fits, it decoded three times as fast as Bonsai
  but spent 7 sessions on the medium problem's first task without finishing it
  (docs/measurements.md, "Ornith 35B-A3B (dropped)"), and its run and
  benchmark are deleted. `16g-new-models` keeps Qwen4 and PTQ1_0.
- A task that doesn't get done stops the run, however its sessions end. Three
  sessions on one task get it the re-plan session (as two context-full ones in
  a row already did), and two more without it done stop the run (exit 2).
  Before, only context-full sessions in a row counted, and edits kept the stall
  check quiet: Ornith's json-pointer run spent 7 sessions
  and 2.5 hours on T1 until it was interrupted, because two sessions ended by
  themselves in between.
- llama-server's build is read from Homebrew's newer version line too
  (`version: 1.1.1 (build 12977, …)`). bonsai took it for a build of
  unknown number, so runs recorded no build and Qwen4's minimum went unchecked.

## 0.6.0 (2026-12-14)

0.5.1 was never tagged; runs made while it was developed record `bonsai 0.5.1`.

The December passes of `local-16g`, `next-16g` and `hard-16g` analysed
(`evals/passes/dev/*/2026-12-0*/analysis.md`): `fast` stays the task default with
Pi, `lite` works as a task profile, a 1K reasoning budget and low effort save
nothing, and `fast64` stays experimental (it crashed the Mac on the hard
problem, most likely together with a moving wallpaper's video buffers).
Around them: profiles you make with `bonsai profile add`, suites with clear
names and one to start with (`16g-defaults`), `bonsai eval list <problem|suite>` and a page
of every run (written by `bonsai eval report`), a README with tips for 16 GB and
how to contribute results from other Macs, and a smaller command line: 13
commands instead of 16, plainer option names, shorter output.

Then the `16g-breadth` and `16g-all` passes (`evals/passes/dev/16g-*/`): the four
new problems work on macOS, `fast` holds, and every session that filled its
context was an implementation task checking its untested code with throwaway
programs, so an implementation task now adds a first test of its code. The
nudge was mostly not followed; what it did was make the server drop the
session's older reasoning. `evals/capabilities.md` sums up what the model can
and can't do.

A check round of six runs before the tag (`evals/passes/dev/check-0.6.0/`)
found a bug in the stall stop (under The task loop); the other changes held.

### Upgrading

- Suites were renamed and regrouped, one question each: `local-16g` is now
  `16g-defaults`, `hard-16g` is `16g-hard`, the cloud suites start with
  `cloud-`, and `breadth-16g`'s lines are in `16g-variety`,
  `16g-single-session` and `16g-vague-prompt`. The old files with runs are in
  `evals/suites/legacy/`, where `bonsai eval list` and `report` find them and
  an unfinished pass can be finished (`bonsai eval run hard-16g` continues its
  open pass); new passes start with the new names. A suite you copied from `local-16g` keeps
  working under its own name.
- Reinstall from the clone after pulling (`uv tool install --editable .
  --force`): bonsai warns when the checkout differs from the code it runs.
- Options renamed to say what they do: `--effort` for `--variant` (`code`,
  `task`, `eval run` and suite lines), `task --new` for `--restart` (like
  `eval run --new`), `--max-sessions` for `--max-iter`, and `start --pin` for
  `--only` (`status` says "pinned to"). `bonsai code` takes the project only
  as `bonsai code [dir]`. The old names are gone, so scripts that use them
  need the new ones.
- `bonsai profile` alone lists the profiles; `bonsai profiles` is gone.
- `bonsai eval report` without a run reports every finished run that has none
  (what `--all` did; `--force` rewrites them all).
- A task run deletes the harness's copies of its sessions (Pi's files in
  `.bonsai/harness/pi/`, Kilo's session list) when it ends, but the newest;
  bonsai's logs keep every event. So `bonsai clean` and `task --keep-failed`
  are gone. Sessions older runs left in Kilo stay until you delete them there.
- Dropped: `bonsai autostart` (`code`, `task` and `eval` start the server
  when they need it, and at login it loaded no model), `task --no-daemon` and
  `status -v`. A login item from `bonsai autostart on` removes itself at the
  next login.
- `bonsai --help` groups 13 commands as Work, Evaluate, Model and More, and
  ends with examples of `code`, `task` and `eval run`. `steer` confirms in one
  line, long hints wrap to the terminal, and `bonsai profile` wraps a
  profile's "use" text (64 characters at most) once instead of cutting it off.
- Every line bonsai prints fits the terminal (60 to 120 columns): one function,
  `ui.wrap`, wraps all of it, breaks between " · " items first and goes on
  under the text after a `!`, `✓`, bar or label. Before, each view wrapped in
  its own way, and warnings, failures and session summaries didn't wrap at all
  (T0's note on a short plan ran past the edge). A path or command longer than
  a line stays whole. Below 63 columns `--help` puts each description under its
  command. Tests render the main views at 60 and 80 columns.

### Security

- Pi's sandbox no longer reads bonsai's state folder, which holds every
  project's `bonsai code` sessions and steering inboxes, or
  `~/.config/git/credentials`, where git's store helper keeps tokens: of
  `~/.config/git` only `config`, `ignore` and `attributes`.
- bonsai's state and log folders are readable only by you (every command
  checks): they hold `bonsai code` sessions and the server's log, and other
  accounts on a Mac can enter your home folder by default.
- The macOS sandboxes (Pi and eval checks) also close the keychain services.
  A login-keychain item was already out of reach, its file being in the
  hidden home folder; this is a second layer.
- A session summary in a log (`.bonsai/logs/`, which the agent can write) is
  printed without escape sequences in its labels too, now that `bonsai watch`
  shows it in the normal view.

### Profiles

- `fast` stays the task default with Pi. `lite` is now the suggestion for a
  task while you use the Mac with Pi (3.3 h on the reference job at 11 GB, in
  the hint for 13 GB profiles, `bonsai profile` and the guide); `long` is for
  tasks that outgrow 48K and stays Kilo's default.
- `fast64` stays experimental, now described as at the memory cliff: 13.5 GB
  wired in its first task run, slower than `fast`, and it crashed a 16 GB Mac
  on the hard problem.
- `bonsai profile add <name> [--from <profile>]` makes a profile of your own
  without editing `config.json`: it asks for each value in turn (window, KV
  cache type, output limit, reasoning budget, wired memory, GPU batch,
  experimental, when to use it), with the current value in brackets (`[48K]`)
  so Enter keeps it, and asks again when an answer doesn't fit (a window in
  whole K from 8K to 256K, an output limit under half the window, a budget under
  the output limit). `bonsai profile edit <name>` changes one; for a built-in
  profile only the changed values are stored, and `bonsai profile reset <name>`
  undoes them. `bonsai profile remove <name>` removes one of yours; built-in
  profiles and the one config.json names as a default can't be removed. Other
  keys in `config.json` stay as they were.
  The note above the KV cache question says what the measurements say: q4_0
  needs a quarter of f16's memory for the cache, not of the whole profile, and
  decodes slower as the context fills (4.5 against 7.1 tok/s at 43K); no run
  so far showed a difference in quality, and q8_0 is slower than both.
- PrismML's llama.cpp and the other packings of the same weights: PTQ1_0
  (6.0 GB, 1.7 GB less than Q2_0) and PQ2_0 (7.3 GB), each also with the MTP
  draft head. `bonsai setup --weights bonsai-ptq1` puts every profile on one
  (`--weights bonsai` goes back), `--download <file>` only fetches it; either
  downloads PrismML's pinned release (prism-b12368-cefef7c, checked against its
  SHA-256) into `~/.local/share/bonsai/runtimes/`. A profile can name its own
  file (`"model"`) and runtime (`"runtime": "prismml"`), and one model server
  holds profiles on both builds. None is a default: on an M1 Pro only the memory
  saving is certain (docs/measurements.md).
- Speculative decoding as a profile key: `"spec": "ngram-mod"` (drafts from text
  already in the context, any build) or `"draft-mtp"` (the model's own head,
  an `-mtp` file on PrismML's build, 1-token drafts as PrismML measured best on
  Metal). Off by default until measured here. The `16g-prismml` suite measures
  both and the packings; `bonsai bench` and bench lines show how many drafted
  tokens were kept, and runs and benches record the file, the drafts and which
  llama-server ran them.
- A second model to compare with Bonsai: Ornith-1.5 35B-A3B, a mixture of
  experts at IQ2_XXS (10.3 GB, pinned like Bonsai's files).
  `bonsai setup --download ornith` downloads it; `setup` alone names it and
  leaves it out. Its profiles `ornith` (48K f16, for tasks), `ornith-lite` (room
  for a browser) and `ornith-long` (96K, for Kilo) keep the experts of 4, 14 and
  8 layers on the CPU (`cpu_moe`, llama-server's `--n-cpu-moe`), so that they
  wire an estimated 12.7, 10.7 and 12.8 GB. They are experimental until
  measured (docs/measurements.md, "Ornith 35B-A3B"). Neither model shows in
  Kilo until downloaded. They run on Homebrew's
  llama.cpp with the GGUF's own chat template. `bonsai profile add --from ornith`
  asks how many layers' experts go to the CPU and keeps the model and its
  sampling.
- And Qwen4-35B-A3B (UD-IQ2_XXS), the newer one: two files, the model (11.9
  GB) and its 20B n-gram table (11.5 GB), which llama.cpp keeps on the SSD and
  reads as needed. `bonsai setup --download qwen4` fetches both and checks
  each against its pin. Profiles `qwen4`, `qwen4-lite` and `qwen4-long` keep
  the experts of 10, 18 and 14 layers on the CPU (an estimated 12.7, 10.9 and
  12.7 GB wired). It needs llama.cpp b12969 or later, and bonsai says so before
  starting an older one; the server's default effort is `high` for it, a level
  its template knows (docs/measurements.md, "Qwen4 35B-A3B").
- `bonsai bench` warns when memory was read back from disk during a request:
  experts kept on the CPU are a mapped file that macOS may evict. Bench
  samples record it (`paged_in_gb`).

### Docs

- `docs/measurements.md` starts with every default and why: harness, profile,
  window, KV type, reasoning budget, output limit, effort, ubatch, sampling,
  host caches, task size, when a session ends, the memory guard and the time
  limits, each with what the other values cost.
- The README's "Tips and tricks" gather what the December runs taught about a
  27B model on 16 GB: reboot before long runs (swap and compressed memory carry
  over), close the browser for f16 profiles or use `lite`, keep the desktop
  still or the terminal fullscreen (the moving wallpaper's video buffers; a
  fullscreen terminal ran much faster under that memory pressure), `fast64` and
  `max` stay experimental (`fast64` crashed the Mac), `bonsai stop` when the Mac
  gets sluggish between runs, lid open and charger in, no LM Studio app
  alongside, and one run is one sample.
- The README's picture of `bonsai --help` is current again (0.6.0, with
  `profile add|edit|remove`).
- A "Contribute" section in the README: run `16g-defaults`, make profiles
  (`bonsai profile add`) and suites for 24 and 32 GB Macs (or let a coding
  agent write them), then `bonsai eval report`, `analyze` and `share` for a
  pull request; it links the runs summary. New problems, harness support,
  fixes and reports are welcome too.

- `AGENTS.md` (and `CLAUDE.md`, which points to it): the checks every commit
  passes, why the task setup changes only with evidence, and how to write docs
  and analyses: concise but not superficial, claims from the raw logs, one run
  is one sample.
- The guide and measurements explain what a steering message costs: the server
  reads the whole session again (see "The task loop").

### The worker prompt

- It names the folder for throwaway files: the session's private temp folder
  (Pi; `$TMPDIR` with Kilo). The sandbox refuses `/tmp`, and the agent tried it
  41 times in 33 of 121 Pi sessions, each time after generating the whole file,
  then wrote the file again into the project, where three runs committed it.
- One line on macOS: `sed -i` needs `''` (13 `sed` errors in the same sessions).
- A task's verify command runs what the task changed, and a task that
  implements code adds a first test of it to the project's suite (a smoke test
  is enough); later test tasks complete the tests. A line asks for tests
  instead of throwaway programs. In 16g-all, all five context-full sessions
  were implementation tasks whose verify (`make`) didn't run the new function:
  they wrote throwaway C programs and debugged those until the window was full
  (18-45% of all output in the parson runs), and later tasks wrote the same
  checks again as tests. orderdesk's plan paired each module with its tests
  and had neither. The example plan follows the rule, the plan's policy says
  it, and the rest of the prompt says the same in fewer words.
- `bonsai code` and single eval sessions with Pi get a few lines of their own:
  the window size, check a file's size before reading it and read large files
  in parts, the scratch folder, `sed -i ''`. A single sqlite-reports session
  read a 60 KB data file whole and had no room left to work.

### The task loop

- Kilo runs on any profile but `long` no longer reload the model over and
  over. The Kilo agent file named the Kilo task default (`long`) as its model
  while bonsai started sessions with `--model`; Kilo used both, and llama-swap
  swapped models and processed the 15-18K prompt again at each switch
  (2026-12-09-1647: 22 minutes, one step). The agent file has no model now, and
  every Kilo run rewrites bonsai's agent files when this version's differ, so
  prompt changes reach Kilo without `bonsai setup`.
- With Pi, a session past 80% of its context limit gets one steering message
  from bonsai (`↪ bonsai:`): if the task is finished and its verify command
  passes, mark it done, otherwise checkpoint the exact next step. The agent
  can't see its context; in the December runs none of the ten sessions that
  filled it had checkpointed in their last 13-35K tokens. `iterations.jsonl`
  records `nudged` per session. In 16g-all the agent mostly finished its
  current check first, and in at least 4 sessions that check found a real bug
  `make` couldn't see, so the message no longer adds "the tasks after it test
  the rest". Like any steering message it makes the server drop the session's
  older reasoning and read it again: 6-7 minutes, about 8K tokens freed, which
  let 5 tasks finish (docs/measurements.md, "Steering re-reads the session").
  Known limitation: the agent has never checkpointed after it (0 of 9 nudged
  sessions that went on to fill their context); it is kept for the room it
  frees, and the next session resumes from the committed work.
- A task session's status line shows its context against where bonsai ends it
  (`ctx 36.5K/43.0K`), not the window, so the nudge comes at 80% there too.

- A task that fills its context twice in a row gets a session that only
  re-plans it: run its verify command, mark it done if that passes and add what
  is left as new tasks, otherwise split it. The run stops (exit 2, was 1) only
  if the task fills the context twice more after that. Before, the third
  context-full session stopped the run as failed; in the December runs both
  tasks that got there had passed their check or found the bug, and hard-16g's
  `fast` run "failed" with all 124 hidden tests passing. Known limitation: the
  agent doesn't keep to it. Of 2 re-plan sessions, one marked its task done
  after 50 minutes of checks (the run went on instead of stopping), the other
  debugged until its context was full and changed nothing.
- The stall stop ("no progress in the plan, journal or files for two
  sessions") counts the commit too. With `--commit`, which every eval run
  uses, bonsai commits each session's work before it checks, so a session that
  only changed code looked like no progress: the 0.6.0 check run of json-patch
  (2026-12-13-2327) stopped after the re-plan session 07, which changed
  nothing, although session 06 had committed 215 changed lines.

- A memory watchdog: when the kernel reports critical pressure, or wired
  memory comes within 1 GB of the physical memory, for two readings in a row
  (30 s), the session ends, the model server stops for a minute, and the next
  session resumes the task from its checkpoint; after three pauses the run
  stops. A single eval session is stopped the same way. Nothing in the
  finished December runs would have triggered it except one T0 that started
  next to 3.9 GB of video buffers (15.1 GB wired).
- Before a task or eval run, bonsai warns when macOS's moving wallpaper or
  screen saver holds 0.5 GB or more for decoding video (`VTDecoderXPCService`,
  `WallpaperAerialsExtension`): both runs that went past 14 GB wired started
  next to 3.7-3.9 GB of it. The hint for profiles that wire 13 GB or more now
  shows in eval runs too, and suggests `-p lite` with Pi (`-p long` with Kilo).
- A faint rule (`┄┄┄`) starts each model step in `bonsai task`, `bonsai watch`
  and the transcript `eval analyze` reads, so a step's thinking and text read
  together with the tool calls they lead to. The order was already right; the
  thinking under a tool line belongs to the next step and starts by commenting
  on that tool's result, which read like text after its tool call.
- `bonsai watch` and `bonsai watch --verbose` show each element the same way;
  `--verbose` only adds (every thought line, whole commands, tool output and
  diffs, heartbeat lines, raw harness lines). Both now show the session summary
  between sessions, wrap errors and the compaction note, give a failed tool its
  reason on the tool line and a tool that took 1 s or more its time. Live view,
  replay and follow share one renderer (`events.View`), and the replay no
  longer skips lines written while it read the log.

### Evals

- A single eval session that ends at a full context or low memory no longer
  says "the next session resumes from the checkpoint": there is none. A run's
  summary lists its changed files on one line when they fit, otherwise one per
  line.
- `16g-ornith` and `16g-qwen4`: is a 2-bit MoE as reliable as Bonsai, and
  how much faster? Benchmarks of each model's profiles, then `16g-defaults`'
  runs and the hard problem on it. A run records its model file (`weights`) and `cpu_moe` in run.json.
- `16g-new-models`: a first look at Ornith, Qwen4 and PTQ1_0 on PrismML's
  build in one night. A quick benchmark and the medium problem on each, copied
  from their full suites, so the runs compare with those.
- `runs/dev/`, `passes/dev/` and `benches/dev/` hold results from
  development. Commands find their runs by id when no other run matches,
  `bonsai eval report` writes them a page of their own (`runs/dev/README.md`),
  and no pass counts them. `bonsai eval clean` leaves them alone.
- A run replaces your user and computer names with `<user>` and `<computer>`
  in all its files when it ends, for every harness and mode, like the home
  folder before. `ls -l` output in agent logs carried the user name, and only
  `bonsai eval share` replaced it.
- `bonsai eval run … --mode single --no-compact` ends the session at a full
  context instead of compacting (status `stopped`). `16g-defaults`' single
  session uses it with a 4-hour limit instead of 60 minutes: in its December
  pass the session finished the work at 59 minutes, then compacted and hit the
  limit during the summary, so it read `timeout` with every check passing.
- The parson problems' `make test` check now needs "Tests failed: 0": parson's
  `./test` exits 0 even when tests fail, so the check passed with 8 failing
  tests in next-16g's low-effort run. Check summaries show a failure count
  before a pass count.
- `parson-json-pointer`'s prompt says that set returns 1 on success. It only
  listed the failures, which return 0, and parson's own `JSON_Status` uses 0
  for success: next-16g's `fast64` run chose 0 and lost 4 hidden tests to that
  alone. Runs that returned 1 are unaffected.
- `bonsai eval analyze` asks for less one-run advice: each proposed change
  with its evidence, how sure the model is, what it could break, and whether it
  is general or specific to the problem (the December analyses offered C89 tips
  and pushed the reasoning budget and task size both ways). It asks what
  filled each context-full session and whether its verify had passed, and the
  bundle gets "Session facts" counted from the logs: checkpoints, refused tool
  calls, files outside the allowed ones, budget cut-offs.
- A run the task loop stopped is `stopped`, not `failed`, with the loop's
  reason in `run.json` (`stop_reason`) and `report.md`. Pass reports show how a
  run ended next to its checks (`run stopped; pass`). The two runs that the
  old rule stopped (hard-16g `fast`, next-16g low effort) are relabelled.
- Analyses of the `local-16g`, `next-16g` and `hard-16g` passes, with their
  `report.md`.
- A new problem that is not parson and not C: `orderdesk-refactor`. The
  agent restructures a procedural Python module into a package of six modules
  with one job each, keeps the old functions as a thin layer over it and adds
  orders saved to a JSON file. 71 hidden tests check behaviour through the
  interfaces the prompt names (with a pricing rule and a repository written in
  the tests) and the structure from the source: one-way imports, files only in
  storage, an injected clock, no logic left in the old module. Each test
  imports what it needs, so half a package scores about half. `16g-hard` runs
  it on `fast` with Pi.
- A problem can ship its source as a plain folder (`"repo": "source"`): bonsai
  commits it with fixed names and dates, so `commit` pins its content and a
  changed file stops the run and names the new commit. Nothing is downloaded.
  `allowed_files` takes glob patterns (`shop/*.py`, `tests/test_*.py`).
- Four problems of other kinds, easy to medium, each with its source in the
  problem folder and partial scores, in a new suite, `16g-breadth` (each on
  `fast` as a task and as one session):
  - `sqlite-reports`: twelve SQL reports and a migration for a bike rental's
    SQLite database, compared row by row on the given data and on a second
    dataset the agent never sees (32 checks).
  - `signup-a11y`: a static signup page made accessible and its validation
    written in JavaScript; the markup and styles checked in Python (contrast
    computed), validate.js by Node tests (35 checks).
  - `semver-tests`: the test suite of an untested module (semantic versions
    and npm ranges), scored by how many of 49 hidden one-place bugs it
    catches (50 checks).
  - `sales-report`: a messy sales export cleaned and analysed, delivered as
    answers.json and a report whose figures must be the true ones (25
    checks).
  - `ledger-import-vague`: a vague prompt ("sort out the import" of a small
    expense book, two failing exports as samples, no options). 20 checks of
    what a user would expect without being told: the samples and unseen
    formats, safe failure, no duplicates on a second import, tests and the
    README. Scored by group; where two answers are reasonable, both pass.
- Suites have clearer names, one question each, and one to start with. The
  16 GB ones start with `16g-` (bigger Macs get `24g-…`, `32g-…`), the cloud
  ones with `cloud-`. A run line is in one suite only (`16g-harness` repeats
  one to compare within a pass), and no suite repeats a line: one run is one
  sample, and another pass is the repeat. A clean pass of
  every 16 GB suite takes about 50 h instead of about 110.
  - `16g-defaults`, listed first and marked: one night of the defaults, the
    numbers to share (was `local-16g`, same lines).
  - `16g-profile-benchmarks`: every built-in profile benchmarked (from
    `debug-16g`).
  - `16g-variety`: does the task loop work on more than a C function?
    sqlite-reports, signup-a11y, semver-tests and sales-report.
  - `16g-single-session`: how far one session gets on the same jobs and the
    easy parson problem, on the same profile as the loop.
  - `16g-vague-prompt`: ledger-import-vague in the loop.
  - `16g-hard` (was `hard-16g`): parson-json-patch and orderdesk-refactor on
    `fast`; `long` and `fast64`, which crashed the Mac, are commands in a
    comment.
  - `16g-harness`: Kilo against Pi, parson-array-find in one session on `long`
    and parson-json-pointer in the loop on `fast`, with `--harness` on every
    line so a new pass doesn't run Kilo's lines on Pi.

  `debug-16g`, `harness-16g` and `next-16g` answered their questions and are
  retired, and so are `16g-all` and `16g-breadth`, whose lines the suites above
  took over. The cloud suites' descriptions say they run the three parson
  problems in one session each.
- Retired suites: runs and passes record their suite's name, so a suite with
  runs moves to `evals/suites/legacy/` instead of being renamed or deleted.
  `bonsai eval list`, `report` and tab completion still find it, and an
  unfinished pass can be finished (`hard-16g`'s open pass), but no new pass
  starts; the error quotes the file's first line, which says what replaced
  it. `bonsai eval list` names the retired suites in one line. The old `local`
  suite, deleted in 0.5.0 while seven runs still named it, is back there too.
  A test checks that every suite a run or benchmark names has a file.
- `bonsai eval list <problem|suite>` shows what a problem or suite is, read
  from its own files. A problem: its difficulty and description, source and
  commit, checks (with the test count from a run's summary), the files it may
  change, the reference patch, the suites that use it, the start of its prompt
  and its results per machine and setup (runs, how many passed every check,
  median time). A suite: its description, its lines grouped under the comment
  above them with their state in the latest pass (effort and no compaction in
  the line, the time limit of each line still to run), the profiles and prices
  it defines, benchmark time and the sum of its time limits, where its passes
  are written up, and every pass. `bonsai eval list` alone cuts the problems'
  descriptions at the terminal's edge. (A separate `bonsai eval info`, which
  repeated most of a suite's listing, is gone again before the release.)
- Every `bonsai eval report` rewrites `evals/runs/README.md`, every run and benchmark
  in one page without a model: a section per machine, the M1 Pro 16 GB first,
  with the agent runs grouped by problem, mode and setup (runs, how many passed
  every check, median hidden tests, time, sessions, speed, peak wired memory,
  unfinished runs) and the benchmarks by profile and prompt size; then every
  run in one table, newest first, linked to its report. A README, so GitHub
  shows it under the runs' file list; no date in it, so it changes only with
  the results. `bonsai eval share`
  leaves it out (every pull request would change it).
- The runs stay in the repository: 49 runs are 6 of the 7.5 MiB a clone
  downloads and 37 MiB checked out, so they can grow to hundreds before that
  matters (evals/README.md, "The size of the runs folder", has the numbers and
  the plan beyond). What fills a runs folder on disk is the working copies, so
  `bonsai eval clean --repos` deletes `repo/` of finished runs, keeping
  everything git has, and `bonsai eval clean` says how much they take. The
  README shows a sparse checkout without other people's logs (6 instead of
  37 MiB). `.gitattributes` marks logs, benchmarks and analysis bundles as
  generated, so GitHub collapses them in pull requests.
- `evals/capabilities.md`: what Bonsai 2.5 can and can't do with bonsai-mac,
  from the eight problems' runs; the README has a short version.
- Pi single runs' logs were never scrubbed (bonsai took Pi's `.bonsai/harness/`
  folder in the working copy for a task run), so the home path stayed in them,
  and every absolute path into the run's own working copy,
  `evals/runs/<run>/repo`, counted as possible access to hidden checks: 7, 38
  and 12 in 16g-breadth's single runs, none real. Logs are always scrubbed now,
  the integrity scan reads the run's own working copy as `<repo>`, a check's
  summary comes from its scrubbed output, and the six affected runs were
  rewritten.
- Problems no longer name a profile: a run takes `bonsai task`'s default for
  its harness (`fast` with Pi, `long` with Kilo). Suites name theirs, so their
  runs don't change. orderdesk-refactor's prompt now says that `PricingRule()`
  takes no arguments, which its hidden tests rely on.

## 0.5.0 (2026-12-07)

The `harness-16g` suite chose the defaults: with Pi, `bonsai task` runs on
`fast`, 48K with an f16 cache, which finished the reference job in 3.9 h where
`long` took 5.9 and 8.5 h. Plans are sized to the goal instead of 8-20 tasks,
and `local-16g` is one night of the defaults, to run and share.

### Upgrading

- `bonsai task`'s default profile now depends on the harness: `fast` with Pi,
  `long` with Kilo (whose ~15K prompt leaves too little of 48K). Earlier
  versions of `bonsai setup` wrote `"task_profile": "long"` into
  `~/.config/bonsai/config.json`, which keeps `long` for both: delete that line
  (or set it to `""`) to get the new defaults.
- `fast` wires ~13.3 GB. `bonsai task` says so when it starts; with a browser
  or other big apps open, use `-p long`.
- The `local` suite is gone: `local-16g` replaces it, and `hard-16g` holds the
  hard problem.

### Profiles

- `fast` takes the settings of harness-16g's `fast48b`: an 8K output limit and a
  2K reasoning budget (was 4K and 1K, which cut off 13-25% of steps at 25-40K
  context). `lite` gets the same; it stays the `bonsai code` default. With Kilo
  that leaves `lite` ~24K tokens for the work instead of ~28K.
- `fast64`, new and experimental: f16 at 64K (`-ub 256`), 13.3 GB wired in a
  benchmark, no task run yet.
- `bonsai profiles` marks the task default for the harness in use.

### Planning

- The worker prompt, the T0 message and `PLAN.md`'s policy no longer ask for
  8-20 tasks. Planners read that as a floor: on a one-function problem they
  padded the plan to 8-10 tasks of 5-15 minutes, each paying a session start
  and a fresh read of the plan (1h35m-2h15m against 49 minutes in one session). A
  task should now be worth a session (~10-40 minutes); one function with tests
  is 2-4 tasks, a small API 6-10, and a declaration alone, one or two test cases
  or a build alone are merged into a neighbour.

### Evals

- `local-16g`: benchmarks of `lite` and `fast`, `bonsai code`'s default on the
  easy problem, and `bonsai task`'s default on the easy and the medium one.
  About 6-7 h, at most 10.
- `hard-16g`: the hard problem on `fast` and `fast64`.
- `next-16g`: `lite` as a task profile on Pi, a 1K reasoning budget and low
  effort, on the medium problem.
- harness-16g's final analysis (`evals/passes/harness-16g/…/analysis.md`).

## 0.4.0 (2026-12-07)

bonsai works with Pi or Kilo, and either one alone is enough. It picks Pi when
both are installed: its ~4K-token prompt leaves a 48K window ~40K tokens for the
work (Kilo: ~28K), and in `harness-16g` its runs passed every hidden test
(3 of 3; Kilo's 1 of 2), in about the same time. Overnight runs no longer fill swap, and the eval commands are
simpler.

### Upgrading

- `bonsai eval suite` is gone: `bonsai eval run <suite>` starts or continues a
  pass (`--new`, `--pass`, `--dry-run`), `bonsai eval list <suite>` shows its
  lines and passes, `bonsai eval report <suite>` writes a pass's report. A pass
  through a suite is called a pass everywhere, and `evals/suite-runs/` is now
  `evals/passes/` (run.json keeps naming it `suite_run`).
- `bonsai eval list` shows each suite's latest pass as its progress and, unless it
  is complete, its status; the pass id moved to `eval list <suite>`, so the
  description gets the rest of the line.
- `"harness"` in config.json defaults to `auto`: Pi if installed, else Kilo.
  Set `"harness": "kilo"` to keep Kilo when both are installed.
- A suite line without `--harness` runs on the harness its pass recorded when
  it started; existing passes (and older ones without a record) stay Kilo's,
  so their runs keep counting. New passes take the current default.
- Pi's per-project config moved out of `.bonsai/harness/pi*/` to
  `~/.local/state/bonsai/pi/`. The old folders can be deleted; task sessions
  stay in `.bonsai/harness/pi/sessions`.

### Steering

- `bonsai steer "…"` tells the agent of the running task or eval run
  something without stopping it, from any terminal. Pi sessions now run in
  Pi's RPC mode, so the message reaches the agent after its current tool
  calls and shows as `↪ you:`; one that comes as a session ends goes to the
  next. The inbox is in bonsai's state folder, where the agent can't write.
  With Kilo, type into `bonsai watch --tui`.

### Harnesses

- `bonsai setup` explains what Pi and Kilo each do well and asks which one
  to use, recommending Pi whatever is installed; it installs the choice and
  saves it in config.json. `bonsai setup --harness pi|kilo` skips the
  question.
- One interface for both (`harness.py`): the task loop, eval runs, suites,
  `eval analyze`, `clean`, `watch` and `setup` no longer branch on the name.
  `--harness`, else `BONSAI_HARNESS` or config.json, else the installed one,
  Pi first; a cloud `--model` prefers Kilo, since Pi runs local profiles only.
- Pi installs with npm (`--ignore-scripts`; Node.js 22.19+ from Homebrew first
  if needed); setup configures Kilo only when Kilo is installed, and checks
  Pi's sandbox. Kilo is no longer
  required for anything: suite benchmarks, `eval analyze --model` (through
  your own Pi and its sign-ins) and `clean` work without it.
- `bonsai status` lists the installed harnesses and which one runs;
  `bonsai profiles` shows the room a task has with it.
- A Pi task session ended at Kilo's compaction point (window less the output
  reserve less 2K: 39K of fast48b's 48K). Pi's compaction is off in tasks, so
  it now ends when only one more step fits (42K there), and a request the
  server refuses as too long ends the session as a full context, not a failure.
- `bonsai code` and single eval sessions on Pi compact where Kilo would, not at
  Pi's default 16K before the end (32K of a 48K window).
- `bonsai watch --tui` says it is Kilo's for a Pi run; eval cleanup deletes a
  run's sessions through its own harness.
- Pi's settings folders of projects that no longer exist (finished eval runs'
  clones, deleted folders) go with `bonsai clean --all` and `bonsai eval clean`.
- `bonsai code` takes the project as `-d/--dir` too, like the other commands.
- `Profile.kilo_model` and `Target.kilo_model` are `model_ref`.

### Security (Pi)

- Pi's sandbox allowed the network rule `*:<port>`, which is that port on any
  host, not only the model server: a session could send files to any machine
  listening on it. It is now `localhost:<port>`, and the sandbox refuses
  anything else.
- Pi loads extensions, MCP servers, skills and `SYSTEM.md` from its agent
  directory, which was inside the project: a cloned repository could ship them
  for `bonsai code --harness pi`, and a session could plant them for the next
  one. The directory now lives outside the project and is emptied and rewritten
  before every start, without following links.
- `.git/config` and `.git/hooks` are read-only inside Pi's sandbox; the agent
  can still commit.
- `bonsai code --harness pi` passes the filtered environment, as task runs do,
  instead of your whole shell environment (tokens included).
- Session ids read from the agent-writable logs must look like ids before
  `bonsai clean` uses them in a file pattern.

### Docs

- The README keeps the main features, why bonsai works the way it does and
  how to start, and points to the docs for detail. A new user guide has
  profiles, harnesses, configuration, security in short, troubleshooting and
  uninstalling, and a new page explains how each harness is wired in, how
  steering works, and what other agents (OpenCode 1 and 2, mini-swe-agent,
  Codex CLI) send at a session's start.

### Earlier in 0.4.0

Overnight runs no longer fill swap. Measured on a 16 GB M1 Pro: llama-server
held 7.5 GB of compressed memory and swap reached 6.6 GB; stopping it freed
8.3 GB. The details are in [docs/measurements.md](docs/measurements.md#host-memory-prompt-cache-and-context-checkpoints).

### From the debug-16g suite

- Findings and the reasons behind the defaults:
  `evals/passes/debug-16g/legacy/analysis.md` and
  [docs/measurements.md](docs/measurements.md#what-the-eval-suites-showed-december-2026).
  Next suite: `harness-16g` (Kilo vs Pi, f16 at 48K and 64K, mixed K/V cache
  types, compaction).
- `bonsai eval report <suite>` writes `passes/<suite>/<pass>/report.md`:
  one page per pass, with `analysis.md` beside it for the interpretation.
- Profiles can set `kv_v`, a V cache type different from K.
- The worker prompt asks for tests to run in the task that writes them, and
  for a bug found in a test task to become its own fix task.
- `report.md` shows where the time went (generating, reading prompts, tools),
  generation speed per context band and reasoning-budget cut-offs; sessions the
  runner ended on purpose no longer count as failed.
- Run ids name a harness other than Kilo (`…-multi-pi-long`).
- The analysis bundle for `bonsai eval analyze` includes where the time went
  and explains planned session ends.

### Security

- The model process behind llama-swap requires the API key too
  (`--api-key-file`). Its own port (10001 and up) answered every request
  without one and allowed every origin, so other users and web pages could
  bypass llama-swap's key. A running server gets it with
  `bonsai start --restart`.

### Memory

- llama-server runs with `--cache-ram 0 --ctx-checkpoints 6`. Its prompt cache
  saved every finished session (4.4-6.3 GB each) and never served one again,
  and 32 context checkpoints of 150 MiB each came to 4.7 GB. Six checkpoints
  (0.9 GB) still let it step back a turn.
- `max` (128K) is marked experimental: it reached 13.4 GB wired in a task run,
  at the 16 GB Mac's cliff. `bonsai profiles` says so, and every command that
  uses it warns. `long` stays the default for `bonsai task` and eval runs.
- `bonsai profiles` shows the wired memory of overnight runs for `long`
  (12.8 GB) and `max` (13.4 GB), and `long`'s measured decode speed (6.5 tok/s
  at 15K tokens down to 3.1 at 85K).
- `bonsai stop` also stops Kilo's daemon (~0.6 GB), which task runs start so
  `bonsai watch --tui` can show their sessions; it stays while a task uses it.
- Sessions record which programs hold the most memory when they start
  (`memory_users_gb` in `iterations.jsonl`), by footprint, so memory that went
  to the compressor counts. A server that fails to load lists them the same way.
- Sessions record peak swap in use, memory held compressed, and the model
  server's footprint (`peak_server_footprint_gb`, from `proc_pid_rusage`; RSS
  leaves out compressed and swapped pages). Session summaries and eval reports
  show it.

### Evals

- A suite can be run many times: each `bonsai eval run <suite>` works through
  one pass (`evals/passes/<name>/<id>.json`), a collection of eval runs with its
  own id, so passes can be compared. A complete pass starts a new one; `--new`
  starts one early, `--pass` selects one, `eval list <suite>` lists them. Runs
  and benchmarks record which pass they belong to (`suite_run` in their JSON).
- A failed eval run ends its entry for the pass and is shown as `failed`; the
  next pass tries it again. A run left `running` by a killed process has its
  working copy in no runner entry, so it is treated as failed (shown as such by
  `eval list`, `eval report` and `eval clean`), not as still in progress.
- Suites take `bench -p <profile> --sizes 4000,32000` lines: the measurement of
  `bonsai bench` for one profile, saved to `evals/benches/<suite>/`. Suite
  profiles can set `ubatch` (llama-server `-ub`).
- The `debug` suite is now `debug-16g`; its existing runs and benchmarks moved
  with it, so it keeps its history.
- The `debug-16g` suite: benchmarks of every window and KV cache type, then
  overnight runs of the candidates and a repeat of one, to choose the profiles
  from.
- Local runs keep a memory reading a minute (`logs/memory-NN.jsonl`) and the
  model server's log for the run (`logs/server.log`: per request how much of the
  prompt was reused, prefill and decode timings, cache warnings).
- `bonsai bench` records the decode token count, peak swap, compressed memory
  and the model server's footprint, and asks for a longer answer, so decode
  speed is timed over all `--max-tokens`.

- `bonsai eval share` offers finished runs and benchmarks as a pull request:
  it checks them, offers to replace your home folder, user and computer names,
  stops on possible keys, and commits only those files on a branch (forking if
  needed) without touching your working copy. Eval runs and suites end with a
  one-line pointer to it.
- Run names and benchmark files carry a machine tag after the date
  (`2026-12-03-2019-m1pro-16g-parson-json-pointer-multi-long`), and `run.json`
  records the macOS and llama-server versions.

### Task runs

- A session holding 32K tokens or more ends at its first step after midnight,
  and the next session resumes the task. Kilo's prompt carries the date, so the
  first request of a new day would make the server process the whole session
  again (22 minutes at 62K tokens in one run). These sessions show as
  "midnight" and don't count towards the full-context stop.

### Command line

- `bonsai code` takes the harness and model options `bonsai task` has: `--harness`
  (`pi` or `kilo`), `-m/--model`, `--variant` (Pi's thinking level), and
  `--unsafe-no-sandbox` (Pi). Pi's TUI gets its own config, apart from the task
  worker's.
- `bonsai eval analyze` takes several runs: each name part stands for every run
  whose id contains it, and `--all` takes every finished run. Runs that are
  still going are skipped. With `--model`, bonsai asks once before it sends
  them (`-y` skips the question), skips runs that already have `analysis.md`
  (`--force` analyzes them again), and sends each run on its own. Before the
  first run it checks the model against `kilo models` and suggests close names,
  so a missing gateway prefix such as `kilo/` fails once, not once per run. One
  Ctrl-C stops the whole batch. Before asking to send several runs, it estimates
  their cost from earlier analyses with the same model and suggests trying one
  first to see the actual cost. After writing `analysis.md`, it prints the cost
  and tokens the analysis used.
- Runs are listed newest first everywhere: `eval list`, `eval clean`,
  `eval report --all`, `eval analyze`, `eval share` and tab completion.
- Output fits the terminal width. The `bonsai eval` overview ends long lists
  with "+N more". Tables shorten run ids in the middle, so the date and time
  stay visible. Log lines and the periodic ⏱ line drop their least useful
  details first. The task banner shortens long paths.
- A session that has been quiet for a whole status interval with its context at
  least 90% full adds a line after the ⏱ status line: Kilo is likely writing its
  compaction summary, which can take several minutes at local speed.
- `eval list` no longer has mode and model columns, because the run id already
  names them (`<date>-<time>-<machine>-<problem>-<mode>-<model>`). New run ids
  cut the model part to 28 characters. The suite view gives each finished run
  by the shortest part of its id that names it (usually its date and time). It
  also shows benchmark sizes as 4K–46K.
- The agent's messages are shown in full, wrapped to the terminal; thinking
  still shows its first and last two lines. Lines that are cut (thinking, tool
  calls, hints) all end at the terminal's edge.
- Checkpoints drop placeholder items such as `--files "none"` or `--done "[]"`.
- The task header no longer shows the agent's size estimate (`~8%`): it caps
  how big tasks are cut, but a session starts at ~16K tokens it does not count,
  and tasks used 2–3.5 times their estimate on top. The header's title is cut
  at the terminal's edge instead of at 70 characters.
- The note that a task's files are too big to read counts only files it lists
  without line ranges. It added up whole files, so nearly every task got it,
  though each one had planned ranges like `parson.c:150-205` and kept to them.
- `bonsai status` fits the terminal: a running task's path gets its own line
  (its middle goes if need be) and its progress the line below, and no line
  beside the tree runs past the edge or is lost below it.
- `bonsai watch` with nothing running says so, and shows where the last session
  stopped and when. It also follows single-session eval runs, and moves on to
  the next run of an eval suite. Session headers name the task
  (`session 3 · T2 …`).
- `bonsai watch --tui` opens the task's session in Kilo directly. If Kilo no
  longer has that session, `watch` says why and points to the session list.
  Closing the TUI with Ctrl-D no longer prints Kilo's `AbortError` dump.
- A failed model load shows the server's error message, not its JSON. The
  reasoning budget's "Enough planning" message gets a line of its own in
  logs. Single-session eval runs report the sandbox check once.
- Faster: Kilo's model list is kept for an hour, and is read again when Kilo or
  its config changes, or when a model is missing from it. Each sandbox check
  runs `kilo debug config` once, not twice. Suites without cloud runs skip the
  cost estimate.

### Docs

- The README animations hold their last frame longer (12 s, 15 s for the
  task), so there is time to read them. A new picture shows the end of a task
  run: the sessions table, the trends and the "plan complete" summary. The run
  is made up (`tools/example_end.py`), but bonsai's own code renders it.
  Screenshots draw sparklines as bars, so they don't depend on the font.

## 0.3.0

A review release: security hardening, a clearer command line and code layout,
and shorter docs. Nothing to migrate by hand; old layouts are no longer read.

### Security

- The model server requires an API key (llama-swap `apiKeys`, v179 or newer).
  Other users on the Mac and web pages (DNS rebinding) can no longer use the
  model or read its request log. bonsai and Kilo's `bonsai` provider send the
  key; it and the configs holding it are readable only by you. A server
  that is already running gets the key with `bonsai start --restart`, which
  also updates Kilo's provider.
- Writes into `.bonsai/` walk down from the project with `O_NOFOLLOW` and work
  relative to the open folder, so a link swapped in by an agent's background
  process can't redirect them.
- A `.git` replaced by a `gitdir:` file, or removed, stops the run before
  bonsai's own git calls would write into another repository.
- Eval checks have no clipboard (macOS) and drop all capabilities (Linux).
- Eval problem names are validated, and collected logs skip symlinks.

### Command line

- Sessions show when they ran: `12m22s · 14:08–14:20` after each one, and a
  "started" column in the session table at the end of a run and in eval reports.
- Bash completion works with macOS's bash 3.2.
- `bonsai --help` lists `task` once and groups status, watch and clean.
- Shared options read the same in every command.
- `bonsai task -y` and `bonsai bench -y`; bench asks before unloading a model
  that a running task uses.
- `bonsai eval analyze --force` is now `--allow-secrets`.
- Unknown profiles and unreadable settings are reported like other errors.
- Every listing starts with a title.

### Code

- `task.py` split into `task`, `preflight`, `session`, `summary`, `runners`,
  `watch` and `clean`; help rendering moved from `cli.py` to `clihelp.py`;
  `secrets.py` renamed `secretscan.py`.
- `evals.py` is now the `bonsai.evals` package, one module per eval command,
  with `suites` inside it; `--unsafe-no-sandbox` is passed down explicitly
  instead of through a module global.
- One registry of running runs (`~/.local/state/bonsai/runners/`) instead of
  two; `active-task.json` is gone.
- Removed: the pre-0.2.0 lock directory, the `tasks/` eval layout and
  `$TASK_DIR`, and unused code.

### Docs

- `docs/html/` is built (`python3 tools/gendocs.py`) and published with GitHub
  Pages instead of being committed. The API reference covers subpackages.
- README and the eval guide are about half as long; remote mode and running
  agents under a separate account moved to the security guide.

## 0.2.0 and earlier

See the git history.

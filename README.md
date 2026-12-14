<p align="center">
  <img src="docs/images/logo.svg" alt="bonsai: a 27B coding agent on a 16 GB Mac" width="560">
</p>

<h1 align="center">bonsai-mac</h1>
<p align="center">A local coding agent on a 16 GB Mac: Ternary Bonsai 2.5 27B on llama.cpp,
driven by Pi or Kilo, with memory-safe profiles and a runner for long tasks.</p>

> [!WARNING]
> **AI-generated project.** Almost all code and docs were written by AI coding
> agents, steered and tested by a human who did not review every line. It lets an
> AI agent change files on your computer without asking. Read the
> [security model](https://jscheithe.github.io/bonsai-mac/security.html) before
> long runs, and use it at your own risk.

**bonsai-mac** runs [Ternary Bonsai 2.5 27B](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF),
a 2-bit 27B model, on an Apple Silicon Mac with 16 GB of memory, and drives it with a coding agent.
Nothing leaves your machine. The command is `bonsai`.

## What it does

- **A 27B model in 16 GB.** The model file is 7.1 GB; its profiles (48K to 128K context) were
  measured in overnight runs on a 16 GB M1 Pro to fit next to macOS.
- **Long tasks that don't overflow.** `bonsai task` plans a goal as small tasks and gives each a
  fresh session; the plan lives in files, so you can stop any time and resume later.
- **Steer and watch from any terminal.** `bonsai steer "the tests are in tests/"` reaches the agent
  after its current tool call; `bonsai watch` follows the run, every thought and diff if you like
  (with Kilo, type into `bonsai watch --tui`).
- **Your choice of agent.** [Pi](https://pi.dev) (recommended) or [Kilo](https://kilo.ai);
  `bonsai setup` explains the difference and installs the one you pick.
- **Fenced in.** An agent that acts without asking runs only in a sandbox: writes stay in the
  project, and the network is closed except for the local model.
- **Measures itself.** `bonsai bench` measures each profile on your Mac; `bonsai eval` runs real
  problems unattended and scores them with hidden tests, to compare models, profiles and harnesses.

## Get started

You need an Apple Silicon Mac with 16 GB or more, [Homebrew](https://brew.sh) and about 8 GB of
free disk space.

```sh
brew install uv
uv tool install git+https://github.com/jscheithe/bonsai-mac
bonsai setup
```

`bonsai setup` asks before it changes anything and is safe to rerun. It installs llama.cpp and
llama-swap, downloads the model from a pinned commit and checks its SHA-256 (or reuses LM Studio's),
and asks which agent to use, installing it if needed. Then, in a project:

```sh
bonsai code                    # use the agent on the local model for quick changes
bonsai task "Add JSON Pointer (RFC 6901) get/set to parson.c with tests; make test must pass"
```

## A long task

<img src="docs/images/task.svg" alt="Example bonsai task output: one session finishes T2 and the next starts T3" width="820">

The first session (T0) splits the goal into small tasks, each with its own check. Every later
session does exactly one task, then ends; the next one starts fresh and reads the plan from
`.bonsai/`. When a session's context is nearly full, bonsai ends it and the next one continues
from the task's newest checkpoint. Each session shows the model's thinking (`∴`), its tool calls
(`│`) and a summary; at the end a table lists every session. What the output means, limits and
stopping rules: the [user guide](https://jscheithe.github.io/bonsai-mac/guide.html#tasks).

<img src="docs/images/task-end.svg" alt="The end of a bonsai task run: a table of its sessions, trends per session, and the plan-complete summary" width="820">

<sub>An illustrative run: the numbers resemble overnight runs of the
parson-json-pointer eval, and every line is bonsai's own output.</sub>

## Why it works this way

- **Fresh sessions, never compaction.** A summary written by a 2-bit model is lossy and slow; a plan
  in files is exact. bonsai ends a session before the agent would compact, and the next one resumes
  from the checkpoint the agent wrote with `bonsai checkpoint`.
- **Plans sized to the goal.** The model reads about 60 tokens per second and writes 6–9. A task
  worth one session (10–40 minutes, one file, one check) fits the window and fails cheaply: one
  function with tests is 2–4 tasks, not 10.
- **Pi by default.** Pi's prompt is ~4K tokens, Kilo's ~15K: of a 48K window that leaves ~39K
  against ~24K for the work. In the `harness-16g` eval Pi passed every hidden test in 3 of 3 runs,
  Kilo in 1 of 2, in overlapping times (most of the time is the model's own writing).
- **Speed over window for tasks.** With Pi, `bonsai task` runs on `fast`: 48K with an f16 cache,
  20–50% faster than the 4-bit cache at the depths sessions reach. It did the reference job in
  2.2–3.9 h. It wires 13.3 GB; while you work on the Mac, use `-p lite`.
- **One model in memory at a time.** [llama-swap](https://github.com/mostlygeek/llama-swap) loads
  the profile a request asks for (about 6 seconds) and unloads it when idle: model memory is
  wired, macOS can't swap it out, and two profiles wouldn't fit.

Each choice is explained with its numbers in the [docs](https://jscheithe.github.io/bonsai-mac/)
and [measurements](docs/measurements.md).

## What the model can do

From unattended runs scored by hidden checks on one 16 GB M1 Pro
([details](evals/capabilities.md)):

- **A precise spec in an existing codebase**, in C, Python, SQL or JavaScript: each of
  eight eval problems reached a full or near-full score, from one function (under an
  hour) to JSON Patch for a C library (124/124 checks, 5-7 hours) and a Python module
  redesigned as six layered modules.
- **Tests that find bugs**: a suite it wrote for an untested module caught 47 of 49
  injected bugs.
- **Weak spots**: it misreads a detail now and then (a column name, an error message),
  doesn't stop to follow an instruction until its current check is done, and runs at
  6-9 tokens per second, most of it reasoning.
- **One session or a task**: a job that fit the window ran about three times faster as
  one session (one run); `bonsai task` is for what doesn't fit, or runs overnight.

## Tips and tricks

What we learned running a 27B model on a 16 GB Mac for days on end; the numbers are in
[measurements](docs/measurements.md) and the pass analyses in [evals/passes/dev/](evals/passes/dev/).

- **Reboot before a long run and close other apps.** Model memory can't be swapped: past ~13.8 GB
  wired macOS stalls or panics instead of slowing down. Swap and compressed memory carry over
  between runs, so judge a profile only from a fresh boot.
- **Browser open? Use `lite`.** `fast` leaves about 0.5 GB; `lite` (10.6 GB) leaves about 4 and did
  the reference job in 3.3 h instead of 2.2–3.9.
- **Keep the desktop still.** The moving wallpaper and Aerial screen saver decode video and held
  4.5–4.9 GB before two runs that went past 14 GB wired, the likeliest cause of the one crash.
  Choose a still wallpaper, or keep the terminal in fullscreen: it hides the desktop, and under
  memory pressure it ran much faster. bonsai warns when the wallpaper holds 0.5 GB or more.
- **Stay with `lite`, `fast` and `long` on 16 GB.** `fast64` (f16 at 64K) wired 13.5 GB in a task
  run and crashed the Mac on the hard problem; `max` (128K) reached 13.4 GB and was no better than
  `long`, an hour slower.
- **A sluggish Mac between runs: `bonsai stop`.** It frees the model and the server's memory (once
  8.3 GB of compressed memory and swap). `bonsai task`'s memory guard does the same when memory
  gets critical: it pauses the server for a minute and resumes from the checkpoint.
- **Lid open, charger in.** bonsai keeps the Mac awake, but closing the lid still sleeps it
  (clamshell mode with an external display works). Don't run LM Studio with the model loaded
  next to bonsai: two copies don't fit.
- **One run is one sample.** Two identical runs differed by 1.7 hours and 35K output tokens:
  compare tests passed and tokens more than wall time, and repeat before trusting a difference.
- **Two more models to try: 2-bit MoEs.** Ornith-1.5 35B-A3B and Qwen4-35B-A3B read 3B of
  their 35B parameters a token, so they should run about twice as fast as Bonsai; whether they
  are as reliable is untested. `bonsai setup --download ornith` (10.3 GB) or `--download qwen4`
  (23.4 GB; it keeps an 11.5 GB table on the SSD) fetches one, profiles of the same name run it
  (`bonsai task -p ornith`), and `bonsai eval run 16g-ornith` or `16g-qwen4` compares it with
  Bonsai's runs; `16g-new-models` takes a first look at both and at PrismML's PTQ1_0 in one
  night. Their memory figures are estimates until `bonsai bench -p ornith` has run
  ([measurements](docs/measurements.md#ornith-35b-a3b-not-measured-yet)).

## Commands

<img src="docs/images/help.svg" alt="bonsai's overview of its commands" width="720">

| command | what it does |
|---|---|
| `bonsai setup` | install the runtime, the model and an agent |
| `bonsai code [dir]` | open the agent on the local model (`-p fast`, `--harness kilo`) |
| `bonsai task ["goal"]` | plan a big job and work through it; alone: resume |
| `bonsai steer "…"` | tell the working agent something, without stopping it |
| `bonsai watch` · `status` | follow the running task · server, memory and the task here |
| `bonsai eval list` · `run` · `report` | problems and suites · run them unattended · their report ([evals/](evals/README.md)); `bonsai eval run 16g-defaults` measures the defaults overnight, to share |
| `bonsai profile` · `bench` | profiles with memory and speed (`profile add` makes your own) · measure them on your Mac |
| `bonsai start` · `stop` | start the model server (code and task do it themselves) · free its memory |

Every command has `--help`; `bonsai --help` lists the rest.

## Contribute

Results from other Macs help most: every number here so far comes from one 16 GB M1 Pro. The
[runs summary](evals/runs/README.md) shows what exists, by machine.

1. **Run the first suite.** In a clone (`git clone https://github.com/jscheithe/bonsai-mac`),
   install from it (`uv tool install --editable . --force`) and run `bonsai eval run 16g-defaults`:
   one night of the defaults, comparable across Macs. `bonsai eval list` lists the other suites.
2. **Make suites for your Mac.** With 24 or 32 GB, larger windows and f16 caches become possible:
   add profiles with `bonsai profile add` (or `profile` lines in a suite), benchmark them (`bench`
   lines, like `16g-profile-benchmarks`), and copy a suite to your size, say `16g-defaults.txt` to
   `32g-defaults.txt`. Your coding agent can do this from [evals/README.md](evals/README.md) and
   [measurements](docs/measurements.md).
3. **Analyse and share.** `bonsai eval report <suite>` writes the pass's report, `bonsai eval
   analyze <run> -m <model>` has a stronger model interpret a run, and `bonsai eval share` checks
   your runs for personal details and keys and opens a pull request. Add the report and your notes.

Also welcome: new eval problems (`bonsai eval new`, then [Adding a problem](evals/README.md#adding-a-problem)),
harness support, fixes, docs, and reports of what worked or broke on your Mac.

## Learn more

- [User guide](https://jscheithe.github.io/bonsai-mac/guide.html): long tasks, profiles, choosing
  a harness, configuration, security in short, troubleshooting, uninstalling.
- [Security model](https://jscheithe.github.io/bonsai-mac/security.html): what the agent can reach,
  and which code stops it.
- [Harnesses](https://jscheithe.github.io/bonsai-mac/harnesses.html): how Pi and Kilo are wired in,
  and which other agents would fit.
- [How it works](https://jscheithe.github.io/bonsai-mac/): architecture, a guided task run, the
  reference. Build locally with `python3 tools/gendocs.py`.
- [Measurements](docs/measurements.md) behind the profiles, and the [changelog](CHANGELOG.md).

Tests need only the standard library: `python3 -m unittest discover -s tests`.

## License

MIT. The model is made by [Prism ML](https://huggingface.co/prism-ml); this independent project only
downloads and runs it, and is not affiliated with Prism ML, Pi, Kilo or Apple. The bundled
`chat_template.jinja` comes from the model repository, with one change: it maps `high` reasoning
effort to `xhigh`.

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

- **A 27B model in 16 GB.** The model file is 7.1 GB. Profiles pick a context size (48K to
  128K) and cache format that fit next to macOS, measured in overnight runs on a 16 GB M1 Pro.
- **Long tasks that don't overflow.** `bonsai task` turns a goal into a plan of small tasks and
  gives each one a fresh session; the plan carries over in files. Stop it any time, resume later.
- **Steer it while it works.** `bonsai steer "the tests are in tests/"` from any terminal reaches the
  agent after its current tool call, without stopping the run. With Kilo, type into
  `bonsai watch --tui`.
- **Watch from anywhere.** `bonsai watch` follows the running task or eval run from any terminal,
  with every thought, command and diff if you want them.
- **Uses the agent you choose.** [Pi](https://pi.dev) (recommended) or [Kilo](https://kilo.ai);
  `bonsai setup` explains the difference and installs the one you pick.
- **Fenced in.** An agent that acts without asking only runs inside a sandbox: writes stay in the
  project, the network is closed except for the local model.
- **Measures itself.** `bonsai bench` measures each profile on your Mac; `bonsai eval` runs
  real coding problems unattended and checks them with hidden tests, to compare models,
  profiles and harnesses.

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
bonsai code                    # the agent on the local model, for quick changes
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
  in files is exact. So bonsai ends a session before the agent would compact it, and the next
  session resumes from a checkpoint the agent wrote with `bonsai checkpoint`.
- **Small tasks.** The model reads its prompt at about 60 tokens per second and writes 6–9 per
  second. A task that needs one file and one check fits a window comfortably and fails cheaply.
- **Pi by default.** Pi's prompt is ~4K tokens, Kilo's ~15K. In a 48K window that is ~39K against
  ~24K left for the work, and a minute against several to read it at each session start. In the
  `harness-16g` eval, Pi's runs of the same task passed every hidden test (3 of 3) and Kilo's 1 of 2;
  their times overlapped (Pi 5.9 h and 8.5 h, Kilo 6.9 h and 8.9 h on `long`), since most of the
  time goes to the model's own writing.
- **Speed over window for tasks.** With Pi, `bonsai task` runs on `fast`: 48K with an f16 cache,
  which decodes 20–50% faster than the 4-bit cache at the depths sessions reach. It finished the
  reference job in 2.2-3.9 h. It wires 13.3 GB, so close the browser, or use `-p lite` while you work.
- **Plans sized to the goal.** A task should be worth a fresh session (10–40 minutes): one function
  with tests becomes 2–4 tasks, not 10.
- **One model in memory at a time.** [llama-swap](https://github.com/mostlygeek/llama-swap) loads
  the profile a request asks for (about 6 seconds to switch) and unloads it when idle, because the
  model's memory is wired: macOS can't swap it out, and two profiles would not fit.
- **Measured, not guessed.** `max` (128K) stays experimental: in task runs it was no better than
  `long` (96K), an hour slower, and one long session reached 13.4 GB, where macOS starts to stall.
  `fast64` (f16 at 64K) wired 13.5 GB in a task run and crashed a 16 GB Mac on the hard problem.

Each choice is explained with its numbers in the [docs](https://jscheithe.github.io/bonsai-mac/)
and [measurements](docs/measurements.md).

## Tips and tricks

- **Keep the desktop still during long runs.** macOS's moving wallpaper and Aerial screen saver
  decode video on the GPU and can hold several GB of memory the model needs: two runs went past
  14 GB wired that way, and it is the likeliest cause of a crash. Choose a still wallpaper, or keep
  the terminal in fullscreen, which hides the desktop and stops the decoding.

## Commands

<img src="docs/images/help.svg" alt="bonsai's overview of its commands" width="720">

| command | what it does |
|---|---|
| `bonsai setup` | install the runtime, the model and an agent |
| `bonsai code [dir]` | open the agent on the local model (`-p fast`, `--harness kilo`) |
| `bonsai task ["goal"]` | plan a big job and work through it; alone: resume |
| `bonsai steer "…"` | tell the working agent something, without stopping it |
| `bonsai status` · `watch` | server, memory and the task · follow the running task |
| `bonsai profiles` · `bench` | profiles with memory and speed · measure them on your Mac |
| `bonsai profile add` · `edit` · `remove` | your own profiles in config.json, asked for value by value |
| `bonsai start` · `stop` | start the model server · free its memory |
| `bonsai eval …` | repeatable agent runs to compare models and settings ([evals/](evals/README.md)); `bonsai eval run 16g-defaults` measures the defaults overnight, to share |

Every command has `--help`; `bonsai --help` lists the rest.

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

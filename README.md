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
a 2-bit 27B model, on an Apple Silicon Mac with 16 GB of memory. Nothing leaves your machine.

- **Fits in 16 GB.** Profiles pick a context size and cache format that fit next to macOS.
- **Uses the agent you have.** [Pi](https://pi.dev) or [Kilo](https://kilo.ai); bonsai picks Pi
  when both are installed, and installs Pi when neither is.
- **Long tasks that don't overflow.** `bonsai task` splits a big job into small tasks and gives
  each one a fresh session; the plan carries over in files.

The command is `bonsai`. The model is made by [Prism ML](https://huggingface.co/prism-ml); this
independent project only downloads and runs it, and is not affiliated with Prism ML, Pi, Kilo or Apple.

## Get started

You need an Apple Silicon Mac with 16 GB or more, [Homebrew](https://brew.sh) and about 8 GB of
free disk space.

```sh
brew install uv
uv tool install git+https://github.com/jscheithe/bonsai-mac
bonsai setup
```

`bonsai setup` asks before it changes anything and is safe to rerun. It installs llama.cpp and
llama-swap, downloads the 7.1 GB model and checks its SHA-256, and installs Pi (with Node.js) if
you have neither Pi nor Kilo. Then, in a project:

```sh
bonsai code                    # the agent on the local model, for quick changes
bonsai task "Add JSON Pointer (RFC 6901) get/set to parson.c with tests; make test must pass"
```

The first answer takes a minute or two while the model reads the agent's instructions; after
that, replies start within seconds and stream at 6–9 tokens per second.

## Long tasks

<img src="docs/images/task.svg" alt="Example bonsai task output: one session finishes T2 and the next starts T3" width="820">

The first session turns the goal into a plan of small tasks in `.bonsai/`. Each later session does
one task and ends; when a session's context is nearly full, the next one continues from the
task's newest checkpoint. Stop with Ctrl-C and resume with `bonsai task`; follow a run from any
terminal with `bonsai watch`. The [user guide](https://jscheithe.github.io/bonsai-mac/guide.html)
explains profiles, limits and what the output means.

## Commands

| command | what it does |
|---|---|
| `bonsai setup` | install the runtime, the model and an agent |
| `bonsai code [dir]` | open the agent on the local model (`-p fast`, `--harness kilo`) |
| `bonsai task ["goal"]` | plan a big job and work through it; alone: resume |
| `bonsai status` · `watch` | server, memory and the task · follow the running task |
| `bonsai profiles` · `bench` | profiles with memory and speed · measure them on your Mac |
| `bonsai start` · `stop` | start the model server · free its memory |
| `bonsai eval …` | repeatable agent runs to compare models and settings ([evals/](evals/README.md)) |

Every command has `--help`; `bonsai --help` lists the rest.

## Learn more

- [User guide](https://jscheithe.github.io/bonsai-mac/guide.html): profiles, harnesses,
  configuration, security in short, troubleshooting, uninstalling.
- [Security model](https://jscheithe.github.io/bonsai-mac/security.html): what the agent can
  reach, and which code stops it.
- [How it works](https://jscheithe.github.io/bonsai-mac/): architecture, a guided task run, the
  reference. Build locally with `python3 tools/gendocs.py`.
- [Measurements](docs/measurements.md) behind the profiles, and the [changelog](CHANGELOG.md).

Tests need only the standard library: `python3 -m unittest discover -s tests`.

## License

MIT. The bundled `chat_template.jinja` comes from the model repository, with one change: it maps
`high` reasoning effort to `xhigh`.

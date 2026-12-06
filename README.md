<p align="center">
  <img src="docs/images/logo.svg" alt="bonsai: a 27B coding agent on a 16 GB Mac" width="560">
</p>

<h1 align="center">bonsai-mac</h1>
<p align="center">A local coding agent on a 16 GB Mac: Ternary Bonsai 2.5 27B,
llama.cpp and Kilo, with memory-safe profiles and a runner for long tasks.</p>

> [!WARNING]
> **AI-generated project.** Almost all code and docs were written by AI coding
> agents, steered and tested by a human who did not review every line. It gives
> an AI agent automatic control over files on your computer. Read
> [Security](#security) before long runs, and use it at your own risk.

**bonsai-mac** runs [Ternary Bonsai 2.5 27B](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF),
a 2-bit 27B model, on an Apple Silicon Mac with 16 GB of memory, and drives it
with the [Kilo](https://kilo.ai) coding agent. Nothing leaves your machine.

- **Fits in 16 GB.** Each profile picks a context size and cache format that
  fits next to macOS, measured on a 16 GB M1 Pro.
- **Loads on demand.** [llama-swap](https://github.com/mostlygeek/llama-swap)
  loads the profile your agent asks for and unloads it when idle.
- **Long tasks that don't overflow.** `bonsai task` splits a big job into small
  tasks and gives each one a fresh session; the plan carries over in files.

bonsai-mac is the project; the command is `bonsai`. The model is made by
[Prism ML](https://huggingface.co/prism-ml); this independent project only
downloads and runs it, and is not affiliated with Prism ML, Kilo or Apple.

## Get started

You need an Apple Silicon Mac with 16 GB or more, [Homebrew](https://brew.sh)
and about 8 GB of free disk space.

```sh
brew install uv node
npm install -g @kilocode/cli
uv tool install git+https://github.com/jscheithe/bonsai-mac
bonsai setup
```

`bonsai setup` asks before it changes anything, and is safe to rerun. It
installs llama.cpp and llama-swap (Homebrew), downloads the 7.1 GB model and
checks its SHA-256, connects Kilo, turns on Kilo's sandbox, and shows the one
line that enables tab completion. It reuses LM Studio's `llama-server` and
model if you have them.

Then, in a project:

```sh
cd ~/code/my-project
bonsai code                    # Kilo or Pi on the local model, for quick changes
bonsai task "Add JSON Pointer (RFC 6901) get/set to parson.c with tests; make test must pass"
```

The first answer takes a few minutes: the model reads Kilo's ~15K-token
instructions at about 60 tokens per second. After that, replies start within
seconds and stream at 6–9 tokens per second.

## Long tasks

<img src="docs/images/task.svg" alt="Example bonsai task output: one session finishes T2 and the next starts T3" width="820">

The first session turns the goal into a plan of small tasks in `.bonsai/`. Each
later session does exactly one task, then the runner ends it and starts the next
one fresh. When a session's context is nearly full, the runner ends it before
Kilo would compact, and the next session continues from the task's newest
checkpoint. Each session shows the model's thinking (`∴`), its tool calls (`│`)
and a summary: how long it took and when, tool calls, peak context, speed and
what comes next. At the end, a table lists every session with its start time.

<img src="docs/images/task-end.svg" alt="The end of a bonsai task run: a table of its sessions, trends per session, and the plan-complete summary" width="820">

<sub>An illustrative run: the numbers resemble overnight runs of the
parson-json-pointer eval, and every line is bonsai's own output.</sub>

- **Stop and resume** with Ctrl-C and `bonsai task`. Every project keeps its own
  plan; only one task should use the model at a time (bonsai asks first).
- **Follow it** from any terminal with `bonsai watch` (`--verbose` keeps every
  thought, tool command, output, diff, status line and session summary; `--tui`
  opens the running session in Kilo's view), or `bonsai status`. It finds the
  running task or eval run from any folder and moves on to the next run of an
  eval suite.
- **Limits.** A call runs for at most 12 hours (`--max-minutes`); the run stops
  when the plan is done or blocked, after repeated failures or no progress, and
  the last lines say why. The Mac stays awake, but closing the lid still sleeps it.
- **From your phone.** Kilo's remote mode relays sessions to the Kilo app. Read
  [what it opens up](https://jscheithe.github.io/bonsai-mac/security.html#remote) first.

## Commands

<img src="docs/images/help.svg" alt="bonsai's overview of its commands" width="720">

| command | what it does |
|---|---|
| `bonsai setup` | install the runtime and model, connect Kilo |
| `bonsai code [dir]` | open Kilo or Pi in a project (`-p fast`, `-m model`, `--harness pi`) |
| `bonsai task ["goal"]` | plan a big job and work through it; alone: resume |
| `bonsai status` · `watch` | server, model, memory and task · follow the running task |
| `bonsai clean [--all]` | delete the agent sessions task runs left behind |
| `bonsai start [profile]` · `stop` | start the server (and load a profile) · free the memory |
| `bonsai profiles` · `bench` | profiles with memory and speed · measure them on your Mac |
| `bonsai autostart on\|off` | start the server at login |
| `bonsai eval …` | repeatable agent runs to compare models and settings ([evals/](evals/README.md)) |
| `bonsai completion zsh\|bash` · `uninstall` | tab completion · remove what setup installed |

Every command has `--help`, and an incomplete one shows what it needs.

## Profiles

| profile | context | KV cache | wired memory | use |
|---|---:|---|---:|---|
| `fast` | 48K | f16 | ~12.9 GB | fastest; close browsers and other big apps |
| `lite` | 48K | q4_0 | ~10.6 GB | default for `bonsai code`; leaves room for a browser |
| `long` | 96K | q4_0 | ~12.2 GB | default for `bonsai task` |
| `max` | 128K | q4_0 | ~12.7 GB (13.4 in one long session) | experimental: the largest window |

Wired memory here is the peak of an overnight task run (16 GB M1 Pro, December
2026), not a short benchmark. `max` stays experimental: in task runs it gave the
same results as `long`, an hour slower, and one long single session reached
13.4 GB, where macOS starts to stall; bonsai warns when you pick it. How these
were chosen: [docs/measurements.md](docs/measurements.md#what-the-eval-suites-showed-december-2026).

One profile is loaded at a time; switching takes about 6 seconds. In Kilo they
appear as `bonsai/bonsai-fast`, `bonsai/bonsai-lite`, …. Defaults, sampling and
your own profiles go in `~/.config/bonsai/config.json`:

```json
{
  "default_profile": "fast",
  "idle_unload_minutes": 30,
  "profiles": { "fast36": { "context": 36864, "kv": "f16", "wired_gb": 12.5 } }
}
```

### Harnesses

Kilo is the default agent harness. Pi is supported as a lighter alternative:

```sh
curl -fsSL https://pi.dev/install.sh | sh
bonsai task --harness pi
bonsai eval suite debug-16g --harness pi
```

`--harness pi` also works on `bonsai eval run`; put `"harness": "pi"` in
`~/.config/bonsai/config.json` to make it the default. Pi runs with a minimal
tool set (`bash`, `read`, `grep`, `find`, `ls`, `edit`, `write`) and no MCP
servers, extensions, skills, prompt templates or project context files. Its
config and session files stay under the project's `.bonsai/harness/pi/`, and
`bonsai clean` removes the sessions. On macOS bonsai wraps Pi in Seatbelt
(writes only inside the project, network only to the model server); elsewhere
Pi needs `--unsafe-no-sandbox` or a VM. Existing Kilo runs are unaffected:
`run.json` records `"harness"`, and runs without the field are treated as Kilo.

All settings are in the [configuration reference](https://jscheithe.github.io/bonsai-mac/configuration.html);
the measurements behind the profiles are in [docs/measurements.md](docs/measurements.md).

## Security

`bonsai task` and `bonsai eval run` let the agent act **without asking**, and the
model can be steered by anything it reads (prompt injection). Treat a run like a
stranger's script in your project.

| risk | protection | what remains |
|---|---|---|
| Writes outside the project | Kilo runs only with **Kilo's sandbox** on (`bonsai setup` turns it on); Pi runs wrapped in Seatbelt on macOS, with the model port as its only network route. | Anything inside the project can change. Use git, review the diff. Outside macOS, Pi needs `--unsafe-no-sandbox` or a VM. |
| Network access | The sandbox denies it; bonsai refuses `sandbox.network: "allow"`. | The model runs locally, so nothing leaves through it. |
| Reading your secrets (`~/.ssh`, tokens) | **Not prevented**: the sandbox limits writes, not reads. | Review changes before you push. For untrusted code, use a [separate user account](https://jscheithe.github.io/bonsai-mac/security.html#isolation). |
| Tricking bonsai itself into running or writing something | git runs with hooks off and stops on new program-running settings or a moved `.git`; writes into `.bonsai/` never follow links; the sandbox settings are rechecked before every session. | Look at `.git/` before running git there yourself. |
| Eval checks run the agent's code | A second sandbox (Seatbelt / bubblewrap): no network, no home folder, no clipboard, tested before every use. | A problem's checks are shell commands: only run problems you trust. |
| Other users or web pages using the model server | It listens on `127.0.0.1` and requires an API key only your account can read. | Programs running as you can read it. |
| Tampered downloads | The model is pinned to a commit and a SHA-256. | llama-swap comes from its author's Homebrew tap. |

`--unsafe-no-sandbox` turns these guards off; use it only in a VM or a throwaway
account. The [security guide](https://jscheithe.github.io/bonsai-mac/security.html)
explains each guard and where it lives in the code.

## Troubleshooting

- **The first answer takes minutes.** That's the cold read of Kilo's prompt;
  later turns reuse the cache.
- **`loading bonsai-… failed`.** Usually memory: close big apps or pick a smaller
  profile. bonsai shows the end of the server log and what uses memory; the full
  log is `~/Library/Logs/bonsai/server.log`.
- **The Mac stalls.** The model's memory can't be swapped out; see
  [memory and swap](docs/measurements.md#memory-swap-and-the-crash) and switch to `lite`.
- **`model not found` in Kilo.** The server isn't running: `bonsai start`.

## Uninstall

```sh
bonsai uninstall               # asks first; the model separately
uv tool uninstall bonsai-mac
```

It leaves what other tools may still use (Kilo's sandbox setting, Homebrew
packages, Kilo, your projects' `.bonsai/` folders) and says how to remove each.

## Learn the code

The [docs](https://jscheithe.github.io/bonsai-mac/) explain how bonsai-mac works,
with diagrams, a guided walk through a task run, the security model, recipes,
exercises and a searchable reference generated from the code. Build them locally
with `python3 tools/gendocs.py` and open `docs/html/index.html`.

```sh
python3 -m unittest discover -s tests      # stdlib only; no network or model needed
```

The [changelog](CHANGELOG.md) lists what changed in each version.

## License

MIT. The bundled `chat_template.jinja` comes from the model repository, with one
change: it maps `high` reasoning effort to `xhigh`.

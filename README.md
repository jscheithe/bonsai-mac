<p align="center">
  <img src="docs/images/logo.svg" alt="bonsai: a 27B coding agent on a 16 GB Mac" width="560">
</p>

<h1 align="center">bonsai-mac</h1>
<p align="center">A local coding agent on a 16 GB Mac: Ternary Bonsai 2.5 27B,
llama.cpp and Kilo, with memory-safe profiles and a runner for long tasks.</p>

> [!WARNING]
> **AI-generated, vibe-coded project.** Almost all code and documentation here was
> written by AI coding agents (including Claude), steered by a human who tested the
> behaviour but did not review every line. There are automated tests and a security
> design (below), but no independent review or audit. It gives an AI agent
> automatic control over files on your computer. Read [Security](#security) before
> you run long tasks, and use it at your own risk.

**bonsai-mac** runs [Ternary Bonsai 2.5 27B](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF),
a 2-bit 27B model, entirely on an Apple Silicon Mac with 16 GB of memory. It uses
the model with the [Kilo](https://kilo.ai) coding agent. Nothing leaves your machine.
It is an independent project, not affiliated with Prism ML, Kilo or Apple.

> [!NOTE]
> **About the name.** *bonsai-mac* is this project; the command it installs is
> `bonsai`. The Bonsai model is made by [Prism ML](https://huggingface.co/prism-ml).
> bonsai-mac only downloads and runs it; the author of bonsai-mac is not involved
> in developing the model.

It takes care of the fiddly parts:

- **Memory-safe profiles.** The model plus its context cache has to fit in ~13 GB
  of GPU memory next to macOS. Each profile picks a context size and cache format
  that fits, measured on a 16 GB M1 Pro.
- **Models on demand.** A small proxy, [llama-swap](https://github.com/mostlygeek/llama-swap),
  loads the profile your agent asks for and unloads it when idle.
- **Long tasks that don't overflow.** A local model has a small context window and
  forgets things when it fills up. `bonsai task` splits a big job into small tasks.
  Each task runs in a fresh session, and the plan carries over in files.

## Install

You need an Apple Silicon Mac with 16 GB or more,
[Homebrew](https://brew.sh) and about 8 GB of free disk space.

```sh
brew install uv node
npm install -g @kilocode/cli
uv tool install git+https://github.com/jscheithe/bonsai-mac
bonsai setup
```

`bonsai setup` installs llama.cpp and llama-swap with Homebrew if they are missing.
It also downloads the 7.1 GB model (and checks its SHA-256), registers the model
and agent with Kilo, and turns on Kilo's sandbox (see [Security](#security)).
It also prepares tab completion for zsh or bash and shows the one line to add to
`~/.zshrc` (it doesn't edit the file); completion knows commands, options,
profiles and, in an evals folder, problems, suites and runs. `bonsai uninstall`
takes the line out again.
It asks before installing or changing anything and is safe to rerun.

If you already have LM Studio, setup reuses its bundled `llama-server` and any
model file it has downloaded.

## Use it

```sh
cd ~/code/my-project
bonsai code                       # open Kilo on the local model
```

The first request after loading takes a few minutes. The model reads Kilo's
~15K-token instructions at about 60 tokens per second. After that, replies start
within seconds and stream at 6-9 tokens per second.

For anything bigger than a quick change, let it plan and work in small steps:

```sh
bonsai task "Add JSON Pointer (RFC 6901) get/set to parson.c with tests; make test must pass"
```

<img src="docs/images/task.svg" alt="Example bonsai task output: one session finishes T2 and the next starts T3" width="820">

Each session shows the model's thinking (`∴`, first and last lines), its tool
calls and messages (`│`), and a summary: time, tool calls, peak context against
the window, speed, and what comes next.

The first session (T0) turns the goal into a plan of small tasks. Each later
session does exactly one task. When the task is done, the runner ends the
session, even if the agent wants to keep going, and starts the next task fresh.
`bonsai task` never compacts: when a session's context is nearly full, a little
before Kilo would summarise it, the runner ends the session and the next one
continues the task from its newest checkpoint. A task that fills the context
three sessions in a row stops the run, so you can split it or pick a larger profile.
Stop with Ctrl-C at any time and resume with `bonsai task`. Every project folder
keeps its own plan, so several jobs can be paused at once; only one should run
at a time, because they share the model server (bonsai-mac asks before starting a
second one; runs on other Kilo models don't count). Each call has a time limit of 12 hours by default, enough for an
overnight run; the start banner shows when it ends, and `--max-minutes` changes
it. Resuming starts a new limit, and the summary shows the total across calls. The
Mac stays awake while a task runs, but closing the lid still puts it to sleep. From any other
terminal and any directory, `bonsai watch` follows the running task, and
`bonsai watch --tui` shows it live in Kilo's interface.

### Tip: follow long runs from your phone

Kilo's **remote mode** relays sessions to the Kilo app (iOS/Android) and to
app.kilo.ai, so you can follow a long `bonsai task` run, answer questions or
send a follow-up while you're away. Turn it on with `kilo remote`, `/remote`
in a Kilo session, `KILO_REMOTE=1`, or `"remote_control": true` in your Kilo
config ([Kilo blog](https://blog.kilo.ai/p/use-custom-models-on-remote-sessions)).
After a config change, run `kilo daemon restart` so task sessions pick it up (not while a task runs: it ends
the sessions in it; `bonsai setup` waits for that by itself).
bonsai-mac notes at the start of a run when remote mode is on.

Know what you're switching on:

- **Your Kilo account becomes a remote control for this Mac.** Anyone signed in
  to it can send instructions to an agent that bonsai-mac lets act without asking.
  Use a strong, unique password (and two-factor sign-in if your account offers
  it), and enable the app lock on your phone.
- **Session content leaves your Mac.** Prompts, the code the agent reads and
  writes, and command output are relayed through Kilo's service. Don't use
  remote mode for code or data that must stay local.
- **The app can start new sessions** in the directory remote mode was started
  from, or in its subfolders. Start `kilo remote` in your project folder, not in
  your home folder.
- Remote sessions still run on your Mac under your Kilo config, so the sandbox
  should still apply. bonsai-mac's tests cover the sandbox locally, but not with
  remote mode. Turn remote mode off when you don't need it.

## Commands

<img src="docs/images/help.svg" alt="bonsai's overview of its commands" width="720">

| command | what it does |
|---|---|
| `bonsai setup` | install the runtime and model, connect Kilo |
| `bonsai code [dir]` | open Kilo on the local model (`-p fast` for another profile) |
| `bonsai task "goal"` | plan a big job and work through it; `bonsai task` resumes |
| `bonsai watch [--tui]` | follow the running task, from any directory |
| `bonsai status` | server, loaded model, memory, task progress |
| `bonsai start [profile]` / `stop` | start the server (optionally preload a profile) / free the memory |
| `bonsai profiles` | profiles with memory and speed |
| `bonsai bench [profile…]` | measure speed and memory on your Mac |
| `bonsai autostart on\|off` | start the server at login |
| `bonsai clean [--all]` | delete the Kilo sessions a task run created; `--all`: every idle one bonsai left, in any project or eval run |
| `bonsai completion zsh\|bash` | print the tab-completion script (setup installs it) |
| `bonsai uninstall` | remove what setup installed (asks first) |
| `bonsai eval …` | repeatable agent runs: `list`, `new`, `check`, `run`, `suite`, `report`, `analyze`, `clean`; `--model` compares with any Kilo model. `bonsai eval` alone shows what is there and how to start; see [evals/](evals/README.md) |

Every command has `--help`.

## Profiles

| profile | context | KV cache | memory (wired) | use |
|---|---:|---|---:|---|
| `fast` | 48K | f16 | ~13.3 GB | fastest; close browsers and other big apps |
| `lite` | 48K | q4_0 | ~10.6 GB | default for `bonsai code`; leaves room for a browser |
| `long` | 96K | q4_0 | ~11.6 GB | default for `bonsai task` |
| `max` | 128K | q4_0 | ~12.2 GB | the largest window; for single long Kilo sessions (`bonsai code -p max`, `bonsai eval run --mode single`) that rely on Kilo's automatic compaction |

Only one profile is loaded at a time. Asking for another one swaps it in, which
takes about 6 seconds. During a long unattended run, `bonsai start --only long`
stops other requests from swapping the model out. In Kilo the profiles appear as
`bonsai/bonsai-fast`, `bonsai/bonsai-lite` and so on, so you can pick one
there too.

You can change defaults and profiles in `~/.config/bonsai/config.json`:

```json
{
  "default_profile": "fast",
  "task_profile": "max",
  "idle_unload_minutes": 30,
  "status_minutes": 10,
  "sampling": { "temp": 1.0, "top_p": 0.95 },
  "profiles": { "lite": { "context": 65536, "temp": 0.7 } }
}
```

`idle_unload_minutes` (default 60) unloads the model after that long without
requests; 0 keeps it loaded. `status_minutes` (default 10) is how often a long
session prints a status line (step, context, speed, wired memory, swap and
memory pressure); 0 turns it off. After every session, a few lines sum it up:
work (steps, failed tool calls, start-up), tokens (peak context, input with the
share from the prompt cache, output), average speed and memory peaks. The end
of a run adds totals, a table with one row per session and small trend lines
(time, peak context, speed, wired memory, swap) with min, average and max, so
outliers stand out.

Sampling defaults to the model card's recommendation for thinking mode
(`temp` 1.0, `top_p` 0.95, `top_k` 20, `min_p` 0, `presence_penalty` 0,
`repeat_penalty` 1). `sampling` changes them for every profile; a profile's own
values win. Kilo doesn't send sampling parameters, so these are what the model
uses. Changes apply at the next `bonsai start --restart`.

A new name under `profiles` adds a profile, based on `lite`. For example,
`"fast36": { "context": 36864, "kv": "f16", "wired_gb": 12.5 }` trades window
for memory: f16 KV takes 64 KiB per token, so 12K fewer tokens free ~0.8 GB.
bonsai-mac registers new profiles with Kilo the next time you use them, and
restarts a running model server that doesn't serve them yet (unless a task run
is using it). An eval suite can also define profiles for its own runs (see
[evals/](evals/README.md)).

The measurements behind the profiles, and why other settings lost, are in
[docs/measurements.md](docs/measurements.md).

## How it works

For the full story, with diagrams and links into the code, see the
[HTML docs](docs/html/index.html) (start with *Architecture* and *Life of a task run*).

```
 Kilo (TUI or `kilo run`) ──► 127.0.0.1:1235  llama-swap ──► llama-server  (one profile at a time)
        ▲                                                       model: ~/.local/share/bonsai/models
        │ fresh session per task, `--format json` events
 bonsai task ──► reads/normalises .bonsai/state.json, PLAN.md, JOURNAL.jsonl
                 ends sessions that run past their task or fill their context,
                 detects stalls and failures
```

- `bonsai start` generates the llama-swap config from the profile table, so
  nothing has to be kept in sync by hand.
- `bonsai setup` adds a `bonsai` provider to `~/.config/kilo/config.json`, which
  Kilo merges with your own `kilo.json(c)`. Your file is never touched. Setup
  also adds the `bonsai-task` agent and the `/bonsai-next` command.
- Task sessions run through Kilo's own daemon (`kilo daemon`), so any Kilo TUI
  attached to it sees them live.
- A task plan lives in the project's `.bonsai/` folder. Logs and the lock are
  git-ignored there. The agent records progress with `bonsai checkpoint`.

## Security

`bonsai task` and `bonsai eval run` let the agent act **without asking**: every
file edit and shell command it chooses runs automatically. The model can be
steered by anything it reads, such as code comments, READMEs or test output
("prompt injection"). Treat it like running a stranger's script in your project.
What bonsai-mac does about that:

| risk | protection | what remains |
|---|---|---|
| The agent changes or deletes files outside the project | bonsai-mac refuses to auto-approve unless **Kilo's sandbox** is on. `bonsai setup` turns it on. Shell commands and file tools can then write only inside the project (plus Kilo's own state folder and any `sandbox.writable_paths` you add). | Everything inside the project can be changed. Use git and review the diff. |
| The agent plants something that bonsai-mac itself then runs or writes outside the sandbox | bonsai-mac runs git with hooks and `core.fsmonitor` switched off, and stops the run if a session adds git settings that run programs (filters, diff drivers, `core.sshCommand`, includes, …) or points `.git` elsewhere. It refuses to write through symlinks or hard links in `.bonsai/`, and checks before every session that Kilo's sandbox settings for the project (a project `kilo.json` is inside the project) have not changed. | Commits made with `--commit` skip your git hooks. Before running git in the folder yourself, look at what changed in `.git/`. |
| The agent sends data to the internet | Kilo's sandbox blocks network access from commands and tools (`sandbox.network: "deny"`; bonsai-mac refuses `"allow"`). | The model itself runs on your Mac, so nothing leaves through it. |
| The agent reads your secrets (`~/.ssh`, tokens, browser data) | **Not prevented.** Kilo's sandbox restricts writes and network, not reads. | The agent can copy what it reads into project files, logs and commits. Review changes before you push them. For untrusted repositories, use a separate macOS user account (see below). |
| Eval checks run code the agent wrote | Checks run in a separate sandbox (Seatbelt on macOS, bubblewrap on Linux): no network, no access to your home folder, writes only to the run and temp folders, only a short list of environment variables (no tokens from your shell), no terminal, and no clipboard, and no way to start programs outside it (LaunchServices, Apple Events, launchd jobs, the Linux session bus). bonsai-mac tests that sandbox before every use and refuses to run checks if it doesn't hold. | |
| Eval results get published with secrets in them | Run artifacts are scanned for common key and token formats. Hits are flagged in `report.md`, and `eval analyze --model` refuses to send such a run anywhere. | The scanner only knows common formats. Read what you publish. |
| Other programs use the model server | It only listens on `127.0.0.1`, and every request needs a random API key that only your account can read (web pages, even through DNS rebinding, and other users can't). | Programs running as you can read the key. |
| Tampered downloads | The model comes from a pinned commit of the Hugging Face repository and must match a SHA-256 built into bonsai-mac (a file that doesn't match is deleted). `bonsai setup` also checks a model it finds elsewhere, e.g. from LM Studio, once. llama.cpp and llama-swap come from Homebrew, Kilo from npm. | llama-swap comes from its author's own Homebrew tap, not homebrew-core. |
| Eval problems from other people | — | A problem's checks are shell commands. Only run problems you trust. |

`--unsafe-no-sandbox` turns these guards off. Only use it inside a virtual
machine or a throwaway user account.

**Stronger isolation (advanced).** The model needs the Mac's GPU, so it can't
run inside a container or VM. A VM for just the agent would also compete with the
model for the same 16 GB. What closes the read gap is a **separate standard
macOS user account** for agents, at no memory cost. It only helps fully if you
also close your own home folder, though. By default, macOS lets other accounts
into the top level of your home folder and into folders you created there. Only
Apple's own folders (Desktop, Documents, Library, …) are locked.

1. Create a standard user in System Settings → Users & Groups, e.g. `agent`.
2. Close your home folder to other accounts: `chmod 700 ~`. This also blocks
   your `~/Public` folder.
3. Keep the model and its server in your own account (`bonsai start`, or
   `bonsai autostart on`). The agent account reaches it on `127.0.0.1`. As
   `agent`, install Kilo and bonsai-mac and run `bonsai setup --skip-model`. Setup
   reports the model and runtime as missing there, which is expected; it still
   connects Kilo and turns on the sandbox.
4. Keep the projects the agent works on in its own home folder, and copy results
   back with git (push/pull through a remote or a bundle).

This is worth it for untrusted repositories, or when remote mode is on. For
your own code it's usually more friction than benefit; Kilo's sandbox already
blocks writes outside the project and network access.

Kilo's sandbox was tested with bonsai-mac on Linux (bubblewrap): writes outside the
project and network access were blocked, for both `kilo run` and the daemon.
On macOS Kilo uses Seatbelt. See Kilo's
[sandboxing docs](https://kilo.ai/docs/getting-started/settings/sandboxing).

## Troubleshooting

- **The first answer takes minutes.** That is the cold prefill of Kilo's prompt
  (~60 tok/s). Later turns reuse the cache.
- **`loading bonsai-… failed` or `upstream command exited prematurely`.** The model
  process ended or couldn't start. bonsai then shows the end of the server log
  (llama-server's own messages say why), any other run using the server, model
  processes still running and the programs using the most memory. Usually it's
  memory: close browsers and other large apps, or use a smaller profile. A model
  process left over from an earlier server holds memory too: `bonsai stop` ends
  it. After reinstalling bonsai or llama.cpp, a server that was already running may
  refer to files that are gone; `bonsai status` says so, and the next run restarts it
  (or `bonsai start --restart`). The log is `~/Library/Logs/bonsai/server.log`; past 10 MB it moves to
  `server.log.1` and starts again, so at most about 20 MB are kept.
- **The Mac stalls.** The model's memory can't be swapped out. See
  [memory and swap](docs/measurements.md#memory-swap-and-the-crash).
  Check with `bonsai status` and switch to `lite`.
- **`model not found` in Kilo.** The server is not running: `bonsai start`.
- **A task run stopped.** The last lines say why: blocked, two failed sessions,
  no progress, or a limit. `.bonsai/PLAN.md` and `JOURNAL.jsonl` show where it
  is. `bonsai task` resumes it.

## Uninstall

```sh
bonsai uninstall              # asks before removing anything
uv tool uninstall bonsai-mac  # then remove the command itself
```

`bonsai uninstall` stops the server and removes the login item. It also removes
bonsai-mac's settings, state and logs, plus the `bonsai` provider, agent and command
from Kilo's config. It asks separately before deleting the downloaded model
(7.1 GB). A model that came from LM Studio is never touched.

It leaves alone what other tools may still use, and prints how to remove each:
Kilo's sandbox setting (worth keeping), the Homebrew packages, Kilo itself and
the `.bonsai/` plan folders in your projects.

## Development

```sh
python3 -m unittest discover -s tests      # stdlib only, no network or model needed
```

The tests drive the task loop with a fake `kilo` (`tests/fake_kilo.py`) and use
real event streams captured from Kilo (`tests/fixtures/`).

The HTML docs in `docs/html/` (open `docs/html/index.html`) explain the codebase:
background concepts, architecture, a guided walk through a task run, the security
model, how the tests work, recipes, exercises, and a reference generated from the
code. Learning pages are written in `docs/src/`; run `python3 tools/gendocs.py`
after changing them or the code (a test fails if `docs/html/` is out of date).

The pictures in `docs/images/` are SVGs rendered from bonsai-mac's own output by
`tools/screenshots.sh`. The `bonsai task` example (`tools/example_task.py`) is a
made-up session drawn with bonsai-mac's real renderer.

## License

MIT. The bundled `chat_template.jinja` comes from the model repository, with
one change: it maps `high` reasoning effort to `xhigh`.

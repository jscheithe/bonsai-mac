<pre>
         ▄▄█████▄▄
     ▄▄▄█████████████▄
      ▀▀▀█▀▀██▀▀███▀▀   ▄▄▄
            ▀█▄ ▄  ▄▄███████▄        <b>bonsai</b>
  ▄▄████▄     ███▀  ▀▀▀▀▀▀           a 27B coding agent on a 16 GB Mac
 ▀▀▀█████▀▄▄▄██▀
             ██
     ▄▄▄▄▄▄▄▄██▄▄▄▄▄▄▄
      ▀▀███████████▀▀
</pre>

> [!WARNING]
> **AI-generated, vibe-coded project.** Almost all code and documentation here was
> written by AI coding agents (including Claude), steered by a human who tested the
> behaviour but did not review every line. There are automated tests and a security
> design (below), but no independent review or audit. It gives an AI agent
> automatic control over files on your computer. Read [Security](#security) before
> you run long tasks, and use it at your own risk.

**bonsai** runs [Ternary Bonsai 2.5 27B](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF),
a 2-bit 27B model, entirely on an Apple Silicon Mac with 16 GB of memory. It uses
the model with the [Kilo](https://kilo.ai) coding agent. Nothing leaves your machine.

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
uv tool install git+https://github.com/<user>/bonsai
bonsai setup
```

`bonsai setup` installs llama.cpp and llama-swap with Homebrew if they are missing.
It also downloads the 7.1 GB model (and checks its SHA-256), registers the model
and agent with Kilo, and turns on Kilo's sandbox (see [Security](#security)).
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

```
  ── #03  T2  write the token decoder helper ───────────────────── small · ~8% ──
    ∴ The decoder needs to handle ~0 and ~1 and reject any other escape.
    ∴ … 4 more lines
    ∴ I'll add it next to the other static helpers and run make.
    → read  parson.c:1590-1660
    ✎ edit  parson.c
    $ bash  make  ✓
    $ bash  bonsai checkpoint --task T2 --status done --command make --result ok  ✓
    │ T2 done: decoder added at parson.c:1612, make passes.
  ✓ T2 done  6m12s · 5 tools · peak ctx 31.2K/96K · 5.9 t/s  · next T3 · 3/11 done
```

The first session (T0) turns the goal into a plan of small tasks. Each later
session does exactly one task. When the task is done, the runner ends the
session, even if the agent wants to keep going, and starts the next task fresh.
Stop with Ctrl-C at any time and resume with `bonsai task`. From any other
terminal and any directory, `bonsai watch` follows the running task, and
`bonsai watch --tui` shows it live in Kilo's interface.

### Tip: follow long runs from your phone

Kilo's **remote mode** relays sessions to the Kilo app (iOS/Android) and to
app.kilo.ai, so you can follow a long `bonsai task` run, answer questions or
send a follow-up while you're away. Turn it on with `kilo remote`, `/remote`
in a Kilo session, `KILO_REMOTE=1`, or `"remote_control": true` in your Kilo
config ([Kilo blog](https://blog.kilo.ai/p/use-custom-models-on-remote-sessions)).
After a config change, run `kilo daemon restart` so task sessions pick it up.
bonsai notes at the start of a run when remote mode is on.

Know what you're switching on:

- **Your Kilo account becomes a remote control for this Mac.** Anyone signed in
  to it can send instructions to an agent that bonsai lets act without asking.
  Use a strong, unique password (and two-factor sign-in if your account offers
  it), and enable the app lock on your phone.
- **Session content leaves your Mac.** Prompts, the code the agent reads and
  writes, and command output are relayed through Kilo's service. Don't use
  remote mode for code or data that must stay local.
- **The app can start new sessions** in the directory remote mode was started
  from, or in its subfolders. Start `kilo remote` in your project folder, not in
  your home folder.
- Remote sessions still run on your Mac under your Kilo config, so the sandbox
  should still apply. bonsai's tests cover the sandbox locally, but not with
  remote mode. Turn remote mode off when you don't need it.

## Commands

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
| `bonsai clean` | delete the Kilo sessions a task run created |
| `bonsai eval …` | repeatable agent runs: `list`, `new`, `check`, `run`, `report`, `analyze`, see [evals/](evals/README.md) |

Every command has `--help`.

## Profiles

| profile | context | KV cache | memory (wired) | use |
|---|---:|---|---:|---|
| `fast` | 48K | f16 | ~13.3 GB | fastest; close browsers and other big apps |
| `lite` | 48K | q4_0 | ~10.6 GB | default for `bonsai code`; leaves room for a browser |
| `long` | 96K | q4_0 | ~11.6 GB | default for `bonsai task` |
| `max` | 128K | q4_0 | ~12.2 GB | the largest window; unattended runs |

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
  "profiles": { "lite": { "context": 65536 } }
}
```

The measurements behind the profiles, and why other settings lost, are in
[docs/measurements.md](docs/measurements.md).

## How it works

```
 Kilo (TUI or `kilo run`) ──► 127.0.0.1:1235  llama-swap ──► llama-server  (one profile at a time)
        ▲                                                       model: ~/.local/share/bonsai/models
        │ fresh session per task, `--format json` events
 bonsai task ──► reads/normalises .bonsai/state.json, PLAN.md, JOURNAL.jsonl
                 ends sessions that run past their task, detects stalls and failures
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
What bonsai does about that:

| risk | protection | what remains |
|---|---|---|
| The agent changes or deletes files outside the project | bonsai refuses to auto-approve unless **Kilo's sandbox** is on. `bonsai setup` turns it on. Shell commands and file tools can then write only inside the project (plus Kilo's own state folder and any `sandbox.writable_paths` you add). | Everything inside the project can be changed. Use git and review the diff. |
| The agent sends data to the internet | Kilo's sandbox blocks network access from commands and tools (`sandbox.network: "deny"`; bonsai refuses `"allow"`). | The model itself runs on your Mac, so nothing leaves through it. |
| The agent reads your secrets (`~/.ssh`, tokens, browser data) | **Not prevented.** Kilo's sandbox restricts writes and network, not reads. | The agent can copy what it reads into project files, logs and commits. Review changes before you push them. For untrusted repositories, use a separate macOS user account (see below). |
| Eval checks run code the agent wrote | Checks run in a separate sandbox (Seatbelt on macOS, bubblewrap on Linux): no network, no access to your home folder, writes only to the run and temp folders. bonsai tests that sandbox before every use and refuses to run checks if it doesn't hold. | |
| Eval results get published with secrets in them | Run artifacts are scanned for common key and token formats. Hits are flagged in `report.md`, and `eval analyze --model` refuses to send such a run anywhere. | The scanner only knows common formats. Read what you publish. |
| Other programs use the model server | It only listens on `127.0.0.1`. | It has no password, so any program on your Mac (and, in theory, a malicious web page through DNS rebinding) can use the model and read its request log. Run `bonsai stop` when you don't need it. |
| Tampered downloads | The model download is checked against the SHA-256 that Hugging Face publishes. llama.cpp and llama-swap come from Homebrew, Kilo from npm. | llama-swap comes from its author's own Homebrew tap, not homebrew-core. |
| Eval tasks from other people | — | A task's checks are shell commands. Only run tasks you trust. |

`--unsafe-no-sandbox` turns these guards off. Only use it inside a virtual
machine or a throwaway user account.

**Stronger isolation.** The model needs the Mac's GPU, so it can't run inside a
container or VM. A VM for just the agent would also compete with the model for
the same 16 GB. The cheap option is a **separate standard macOS user account**
for running agents on code you don't trust. Your own files (`~/.ssh`,
`~/Documents`, browser data) are then off limits to it by normal file
permissions, at no memory cost.

Kilo's sandbox was tested with bonsai on Linux (bubblewrap): writes outside the
project and network access were blocked, for both `kilo run` and the daemon.
On macOS Kilo uses Seatbelt. See Kilo's
[sandboxing docs](https://kilo.ai/docs/getting-started/settings/sandboxing).

## Troubleshooting

- **The first answer takes minutes.** That is the cold prefill of Kilo's prompt
  (~60 tok/s). Later turns reuse the cache.
- **`loading bonsai-… failed`.** Usually not enough free memory. Close browsers
  and other large apps, or use a smaller profile. The server log is in
  `~/Library/Logs/bonsai/server.log`.
- **The Mac stalls.** The model's memory can't be swapped out. See
  [memory and swap](docs/measurements.md#memory-swap-and-the-crash).
  Check with `bonsai status` and switch to `lite`.
- **`model not found` in Kilo.** The server is not running: `bonsai start`.
- **A task run stopped.** The last lines say why: blocked, two failed sessions,
  no progress, or a limit. `.bonsai/PLAN.md` and `JOURNAL.jsonl` show where it
  is. `bonsai task` resumes it.

## Development

```sh
python3 -m unittest discover -s tests      # stdlib only, no network or model needed
```

The tests drive the task loop with a fake `kilo` (`tests/fake_kilo.py`) and use
real event streams captured from Kilo (`tests/fixtures/`).

## License

MIT. The bundled `chat_template.jinja` comes from the model repository, with
one change: it maps `high` reasoning effort to `xhigh`.

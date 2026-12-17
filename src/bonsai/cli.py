"""Command line entry point."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__, kilo, server, ui
from . import config as cfg
from .clihelp import ARGV, help_lines, incomplete_lines, name_rows
from .config import Settings
from .plan import Plan, PlanError

COMMANDS = [
    ("Work", [
        ("setup", "install the runtime, the model and an agent (Pi or Kilo)"),
        ("code [dir]", "open the agent on the local model in a project"),
        ('task ["goal"]', "work through a big job, one small task per session; alone: resume"),
        ('steer "message"', "tell the working agent something, without stopping it"),
        ("watch", "follow the running task, from any terminal"),
        ("status", "server, loaded model, memory, the task here"),
    ]),
    ("Evaluate", [
        ("eval list", "the problems and suites, and what their runs scored"),
        ("eval run <suite>", "run real problems unattended, scored by hidden tests"),
        ("eval report|analyze|share", "write a pass's report, have a model analyse it, share it"),
    ]),
    ("Model", [
        ("model [name]", "the models (Bonsai, Qwen4), or choose the one to use"),
        ("profile [add|edit|…]", "its profiles: lite, fast, long, max; your own"),
        ("bench [profile…]", "speed and memory of each profile on this Mac"),
        ("start [profile]", "start the server (code and task start it themselves)"),
        ("stop", "stop the server and free the memory"),
    ]),
    ("More", [
        ("completion zsh|bash", "tab completion for your shell (setup offers it)"),
        ("uninstall", "remove what setup installed (asks first)"),
    ]),
]

EXAMPLES = [     # each note goes above its command, as a shell comment: a long goal doesn't push it aside
    ("bonsai code", "use the agent in this folder for quick changes"),
    ('bonsai task "Add JSON Pointer to parson.c; make test must pass"',
     "hand it a big job: it plans, then works task by task"),
    ("bonsai eval run 16g-defaults", "measure the agent on real coding problems, overnight"),
]


def print_help() -> None:
    ui.logo([
        f"{ui.style('bonsai', 'leaf', 'bold')} {ui.muted(__version__)}",
        "",
        "Ternary Bonsai 2.5 27B on your Mac,",
        "driven by the Pi or Kilo coding agent.",
        "",
        ui.muted("local · private · 16 GB is enough"),
    ])
    for section, rows in COMMANDS:
        ui.say(f"  {ui.style(section, 'trunk')}")
        for line in name_rows([(ui.accent(name), desc) for name, desc in rows]):
            ui.say(line)
        ui.say("")
    ui.say(f"  {ui.style('Examples', 'trunk')}")
    for cmd, note in EXAMPLES:
        ui.say(f"    {ui.muted('# ' + note)}")
        ui.say(f"    {ui.accent(cmd)}")
    ui.say("")
    ui.say(f"  {ui.muted('Details:')} {ui.accent('bonsai <command> --help')}")
    ui.say("")


# --------------------------------------------------------------------------
# Commands

def cmd_setup(a, s: Settings) -> int:
    from .install import setup
    return setup(assume_yes=a.yes, model_dir=a.model_dir or "", skip_model=a.skip_model,
                 harness=a.harness or "", model=a.model or "", download=tuple(a.download or ()))


def cmd_uninstall(a, s: Settings) -> int:
    from .install import uninstall
    return uninstall(assume_yes=a.yes, keep_model=a.keep_model)


def cmd_start(a, s: Settings) -> int:
    if a.only:
        s.profile(a.only)  # validate early
    mode = server.current_mode()
    want = a.only or "all"
    if server.is_up(s):
        # A plain `bonsai start` never restarts: that could cut off a running task.
        if a.restart or (a.only and mode != want):
            if _server_in_use(a.yes, "restarting the server"):
                return 1
            with ui.Spinner("stopping the running server") as sp:
                server.stop(s)
                sp.update(text="stopped the running server")
        else:
            ui.ok(f"server already running on {s.base_url} "
                  f"{ui.muted('(' + ('pinned to ' + mode if mode not in (None, 'all') else 'all profiles') + ')')}")
            mode = None
    if not server.is_up(s):
        if kilo.provider_installed():           # Kilo needs the server's current address and key
            from .preflight import sync_kilo_profiles
            sync_kilo_profiles(s)
        with ui.Spinner("starting the model server") as sp:
            try:
                pid = server.start_detached(s, a.only)
            except server.ServerError as exc:
                sp.failed(str(exc))
                return 1
            pinned = f"pinned to {a.only}" if a.only else "all profiles, loaded on demand"
            sp.update(text=f"server on {s.base_url} {ui.muted(f'({pinned}, pid {pid})')}")
    target = a.profile or a.only
    if target:
        from .preflight import ensure_server
        ensure_server(s, s.profile(target))
    else:
        ui.hint(f"models load on first use; preload one with: bonsai start {s.default_profile}")
    return 0


def _server_in_use(assume_yes: bool, what: str) -> bool:
    """True if a run uses the local model and the user doesn't want to cut it off."""
    from .runners import local_runs
    users = local_runs()
    if not users:
        return False
    ui.warn(f"a bonsai task is running on the local model ({ui.home_path(users[0]['project'])}"
            + (f" and {len(users) - 1} more" if len(users) > 1 else "") + f"); {what} ends its current session")
    if ui.confirm(f"{what[:1].upper() + what[1:]} anyway?", assume_yes=assume_yes):
        return False
    ui.info("left the server running" + ("" if sys.stdin.isatty() else " (-y does it without asking)"))
    return True


def cmd_stop(a, s: Settings) -> int:
    if server.is_up(s) and _server_in_use(a.yes, "stopping the server"):
        return 1
    with ui.Spinner("stopping the model server") as sp:
        stopped = server.stop(s)
        sp.update(text="server stopped; model memory freed" if stopped else "server was not running")
    _stop_kilo_daemon()
    return 0


def _stop_kilo_daemon() -> None:
    """Kilo's daemon keeps task sessions for `bonsai watch --tui` and holds ~0.6 GB. Task
    runs start it; `stop` ends it too, unless a running task's sessions live in it."""
    from . import runners
    k = cfg.find_kilo()
    status = kilo.daemon_status(k) if k else None
    if not (status and status.get("running")):
        return
    users = [r for r in runners.running_tasks() if r.get("daemon", True)]
    if users:
        ui.hint(f"Kilo's daemon keeps running: a bonsai task uses it ({ui.home_path(users[0]['project'])})")
        return
    with ui.Spinner("stopping Kilo's daemon") as sp:
        stopped = kilo.stop_daemon(k)
        sp.update(text="Kilo's daemon stopped (task runs start it again)" if stopped
                  else "Kilo's daemon is still running (kilo daemon stop)")


def _plan_line(directory: Path) -> str | None:
    plan = Plan(directory)
    if not plan.exists():
        return None
    try:
        state = plan.load()
    except PlanError as exc:
        return ui.error_text(str(exc))
    done, total = Plan.counts(state)
    nxt = Plan.next_task(state)
    status = Plan.overall_status(state)
    owner = plan.lock_owner()
    bits = [f"{ui.num(done)}/{ui.num(total)} done", status]
    if nxt and status != "done":
        bits.append(f"next {nxt.id}")
    bits.append(ui.leaf(f"runner active (pid {owner})") if owner else ui.muted("runner idle"))
    return f" {ui.DOT} ".join(bits)


def cmd_status(a, s: Settings) -> int:
    lines = [f"{ui.style('bonsai', 'leaf', 'bold')} {ui.muted(__version__)}", ""]
    rows: list[tuple[str, str]] = []
    up = server.is_up(s)
    if up:
        mode = server.current_mode()
        pid = server.server_pid(s)
        detail = "pinned to " + mode if mode not in (None, "all") else "all profiles"
        rows.append(("server", f"{ui.leaf('●')} {s.base_url} {ui.muted(f'({detail}' + (f', pid {pid})' if pid else ')'))}"))
        gone = server.missing_files()
        if gone:
            rows.append(("problem", ui.error_text(f"refers to {ui.home_path(gone[0])}, which is gone; new models "
                                                  "won't start") + " " + ui.muted("· bonsai start --restart")))
        running = server.running_models(s)
        rows.append(("loaded", ", ".join(f"{r.get('model')} {ui.muted('(' + str(r.get('state')) + ')')}"
                                         for r in running) or ui.muted("nothing (loads on first request)")))
    else:
        rows.append(("server", f"{ui.faint('○')} stopped {ui.muted('· bonsai start')}"))
    mem = server.memory()
    if mem:
        pressure = {"warn": ui.warn_text("warn"), "critical": ui.error_text("critical")}.get(mem.pressure, mem.pressure)
        rows.append(("memory", f"{ui.gib(mem.wired)} wired {ui.DOT} {ui.gib(mem.free)} available {ui.DOT} "
                               f"swap {ui.gib(mem.swap_used)}" + (f" {ui.DOT} pressure {pressure}" if pressure else "")))
    rows.append(("harness", _harness_line(s)))
    from .runners import active_project
    here, running = Path.cwd(), active_project()
    plan = _plan_line(here)
    if plan:
        rows.append(("task", plan))
    pad = max(len(k) for k, _ in rows + [("running", "")])
    if running and running != here.resolve():
        # the path on its own line (its middle goes if need be), the plan's progress below it
        rows.append(("running", ui.short_path(running, ui.logo_room() - pad - 2)))
        line = _plan_line(running)
        if line:
            rows.append(("", line))
    lines += [f"{ui.muted(k.ljust(pad))}  {v}" for k, v in rows]
    ui.logo(lines)
    return 0


def _harness_line(s: Settings) -> str:
    """`pi (used) · kilo`: the installed harnesses, the one runs use first."""
    from . import harness as harnesses
    try:
        chosen = harnesses.choose(None, s)
    except harnesses.HarnessError:
        return ui.error_text("none installed") + " " + ui.muted("· bonsai setup installs Pi")
    bits = []
    for h in sorted(harnesses.installed(), key=lambda h: h is not chosen):
        text = ui.leaf(h.name) if h is chosen else h.name
        why = h.problem()
        if why:
            text += " " + ui.warn_text("(not set up · bonsai setup)")
        elif h is chosen:
            text += " " + ui.muted("(used" + ("" if s.harness == harnesses.AUTO else ", from config.json") + ")")
        bits.append(text)
    if not chosen.installed():
        bits.insert(0, ui.error_text(f"{chosen.name} (config.json) is not installed"))
    return f" {ui.DOT} ".join(bits)


def cmd_profiles(a, s: Settings) -> int:
    from . import harness as harnesses
    try:
        h = harnesses.choose(None, s)
    except harnesses.HarnessError:
        h = harnesses.get("pi")
    ui.title(f"Profiles of {s.family.name}")
    others = {p.name for key in cfg.FAMILIES if key != s.model for p in s.model_profiles(key)}
    listed = [p for p in s.profiles.values() if p.name not in others]
    cells, uses = [], []

    def resolved(name: str) -> str:
        try:
            return s.resolve(name)
        except cfg.ConfigError:
            return name
    for p in listed:
        tags = []
        if p.name == resolved(s.default_profile):
            tags.append("code")
        if p.name == resolved(s.task_profile_for(h.name)):
            tags.append("task")
        mine = p.family == s.model and p.short in cfg.CATEGORIES    # -p fast picks it
        cells.append([p.short if mine else p.name, ui.ctx(p.context), p.kv, f"~{p.wired_gb:.1f} GB", p.decode, ui.tokens(h.room(p))])
        uses.append(("experimental; " if p.experimental else "") + (p.runs_on + "; " if p.runs_on else "") + p.use
                    + ("\u00a0←\u00a0" + ",\u00a0".join(tags) if tags else ""))   # the tag stays in one piece
    # the "use" column gets what is left of the terminal and wraps once; in a narrow
    # terminal it goes on a line of its own under the row
    heads = ["name", "context", "KV", "wired", "decode", "room"]
    room = ui.width() - 4 - sum(max(len(h), *(len(c[i]) for c in cells)) + 2 for i, h in enumerate(heads))

    def styled(line: str) -> str:
        line = line.replace("experimental;", ui.warn_text("experimental") + ";", 1)
        at = line.find("←")
        return (line[:at] + ui.leaf(line[at:]) if at >= 0 else line).replace("\u00a0", " ")

    narrow = room < 30
    rows = []
    for row, use in zip(cells, uses):
        lines = ui.wrap(use, ui.width() - 10 if narrow else room) or [""]
        if len(lines) > 2:
            lines = [lines[0], ui.shorten(" ".join(lines[1:]), ui.width() - 10 if narrow else room)]
        if narrow:
            rows += [[ui.accent(row[0]), *row[1:]], *(" " * 6 + styled(l) for l in lines)]
            continue
        rows.append([ui.accent(row[0]), *row[1:], styled(lines[0])])
        rows += [[""] * len(heads) + [styled(l)] for l in lines[1:]]
    ui.table(heads + ([] if narrow else ["use"]), rows, align="lrlrlrl", indent=4)
    ui.say("")
    ui.hint("wired: with the model loaded, on a 16 GB M1 Pro; keep it under ~13 GB")
    ui.hint(f"room:  what a task session has for its work with {h.title}, whose prompt takes "
            f"~{h.prompt_tokens // 1000}K")
    ui.hint("measure on your Mac: bonsai bench · your own: bonsai profile add")
    for key in cfg.FAMILIES:
        if key != s.model:
            ui.hint(f"{cfg.FAMILIES[key].name}: bonsai model {key}, or once: -p {key}:fast")
    ui.say("")
    return 0


def cmd_model(a, s: Settings) -> int:
    from .install import needed_models
    if a.name and a.name != s.model:
        s.model = a.name
        s.save()
        ui.ok(f"model {ui.accent(s.family.name)}: -p lite, fast, long and max mean its profiles now "
              + ui.muted(f"({ui.home_path(Settings.path())})"))
    ui.title("Models")
    rows = []
    for key, fam in cfg.FAMILIES.items():
        files = list(dict.fromkeys(p.model for p in s.model_profiles(key)))
        here = all(cfg.find_model(s, k) for k in files)
        size = ui.size(sum(cfg.MODELS[k].total_size for k in files))
        rows.append([ui.accent(key) + (" " + ui.leaf("←") if key == s.model else ""), fam.name,
                     "downloaded" if here else f"not downloaded ({size})", fam.about])
    ui.table(["model", "name", "files", ""], rows, align="llll", indent=4)
    ui.say("")
    if not all(cfg.find_model(s, k) for k in needed_models(s)):
        ui.hint("download it: bonsai setup")
    ui.hint("choose one: bonsai model NAME · its profiles: bonsai profile · once: -p qwen4:fast")
    ui.say("")
    return 0


def cmd_profile(a, s: Settings) -> int:
    from . import profileedit
    if not a.profile_cmd:
        return cmd_profiles(a, s)
    if a.profile_cmd == "add":
        return profileedit.add(s, a.name, a.base or "")
    if a.profile_cmd == "edit":
        return profileedit.edit(s, a.profile)
    if a.profile_cmd == "remove":
        return profileedit.remove(s, a.profile)
    return profileedit.reset(s, a.profile)


def cmd_code(a, s: Settings) -> int:
    from . import harness as harnesses
    from .preflight import ensure_target, is_local, resolve_target
    from .sandbox import SandboxError
    try:
        h = harnesses.choose(a.harness, s, local=is_local(s, a.model or ""))
    except harnesses.HarnessError as exc:
        ui.fail(str(exc))
        return 2
    h.require()
    target = resolve_target(s, cfg.find_kilo(), a.profile or "", a.model or "", default_profile=s.default_profile)
    if h.supports(target):
        ui.fail(h.supports(target))
        return 2
    directory = Path(a.dir).expanduser().resolve()
    if not directory.is_dir():
        ui.fail(f"no directory {ui.home_path(directory)}")
        return 2
    if h.name == "kilo":
        if a.variant:
            ui.hint("Kilo's TUI has no --effort; choose the reasoning effort there")
        if a.unsafe_no_sandbox:
            ui.hint("--unsafe-no-sandbox is for Pi; Kilo's TUI asks before it acts")
        ensure_target(s, target)                # also brings Kilo's provider up to date
    else:
        if not harnesses.require_pi_sandbox(directory, s, a.unsafe_no_sandbox, kind="code"):
            return 1
        ensure_target(s, target, sync_kilo=False)
    try:
        launch = h.code(directory, s, target, variant=a.variant or "", unsafe=a.unsafe_no_sandbox,
                        extra=a.extra_args)
    except (harnesses.HarnessError, SandboxError) as exc:
        ui.fail(str(exc))
        return 1
    ui.info(f"opening {h.title} with {target.profile.tag if target.profile else target.model_ref} in {ui.home_path(directory)}")
    if h.name == "pi" and not a.unsafe_no_sandbox:
        ui.hint("Pi acts without asking; its sandbox keeps writes in this folder and the network local")
    sys.stdout.flush()
    if launch.cwd:
        os.chdir(launch.cwd)
    if launch.env is None:
        os.execv(launch.argv[0], launch.argv)
    else:
        os.execve(launch.argv[0], launch.argv, launch.env)
    return 1   # only reached if exec could not replace this process


def _local_model(a) -> None:
    """`-m qwen4` on code, task and eval run: that local model, for this command alone, as
    BONSAI_MODEL=qwen4 would choose it (never saved; runs it starts inherit it). A cloud
    model's id names its provider (anthropic/…), a local model's never does."""
    if getattr(a, "model", None) not in cfg.FAMILIES:
        return
    if a.func in (cmd_code, cmd_task) or (a.func is cmd_eval and getattr(a, "eval_cmd", "") == "run"):
        os.environ["BONSAI_MODEL"] = a.local_model = a.model
        a.model = None


def cmd_task(a, s: Settings) -> int:
    from .task import TaskOptions, run_task
    opts = TaskOptions(
        directory=Path(a.dir).expanduser(), goal=" ".join(a.goal).strip(), restart=a.restart,
        profile=a.profile or "", model=a.model or "", harness=a.harness or "",
        variant=a.variant, max_iter=a.max_iter,
        max_minutes=a.max_minutes,
        commit=a.commit, verbose=a.verbose,
        unsafe_no_sandbox=a.unsafe_no_sandbox, assume_yes=a.yes,
    )
    if opts.goal.startswith("@") and Path(opts.goal[1:]).expanduser().is_file():
        opts.goal = Path(opts.goal[1:]).expanduser().read_text().strip()
    elif opts.goal.lower() in TASK_LOOKALIKES:
        # `bonsai task list` would otherwise start a plan whose whole goal is "list".
        ui.fail(f"'{opts.goal}' looks like a command, not a goal")
        ui.hint("resume the plan here:  bonsai task        status:  bonsai status        follow:  bonsai watch")
        ui.hint('a one-word goal needs more words: bonsai task "describe what to build and how to check it"')
        return 2
    return run_task(opts, s)


TASK_LOOKALIKES = {"list", "ls", "status", "resume", "continue", "watch", "clean", "stop", "start", "help",
                   "show", "log", "logs", "restart", "new", "next", "done", "abort", "cancel", "run", "plan"}


def cmd_watch(a, s: Settings) -> int:
    from .watch import watch, watch_target
    if a.tui and a.verbose:
        ui.hint("--verbose is for the terminal view; --tui opens Kilo's own UI")
    return watch(watch_target(a.dir), s, tui=a.tui, replay=a.lines, follow=not a.dir, verbose=a.verbose)


def cmd_steer(a, s: Settings) -> int:
    from . import steer
    from .watch import harness_of, runner_of, watch_target
    project = watch_target(a.dir)
    run = runner_of(project)
    if run is None:
        ui.fail(f"no task or eval run is going on in {ui.home_path(project)}")
        ui.hint("bonsai status shows what runs; steer one elsewhere with -d <project>")
        return 1
    project = Path(run["project"])
    harness = run.get("harness") or harness_of(project) or "kilo"
    if harness != "pi":
        ui.fail("this run uses Kilo, which takes steering in its own view")
        ui.hint("type it there: bonsai watch --tui")
        return 1
    message = " ".join(a.message).strip()
    if message == "-":
        message = sys.stdin.read().strip()
    if not message:
        ui.fail('say what the agent should know: bonsai steer "use the existing helper in util.c"')
        return 2
    if len(message) > steer.MAX_CHARS:
        ui.warn(f"long message: only the first {steer.MAX_CHARS} characters go to the agent")
    steer.send(project, message)
    ui.ok(f"sent; the agent gets it after its current tool call {ui.muted('(follow it: bonsai watch)')}")
    return 0


def cmd_checkpoint(a, s: Settings) -> int:
    plan = Plan(Path(a.dir).expanduser())
    try:
        print(plan.checkpoint(task_id=a.task, next_action=a.next, done=a.done, remaining=a.remaining,
                              files=a.files, command=a.command, result=a.result,
                              read_ranges=a.read_ranges, status=a.status))
    except PlanError as exc:
        print(f"bonsai checkpoint: {exc}", file=sys.stderr)
        return 1
    return 0


def cmd_bench(a, s: Settings) -> int:
    from . import bench
    if server.is_up(s) and _server_in_use(a.yes, "benchmarking unloads the model, which"):
        return 1
    sizes = [int(x) for x in a.sizes.split(",") if x.strip()]
    return bench.run(s, a.profiles, sizes, a.max_tokens)


def cmd_eval(a, s: Settings) -> int:
    from .evals import analyze, authoring, clean, collection, share, suites
    from .evals.collection import EvalError
    unsafe = bool(getattr(a, "unsafe_no_sandbox", False))
    try:
        if a.evals:
            root = Path(a.evals).resolve()
        elif a.eval_cmd == "new":
            try:
                root = collection.find_root()
            except EvalError:
                root = Path.cwd() / "evals"  # first problem: start a collection here
        else:
            try:
                root = collection.find_root()
            except EvalError:
                collection.no_collection()
                return 1 if a.eval_cmd else 0
        if not a.eval_cmd:
            return collection.overview(root, s)
        if a.eval_cmd == "list":
            is_suite = bool(a.name) and suites.exists(root, a.name)
            if a.pass_ref and not is_suite:
                raise EvalError("--pass goes with a suite: bonsai eval list <suite> --pass <pass>")
            if not a.name:
                return collection.list_runs(root, s)
            is_problem = a.name in collection.problem_names(root)
            if is_suite and is_problem:
                raise EvalError(f"`{a.name}` is both a problem and a suite; rename one of them")
            if is_suite:
                return suites.list_suite(root, a.name, s, pass_ref=a.pass_ref or "")
            if is_problem:
                from .evals import info
                return info.problem_info(root, a.name, s)
            raise EvalError(f"no problem or suite `{a.name}`; see: bonsai eval list")
        if a.eval_cmd == "new":
            return authoring.new_problem(root, a.name, a.repo, a.commit, a.description)
        if a.eval_cmd == "check":
            return authoring.check_problem(root, a.problem, a.against or "", unsafe=unsafe)
        if a.eval_cmd == "run":
            return _eval_run(a, s, root, unsafe)
        if a.eval_cmd == "report":
            return _eval_report(a, s, root, unsafe)
        if a.eval_cmd == "clean":
            if a.repos:
                if a.force:
                    raise EvalError("--force goes with deleting runs, not with --repos")
                return clean.clean_repos(root, a.runs, assume_yes=a.yes)
            return clean.clean(root, a.runs, force=a.force, assume_yes=a.yes)
        if a.eval_cmd == "analyze":
            if not a.all and not a.runs:
                for line in incomplete_lines(_subparser("eval", "analyze")):
                    ui.say(line)
                return 2
            return analyze.analyze_many(root, a.runs, model=a.model or "", allow_secrets=a.allow_secrets,
                                        every=a.all, redo=a.force, assume_yes=a.yes, verbose=a.verbose,
                                        harness=a.harness or "")
        if a.eval_cmd == "share":
            return share.share(root, a.runs, dry_run=a.dry_run, assume_yes=a.yes, force=a.force)
    except EvalError as exc:
        ui.fail(str(exc))
        return 1
    return 2


def _eval_report(a, s: Settings, root: Path, unsafe: bool) -> int:
    """`bonsai eval report [run|suite]`: one run, a suite's pass, or every finished run without
    a report; each also rewrites the page of every run (runs/README.md)."""
    from .evals import report, suites, summary
    from .evals.collection import EvalError
    if a.run and suites.exists(root, a.run):
        from .evals import suitereport
        rc = suitereport.write(root, a.run, s, run_ref=a.pass_ref or "")
    elif a.pass_ref:
        raise EvalError(f"--pass goes with a suite; `{a.run or ''}` is not one (see `bonsai eval list`)")
    elif a.force and a.run:
        raise EvalError("--force goes with reporting every run (a named run is always reported again)")
    elif a.run:
        rc = report.report_cmd(root, a.run, unsafe=unsafe)
    else:
        rc = report.report_all(root, force=a.force, unsafe=unsafe)
    return summary.write(root) or rc


PROBLEM_OPTIONS = (("mode", "--mode"), ("profile", "-p"), ("model", "-m"), ("variant", "--effort"),
                   ("max_minutes", "--max-minutes"), ("no_compact", "--no-compact"))


def _eval_run(a, s: Settings, root: Path, unsafe: bool) -> int:
    """`bonsai eval run NAME…`: a problem once, or a suite's next pass (or the one it stopped in).
    Several names run one after another, all checked before the first starts. Ctrl-C (130)
    stops the rest; a failed one doesn't, so a night's queue keeps going."""
    from .evals import collection, run, suites
    from .evals.collection import EvalError
    from .proc import keep_awake
    names = list(dict.fromkeys(a.name))     # a name given twice runs once
    problems = set(collection.problem_names(root))
    kinds = {}
    for name in names:
        is_suite, is_problem = suites.exists(root, name), name in problems
        if is_suite and is_problem:
            raise EvalError(f"`{name}` is both a problem and a suite; rename one of them")
        if not is_suite and not is_problem:
            raise EvalError(f"no problem or suite `{name}`; see: bonsai eval list")
        kinds[name] = "suite" if is_suite else "problem"
    given = [flag for dest, flag in PROBLEM_OPTIONS if getattr(a, dest) is not None]
    for name in names:
        if kinds[name] == "suite" and given:
            raise EvalError(f"{', '.join(given)}: a suite's lines set these; edit "
                            f"{ui.home_path(suites.suites_dir(root) / (name + '.txt'))}"
                            + ("; run its problems with their options as a separate command" if len(names) > 1 else ""))
        if kinds[name] == "problem" and (a.new or a.pass_ref):
            raise EvalError(f"--new and --pass are for suites; `{name}` is a problem")
    if a.pass_ref and len(names) > 1:
        raise EvalError("--pass names one suite's pass: give that suite alone")

    def one(name: str, assume_yes: bool) -> int:
        if kinds[name] == "suite":
            return suites.run(root, name, s, list_only=a.dry_run, assume_yes=assume_yes, unsafe=unsafe,
                              harness=a.harness or "", fresh=a.new, run_ref=a.pass_ref or "", verbose=a.verbose,
                              model_flag=getattr(a, "local_model", ""))
        return run.run(root, name, s, mode=a.mode or "multi", profile_name=a.profile or "",
                       variant=a.variant or "high", dry_run=a.dry_run, model=a.model or "",
                       max_minutes=a.max_minutes or 0, unsafe=unsafe, harness=a.harness or "", verbose=a.verbose,
                       no_compact=bool(a.no_compact))

    if len(names) == 1:
        return one(names[0], a.yes)
    # Ask once, before the first: a question between two suites would stop the queue overnight.
    listed = ", then ".join(f"{kinds[n]} {n}" for n in names)
    cloud = [n for n in names if kinds[n] == "suite" and suites.has_cloud_lines(root, n, s)]
    if cloud and not a.dry_run and not a.yes and not sys.stdin.isatty():
        raise EvalError(f"{', '.join(cloud)}: cloud runs cost money; start with -y to confirm")
    question = f"Run {listed}?" + (f" The cloud runs of {', '.join(cloud)} cost money." if cloud else "")
    if not a.dry_run and sys.stdin.isatty() and not ui.confirm(question, default=not cloud, assume_yes=a.yes):
        return 0
    results = []
    # One caffeinate for the whole queue: each suite releases its own when it ends, and a Mac
    # idle for hours sleeps in the seconds before the next one takes it. Then the next suite
    # ran only in the Mac's short maintenance wakes (16g-prismml after 16g-qwen4, 2026-12-15).
    caffeinate = keep_awake() if not a.dry_run else None
    try:
        for i, name in enumerate(names, 1):
            ui.say("")
            ui.say(ui.rule(f"{ui.style(f'{i}/{len(names)}', 'leaf', 'bold')}  {kinds[name]} {name}"))
            rc = one(name, True)
            results.append((name, rc))
            if rc == 130:
                break
    finally:
        if caffeinate:
            caffeinate.terminate()
    if not a.dry_run:
        ui.say("")
        for name, rc in results:
            (ui.ok if rc == 0 else ui.warn)(f"{kinds[name]} {name}: " + (
                "done" if rc == 0 else "stopped (Ctrl-C)" if rc == 130 else f"exit {rc}, see above"))
        for name in names[len(results):]:
            ui.hint(f"not started: {kinds[name]} {name}")
    return 130 if results[-1][1] == 130 else max(rc for _, rc in results)


def cmd_completion(a, s: Settings) -> int:
    from .completion import SCRIPTS
    print(SCRIPTS[a.shell], end="")
    return 0


def cmd_version(a, s: Settings) -> int:
    print(f"bonsai {__version__}")
    return 0


# --------------------------------------------------------------------------
# Parser

class _Parser(argparse.ArgumentParser):
    def error(self, message):
        if message.startswith("the following arguments are required"):
            # Something missing: show what to give (the choices, where bonsai knows them)
            # and how, instead of an error that sends you to --help.
            for line in incomplete_lines(self):
                ui.say(line)
            raise SystemExit(2)
        ui.fail(message)
        ui.hint(f"see: {self.prog} --help")
        raise SystemExit(2)

    def print_help(self, file=None):
        for line in help_lines(self):
            ui.say(line)


# Options several commands share, described the same way everywhere
PROFILE_HELP = ("local profile: lite, fast, long or max of the chosen model (bonsai model), model:profile "
                "such as qwen4:fast, or a name from `bonsai profile` (default: {key} in config.json, "
                "normally `{default}`)")
MODEL_HELP = ("the model: " + " or ".join(cfg.FAMILIES) + " for this command (default: `bonsai model`), "
              "or a cloud model through Kilo, e.g. anthropic/claude-sonnet-4-5 (see `kilo models`)")
EFFORT_HELP = "reasoning effort, e.g. low, medium or high (default high)"
HARNESS_HELP = "the agent (default: config.json's \"harness\", else Pi if installed)"
UNSAFE_HELP = "run without the harness's sandbox and the check sandbox (only in a VM or a throwaway account)"


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="bonsai", add_help=False)
    p.add_argument("-h", "--help", action="store_true")
    p.add_argument("-V", "--version", action="store_true")
    sub = p.add_subparsers(dest="command", parser_class=_Parser)

    def add(name, func, help_text, **kw):
        sp = sub.add_parser(name, help=help_text, description=help_text, **kw)
        sp.set_defaults(func=func)
        return sp

    sp = add("setup", cmd_setup, "Install the runtime, the model and an agent harness (safe to rerun).")
    sp.add_argument("-y", "--yes", action="store_true", help="answer yes to every question")
    sp.add_argument("--model-dir", help="the folder to look for models in and download them to; remembered "
                    "(default ~/.local/share/bonsai/models)")
    sp.add_argument("--skip-model", action="store_true", help="do not download the model")
    sp.add_argument("--harness", choices=("pi", "kilo"),
                    help="the agent bonsai uses (default: asks, recommending Pi; installs it if missing)")
    sp.add_argument("--model", choices=list(cfg.FAMILIES),
                    help="the model to set up and use from now on (as `bonsai model NAME`): "
                         + ", ".join(f"{k} ({f.about})" for k, f in cfg.FAMILIES.items()))
    sp.add_argument("--download", choices=list(cfg.MODELS), metavar="FILE", action="append",
                    help="also download this file (and what it runs on) for profiles and suites that name "
                         "it, such as bonsai (Q2_0) or bonsai-pq2; repeatable")

    sp = add("model", cmd_model, "Show the models, or choose the one `-p lite`, `fast`, `long` and `max` "
             "mean from now on.")
    sp.add_argument("name", nargs="?", choices=list(cfg.FAMILIES), help="the model to use")

    sp = add("uninstall", cmd_uninstall, "Remove bonsai's server, config, Kilo integration and (if you agree) the model.")
    sp.add_argument("-y", "--yes", action="store_true", help="answer yes to every question")
    sp.add_argument("--keep-model", action="store_true", help="keep the downloaded model")

    sp = add("start", cmd_start, "Start the model server. Profiles load on first use; name one to load it now.")
    sp.add_argument("profile", nargs="?", help="profile to load right away (see `bonsai profile`)")
    sp.add_argument("--pin", dest="only", metavar="PROFILE",
                    help="serve only this profile, so no other request can swap it out (good for long runs)")
    sp.add_argument("--restart", action="store_true", help="restart if already running")
    sp.add_argument("-y", "--yes", action="store_true", help="restart even if a running task uses the server")

    sp = add("stop", cmd_stop, "Stop the server and unload the model.")
    sp.add_argument("-y", "--yes", action="store_true", help="stop even if a running task uses the server")
    add("status", cmd_status, "Show the server, loaded model, memory and the task in this directory.")
    sp = add("profile", cmd_profile, "List the profiles (context size, KV cache, memory, speed), or add, change "
             "or remove your own in config.json, one value at a time.")
    psub = sp.add_subparsers(dest="profile_cmd", parser_class=_Parser)
    e = psub.add_parser("add", help="a new profile, starting from another one's values",
                        epilog="examples:\n  bonsai profile add fast36             # asks for each value, lite's in brackets\n"
                               "  bonsai profile add big --from long    # starting from long's values",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    e.add_argument("name", help="its name: lower-case letters, digits and dashes")
    e.add_argument("--from", dest="base", metavar="PROFILE", help="the profile to start from (default: lite)")
    e = psub.add_parser("edit", help="change a profile's values (a built-in one too: only the changes are kept)")
    e.add_argument("profile", help="the profile (see `bonsai profile`)")
    e = psub.add_parser("remove", help="remove one of your profiles (built-in ones stay)")
    e.add_argument("profile", help="the profile (see `bonsai profile`)")
    e = psub.add_parser("reset", help="give a built-in profile its built-in values again")
    e.add_argument("profile", help="the built-in profile")

    sp = add("code", cmd_code, "Open the agent's TUI (Pi or Kilo) on the local model in a project.")
    sp.add_argument("dir", nargs="?", default=".", help="project directory (default: current)")
    sp.add_argument("-p", "--profile", help=PROFILE_HELP.format(key="default_profile", default="lite"))
    sp.add_argument("-m", "--model", help=MODEL_HELP)
    sp.add_argument("--effort", dest="variant", metavar="LEVEL",
                    help="reasoning effort for Pi, e.g. low, medium or high (default high); "
                         "in Kilo's TUI you pick it there")
    sp.add_argument("--harness", choices=cfg.HARNESSES, metavar="pi|kilo", help=HARNESS_HELP)
    sp.add_argument("--unsafe-no-sandbox", action="store_true",
                    help="run Pi without its sandbox (only in a VM or a throwaway account)")
    sp.set_defaults(extra_args=[])
    sp.epilog = "extra harness arguments go after --, e.g. bonsai code -- --continue"

    sp = add("task", cmd_task,
             "Work through a big job: a plan in .bonsai/, one small task per fresh agent session.",
             epilog='examples:\n  bonsai task "Add JSON pointer support to parson; `make test` must pass"\n'
                    "  bonsai task              # resume\n  bonsai task @goal.md     # goal from a file\n"
                    '  bonsai task --new "…"    # a new plan, the old one archived',
             formatter_class=argparse.RawDescriptionHelpFormatter)
    sp.add_argument("goal", nargs="*", help="what to build and how to verify it (omit to resume)")
    sp.add_argument("--new", dest="restart", action="store_true",
                    help="archive the existing plan and start a new one with this goal")
    sp.add_argument("-p", "--profile", help="local profile (default: task_profile in config.json, normally "
                                                "`fast` with Pi and `long` with Kilo)")
    sp.add_argument("-m", "--model", help=MODEL_HELP)
    sp.add_argument("-d", "--dir", default=".", help="project directory (default: current)")
    sp.add_argument("--max-sessions", dest="max_iter", type=int, default=30, help="stop after N sessions (default 30)")
    sp.add_argument("--max-minutes", type=float, default=cfg.TASK_MAX_MINUTES,
                    help="time limit for this call (a resumed run gets a new one); a session still "
                         f"running then is stopped (default {cfg.TASK_MAX_MINUTES:g} = 12 h)")
    sp.add_argument("--commit", action="store_true", help="git commit after every session")
    sp.add_argument("--effort", dest="variant", metavar="LEVEL", default="high", help=EFFORT_HELP)
    sp.add_argument("--harness", choices=cfg.HARNESSES, metavar="pi|kilo", help=HARNESS_HELP)
    sp.add_argument("-v", "--verbose", action="store_true",
                    help="show every thought, the whole tool command, its output and raw lines")
    sp.add_argument("-y", "--yes", action="store_true",
                    help="start even if another task uses the model server")
    sp.add_argument("--unsafe-no-sandbox", action="store_true",
                    help="run without the harness's sandbox (only in a VM or a throwaway account)")

    sp = add("watch", cmd_watch, "Follow the running task from any directory (terminal view, or Kilo's TUI with --tui).")
    sp.add_argument("-d", "--dir", help="project or eval run to watch (default: the running task or eval run, "
                                        "and the ones after it; else this directory)")
    sp.add_argument("--tui", action="store_true", help="Kilo runs: attach Kilo's TUI to its daemon instead")
    sp.add_argument("-n", "--lines", type=int, default=30, help="lines of history to replay (default 30)")
    sp.add_argument("-v", "--verbose", action="store_true",
                    help="show every thought, the whole tool command, its output and diffs")

    sp = add("steer", cmd_steer,
             "Tell the agent of the running task or eval run something, without stopping it (Pi; "
             "with Kilo, type into `bonsai watch --tui`).",
             epilog='examples:\n  bonsai steer "the tests are in tests/, not test/"\n'
                    '  bonsai steer "skip the docs; T7 only needs the code"\n'
                    "  bonsai steer - < note.txt",
             formatter_class=argparse.RawDescriptionHelpFormatter)
    sp.add_argument("message", nargs="*", help="what to tell it (- reads it from stdin)")
    sp.add_argument("-d", "--dir", help="project or eval run (default: the running one)")

    sp = add("checkpoint", cmd_checkpoint, "Record task progress in .bonsai/ (used by the agent).")
    sp.add_argument("--task", default="", help="task id (default: the current task)")
    sp.add_argument("--next", default="", help="exact next action")
    sp.add_argument("--status", default="in_progress", choices=("in_progress", "done", "blocked"),
                    help="the task's status (default in_progress)")
    sp.add_argument("--done", default="", help="finished items, ';'-separated")
    sp.add_argument("--remaining", default="", help="remaining items, ';'-separated")
    sp.add_argument("--files", default="", help="changed files, ','-separated")
    sp.add_argument("--command", default="", help="last command run (e.g. the verify command)")
    sp.add_argument("--result", default="", help="its result, short")
    sp.add_argument("--read-ranges", default="", help="file:start-end ranges used, ','-separated")
    sp.add_argument("-d", "--dir", default=".", help="project directory (default: current)")

    sp = add("bench", cmd_bench, "Measure load time, prefill/decode speed and memory per profile.")
    sp.add_argument("profiles", nargs="*", help="profiles to test (default: all)")
    sp.add_argument("--sizes", default="4000,24000", help="prompt sizes in tokens (default 4000,24000)")
    sp.add_argument("--max-tokens", type=int, default=64, help="tokens to generate per request (default 64)")
    sp.add_argument("-y", "--yes", action="store_true", help="run even if a task uses the model server")

    sp = add("eval", cmd_eval, "Repeatable agent runs collected in evals/runs/ for later analysis.")
    sp.add_argument("--evals", metavar="DIR", help="evals directory (default: ./evals or the nearest parent)")
    esub = sp.add_subparsers(dest="eval_cmd", parser_class=_Parser)
    e = esub.add_parser("list", help="problems, suites and runs; one problem or suite: what it is, its runs",
                        epilog="examples:\n  bonsai eval list                     # every problem, suite and run\n"
                               "  bonsai eval list 16g-defaults        # a suite: what it compares, its lines by\n"
                               "                                       # section in the latest pass, every pass\n"
                               "  bonsai eval list 16g-defaults --pass 1300  # an earlier pass\n"
                               "  bonsai eval list parson-json-pointer # a problem: source, checks, prompt, results",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    e.add_argument("name", nargs="?", metavar="problem|suite", help="a problem or suite (see `bonsai eval list`)")
    e.add_argument("--pass", dest="pass_ref", metavar="PASS", help="with a suite: this pass (an id or unique part)")
    e = esub.add_parser("new", help="scaffold a new problem in evals/problems/",
                        epilog="examples:\n  bonsai eval new my-feature --repo https://github.com/owner/project.git"
                               "   # pins its current HEAD",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    e.add_argument("name", help="problem name, e.g. parson-json-pointer")
    e.add_argument("--repo", required=True, help="git URL (or path) of the project")
    e.add_argument("--commit", default="", help="commit to pin (default: the repo's current HEAD)")
    e.add_argument("--description", default="", help="one line for `bonsai eval list`")
    e = esub.add_parser("check", help="run a problem's checks on its baseline or on a solution")
    e.add_argument("problem", help="problem name (see `bonsai eval list`)")
    e.add_argument("--against", metavar="DIR", help="a working copy to check instead of the baseline")
    e.add_argument("--unsafe-no-sandbox", action="store_true", help=UNSAFE_HELP)
    e = esub.add_parser("run", help="run problems once, or work through suites (resumable)",
                        description="Run a problem once, or work through a suite: its lines in order, one "
                                    "pass at a time. Ctrl-C stops a suite; the same command continues its "
                                    "pass, and once the pass is complete it starts the next one. Several "
                                    "names run one after another; Ctrl-C stops them all, a failure doesn't.",
                        epilog="examples:\n  bonsai eval run parson-array-find --dry-run   # what it would do\n"
                               "  bonsai eval run parson-array-find -p long     # one run\n"
                               "  bonsai eval run 16g-defaults                  # a suite: start or continue\n"
                               "  bonsai eval run 16g-defaults --new            # a suite: a new pass now\n"
                               "  bonsai eval run 16g-defaults -m qwen4         # a suite on Qwen4: a pass of its own\n"
                               "  bonsai eval run 16g-variety 16g-hard -y       # one suite, then the next",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    e.add_argument("name", metavar="problem|suite", nargs="+",
                   help="what to run (see `bonsai eval list`); several run one after another")
    e.add_argument("--mode", choices=("multi", "single"), default=None,
                   help="problem: multi is the bonsai task loop (default), single one agent session")
    e.add_argument("-p", "--profile", help="problem: local profile (default: problem.json's, else the task default)")
    e.add_argument("-m", "--model", help=MODEL_HELP + "; a suite takes " + " or ".join(cfg.FAMILIES)
                   + ", for its lines without a model's profile (each model has passes of its own)")
    e.add_argument("--effort", dest="variant", metavar="LEVEL", default=None, help="problem: " + EFFORT_HELP)
    e.add_argument("--max-minutes", type=float,
                   help="problem: time limit for the whole run "
                        f"(default from problem.json, else {cfg.EVAL_MAX_MINUTES:g} = 24 h)")
    e.add_argument("--no-compact", action="store_true", default=None,
                   help="problem, --mode single: end the session at a full context instead of compacting "
                        "(status stopped), so a generous --max-minutes only stops a run that is stuck")
    e.add_argument("--new", action="store_true", help="suite: start a new pass, even if the last one is unfinished")
    e.add_argument("--pass", dest="pass_ref", metavar="PASS", help="suite: continue this pass (an id or unique part)")
    e.add_argument("--harness", choices=cfg.HARNESSES, metavar="pi|kilo", default=None,
                   help=HARNESS_HELP + "; in a suite, for lines without --harness")
    e.add_argument("--dry-run", action="store_true", help="show what would run; start nothing")
    e.add_argument("-y", "--yes", action="store_true", help="suite: start without asking")
    e.add_argument("-v", "--verbose", action="store_true",
                   help="show every thought, the whole tool command, its output and raw lines")
    e.add_argument("--unsafe-no-sandbox", action="store_true", help=UNSAFE_HELP)
    e = esub.add_parser("report", help="report a run or a suite's pass; alone: every run without a report",
                        description="Rerun a run's checks and rewrite its report.md, or report a suite's pass. "
                                    "Without a name: every finished run that has no report.md yet (runs still "
                                    "marked running are skipped). Each also rewrites evals/runs/README.md, the "
                                    "page of every run and benchmark by machine.",
                        epilog="examples:\n  bonsai eval report                 # every finished run without report.md\n"
                               "  bonsai eval report --force         # every finished run\n"
                               "  bonsai eval report 1411-parson     # one run, always rewritten\n"
                               "  bonsai eval report 16g-defaults    # passes/16g-defaults/<latest pass>/report.md",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    e.add_argument("run", nargs="?", metavar="run|suite",
                   help="run id (or a unique part of it), or a suite: its latest pass (or --pass)")
    e.add_argument("--pass", dest="pass_ref", metavar="PASS", help="with a suite: this pass (an id or unique part)")
    e.add_argument("--force", action="store_true", help="without a name: also rewrite reports that exist")
    e.add_argument("--unsafe-no-sandbox", action="store_true", help=UNSAFE_HELP)
    e = esub.add_parser("clean", help="delete failed and interrupted runs, or finished runs' working copies (asks first)",
                        epilog="examples:\n  bonsai eval clean               # failed and interrupted runs, "
                               "leftover folders\n  bonsai eval clean 1353-parson   # this run, whatever its status\n"
                               "  bonsai eval clean --repos       # only the working copies of finished runs",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    e.add_argument("runs", nargs="*", metavar="run",
                   help="run ids (or unique parts) to delete instead, whatever their status")
    e.add_argument("--repos", action="store_true",
                   help="delete only the working copies (repo/) of finished runs, never committed; "
                        "the runs and their results stay")
    e.add_argument("-y", "--yes", action="store_true", help="delete without asking")
    e.add_argument("--force", action="store_true",
                   help="also delete a named run marked running (one that stopped without finishing)")
    e = esub.add_parser("analyze", help="write AI analysis bundles; with --model, send them to that model",
                        epilog="examples:\n  bonsai eval analyze 2026-12-03-1014        # one run\n"
                               "  bonsai eval analyze json-pointer-single    # every run whose id contains it\n"
                               "  bonsai eval analyze 1943 2019              # several\n"
                               "  bonsai eval analyze --all -m <provider/model>  # every finished run "
                               "without analysis.md",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    e.add_argument("runs", nargs="*", metavar="run",
                   help="run ids, or parts of them: each names every run whose id contains it (newest first)")
    e.add_argument("--all", action="store_true", help="every finished run (runs still marked running are skipped)")
    e.add_argument("-m", "--model", help="cloud model for the analysis, e.g. anthropic/claude-sonnet-4-5 "
                                         "(through Kilo if installed, else through your Pi)")
    e.add_argument("--harness", choices=cfg.HARNESSES[1:], default=None,
                   help="send it through pi or kilo (default: Kilo if installed)")
    e.add_argument("--force", action="store_true",
                   help="with --model and several runs: also analyze runs that have analysis.md")
    e.add_argument("-y", "--yes", action="store_true", help="with --model and several runs: start without asking")
    e.add_argument("--allow-secrets", action="store_true", help="send it even if it may contain secrets")
    e.add_argument("-v", "--verbose", action="store_true",
                   help="show every thought, the whole tool command, its output and raw lines")
    e = esub.add_parser("share", help="offer finished runs and benchmarks as a pull request to bonsai-mac",
                        description="Check finished runs and benchmark results for personal details and keys, "
                                    "then open a pull request with them (gh), without touching your working copy.",
                        epilog="examples:\n  bonsai eval share                  # everything finished that git "
                               "doesn't have yet\n  bonsai eval share 1411-m1pro       # one run\n"
                               "  bonsai eval share --dry-run        # show what would be shared",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    e.add_argument("runs", nargs="*", metavar="run",
                   help="run ids or benchmark files (or unique parts); default: all finished, not in git yet")
    e.add_argument("--dry-run", action="store_true", help="check and show the pull request; change nothing")
    e.add_argument("-y", "--yes", action="store_true", help="don't ask (replace personal details, open the PR)")
    e.add_argument("--force", action="store_true", help="share even if the check finds possible secrets")

    sp = add("completion", cmd_completion, "Print the tab-completion script for zsh or bash.",
             epilog="examples:\n  bonsai setup                         # offers to install it\n"
                    "  bonsai completion zsh > ~/.bonsai.zsh  # or by hand; then source it from ~/.zshrc",
             formatter_class=argparse.RawDescriptionHelpFormatter)
    sp.add_argument("shell", choices=("zsh", "bash"), help="your shell (macOS: zsh)")

    add("version", cmd_version, "Print the version.")
    _fill_descriptions(p)
    return p


def _subparser(*words: str) -> argparse.ArgumentParser:
    parser = build_parser()
    for w in words:
        parser = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction)).choices[w]
    return parser


def _fill_descriptions(parser: argparse.ArgumentParser) -> None:
    """A subcommand's --help starts with the line its parent lists it with."""
    for a in parser._actions:
        if isinstance(a, argparse._SubParsersAction):
            for c in a._choices_actions:
                sub = a.choices[c.dest]
                text = sub.description or c.help or ""
                sub.description = text + ("." if text and text[-1] not in ".!?" else "")
                _fill_descriptions(sub)


def stale_checkout(start: Path) -> Path | None:
    """The bonsai-mac checkout around `start`, if its code isn't the code running now.

    `uv tool install git+…` installs a copy; after a pull or a local change, `bonsai`
    still runs the old one, and e.g. suite files written for the new code look broken."""
    running = Path(__file__).resolve().parent
    for d in (start, *start.parents):
        src = d / "src" / "bonsai"
        if not (src / "__init__.py").is_file():
            continue
        try:
            if 'name = "bonsai-mac"' not in (d / "pyproject.toml").read_text():
                return None
            if src.resolve() == running:
                return None
            files = {p.relative_to(src) for p in (*src.glob("*.py"), *src.glob("data/*"))}
            files |= {p.relative_to(running) for p in (*running.glob("*.py"), *running.glob("data/*"))}
            same = all((src / f).is_file() and (running / f).is_file()
                       and (src / f).read_bytes() == (running / f).read_bytes() for f in files)
        except OSError:
            return None
        return None if same else d
    return None


def _interrupt(signum, frame):
    raise KeyboardInterrupt


def install_signal_handlers() -> None:
    """Ctrl-C and `kill` both stop bonsai cleanly (sessions aborted, locks released),
    even when started from a context that ignores SIGINT."""
    import signal
    try:
        signal.signal(signal.SIGINT, signal.default_int_handler)
        signal.signal(signal.SIGTERM, _interrupt)
    except ValueError:  # not in the main thread (e.g. embedded); keep the defaults
        pass


def _long_option_names(parser: argparse.ArgumentParser) -> set[str]:
    """Every `--name` in the parser tree, for spotting `-name` typos."""
    names: set[str] = set()
    todo = [parser]
    while todo:
        p = todo.pop()
        for action in p._actions:
            for option in action.option_strings:
                if option.startswith("--"):
                    names.add(option[2:])
            if isinstance(action, argparse._SubParsersAction):
                todo.extend(action.choices.values())
    return names


def _one_dash_long(argv: list[str], names: set[str]) -> str:
    """`-harness` when `--harness` exists. argparse would otherwise read `-h` and show help,
    or take `-model` as `-m odel`."""
    for token in argv:
        if token == "--":
            break
        if len(token) > 2 and token.startswith("-") and not token.startswith("--"):
            if token[1:] in names:
                return token
    return ""


def _retire_login_item() -> int:
    """What the login item of `bonsai autostart on` (before 0.6.0) runs at every login. That
    option is gone: launchd would restart the failing command every 10 seconds, so the item
    removes itself instead, and exits 0 so launchd lets it be."""
    print("bonsai: `bonsai autostart` is gone (code, task and eval start the server); "
          f"removing its login item {server.launch_agent_path()}", file=sys.stderr)
    server.autostart_off()
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["start", "--foreground"]:
        return _retire_login_item()
    if argv[:1] == ["__complete"]:          # what the shell's tab completion asks
        from .completion import complete
        return complete(argv[1:])
    parser = build_parser()
    if argv[:1] == ["help"] and argv[1:]:      # `bonsai help eval report` = `bonsai eval report --help`
        argv = [*argv[1:], "--help"]
    if not argv or argv[0] in ("-h", "--help", "help"):
        print_help()
        return 0
    if argv[0] in ("-V", "--version"):
        argv = ["version"]
    known = {name.split()[0] for _, rows in COMMANDS for name, _ in rows} | {"checkpoint", "version"}
    if not argv[0].startswith("-") and argv[0] not in known:
        ui.fail(f"unknown command '{argv[0]}'")
        ui.hint("see: bonsai --help")
        return 2
    # `bonsai code -- --continue`: everything after -- goes to kilo untouched
    passthrough: list[str] = []
    if argv[0] == "code" and "--" in argv:
        i = argv.index("--")
        argv, passthrough = argv[:i], argv[i + 1:]
    wrong = _one_dash_long(argv, _long_option_names(parser))
    if wrong:
        ui.fail(f"unknown option '{wrong}'")
        ui.hint(f"did you mean:  --{wrong[1:]}")
        return 2
    try:
        cwd = Path.cwd()
    except FileNotFoundError:
        ui.fail("this terminal's directory no longer exists")
        ui.hint("cd into your project again")
        return 1
    if "/.Trash/" in str(cwd) + "/":
        ui.fail(f"this terminal is still in a folder that was moved to the Trash: {ui.home_path(cwd)}")
        ui.hint("cd into your project again (a shell keeps its directory when the folder is moved)")
        return 1
    ARGV[:] = argv
    args = parser.parse_args(argv)
    _local_model(args)
    if passthrough:
        args.extra_args = passthrough
    if not getattr(args, "func", None):
        print_help()
        return 0
    if args.func not in (cmd_checkpoint, cmd_version):
        cfg.keep_private()
        checkout = stale_checkout(cwd)
        if checkout:
            ui.warn(f"the bonsai you are running is not the code in {ui.home_path(checkout)}")
            ui.hint(f"to run that code: uv tool install --editable {ui.home_path(checkout)} --force")
    install_signal_handlers()
    try:
        settings = Settings.load()
        return int(args.func(args, settings) or 0)
    except cfg.ConfigError as exc:
        ui.fail(str(exc))
        if "profile" in str(exc):
            ui.hint("see them with: bonsai profile")
        return 2
    except KeyboardInterrupt:
        ui.say("")
        return 130
    except BrokenPipeError:
        return 0

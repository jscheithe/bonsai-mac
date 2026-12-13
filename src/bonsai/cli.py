"""Command line entry point."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__, kilo, server, ui
from . import config as cfg
from .clihelp import ARGV, HELP_COL, help_lines, incomplete_lines
from .config import Settings
from .plan import Plan, PlanError

COMMANDS = [
    ("Start here", [
        ("setup", "install the runtime, the model and an agent (Pi or Kilo)"),
        ("code [dir]", "open the agent on the local model in a project"),
        ('task ["goal"]', "work through a big job, one small task per session; alone: resume"),
    ]),
    ("While it works", [
        ("status", "server, loaded model, memory, the task here"),
        ("watch [--tui]", "follow the running task, from any terminal"),
        ('steer "message"', "tell the working agent something, without stopping it"),
        ("clean [--all]", "delete the agent sessions task runs left behind"),
    ]),
    ("Model server", [
        ("start [profile]", "start the server (and load a profile)"),
        ("stop", "stop the server and free the memory"),
        ("profiles", "context sizes and memory use"),
        ("profile add|edit|remove", "your own profiles, asked for value by value"),
        ("autostart [on|off]", "start the server at login (alone: is it on?)"),
    ]),
    ("Measure", [
        ("bench [profile…]", "speed and memory of each profile on this Mac"),
        ("eval list|run|report|…", "repeatable agent runs and suites of them (see evals/)"),
    ]),
    ("Maintenance", [
        ("completion zsh|bash", "tab completion for your shell (setup offers it)"),
        ("uninstall", "remove what setup installed (asks first)"),
    ]),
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
        for name, desc in rows:
            ui.say(f"    {ui.accent(name.ljust(HELP_COL))}{desc}")
        ui.say("")
    ui.say(f"  {ui.muted('Details:')} {ui.accent('bonsai <command> --help')}")
    ui.say("")


# --------------------------------------------------------------------------
# Commands

def cmd_setup(a, s: Settings) -> int:
    from .install import setup
    return setup(assume_yes=a.yes, model_dir=a.model_dir or "", skip_model=a.skip_model,
                 harness=a.harness or "")


def cmd_uninstall(a, s: Settings) -> int:
    from .install import uninstall
    return uninstall(assume_yes=a.yes, keep_model=a.keep_model)


def cmd_start(a, s: Settings) -> int:
    if a.foreground:
        try:
            server.run_foreground(s, a.only)
        except server.ServerError as exc:
            ui.fail(str(exc))
            return 1
        return 0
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
    if server.autostart_enabled():
        ui.hint("autostart is on: it starts again at the next login (bonsai autostart off)")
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
    if cfg.is_mac():
        rows.append(("autostart", "on" if server.autostart_enabled() else ui.muted("off")))
    rows.append(("harness", _harness_line(s, a.verbose)))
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


def _harness_line(s: Settings, verbose: bool = False) -> str:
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
        if h.name == "kilo" and verbose:
            d = kilo.daemon_status(h.executable())
            if d and d.get("running"):
                text += " " + ui.muted(f"daemon {d['state']['url']}")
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
    ui.title("Profiles")
    rows = []
    for p in s.profiles.values():
        tags = []
        if p.name == s.default_profile:
            tags.append("code")
        if p.name == s.task_profile_for(h.name):
            tags.append("task")
        tag = ui.leaf(" ← " + ", ".join(tags)) if tags else ""
        use = (ui.warn_text("experimental") + "; " + p.use) if p.experimental else p.use
        rows.append([ui.accent(p.name), ui.ctx(p.context), p.kv, f"~{p.wired_gb:.1f} GB", p.decode,
                     ui.tokens(h.room(p)), use + tag])
    ui.table(["name", "context", "KV", "wired", "decode", "room", "use"], rows, align="lrlrlrl", indent=4)
    ui.say("")
    ui.hint("wired = system wired memory with the model loaded (16 GB M1 Pro); keep it under ~13 GB.")
    ui.hint(f"room  = tokens a task session has for its work with {h.title} (its prompt takes "
            f"~{h.prompt_tokens // 1000}K; the session ends a step before the window is full).")
    ui.hint(f"measure on your Mac: bonsai bench · change defaults in {ui.home_path(Settings.path())}")
    ui.say("")
    return 0


def cmd_profile(a, s: Settings) -> int:
    from . import profileedit
    if not a.profile_cmd:
        for line in incomplete_lines(_subparser("profile")):
            ui.say(line)
        return 2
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
    if a.dir_opt and a.dir != ".":
        ui.fail("give the project once: bonsai code DIR, or bonsai code -d DIR")
        return 2
    directory = Path(a.dir_opt or a.dir).expanduser().resolve()
    if not directory.is_dir():
        ui.fail(f"no directory {ui.home_path(directory)}")
        return 2
    if h.name == "kilo":
        if a.variant:
            ui.hint("Kilo's TUI has no --variant; choose the reasoning effort there")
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
    ui.info(f"opening {h.title} with {target.model_ref} in {ui.home_path(directory)}")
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


def cmd_task(a, s: Settings) -> int:
    from .task import TaskOptions, run_task
    opts = TaskOptions(
        directory=Path(a.dir).expanduser(), goal=" ".join(a.goal).strip(), restart=a.restart,
        profile=a.profile or "", model=a.model or "", harness=a.harness or "",
        variant=a.variant, max_iter=a.max_iter,
        max_minutes=a.max_minutes,
        commit=a.commit, verbose=a.verbose, keep_failed=a.keep_failed, use_daemon=not a.no_daemon,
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
                   "show", "log", "logs", "restart", "next", "done", "abort", "cancel", "run", "plan"}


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
        if run.get("daemon", True):
            ui.hint("bonsai watch --tui, then type your message there")
        else:
            ui.hint("it was started with --no-daemon, so nothing can reach its sessions; "
                    "stop it (Ctrl-C) and edit .bonsai/PLAN.md instead")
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
    ui.ok(f"sent to the agent in {ui.home_path(project)}")
    ui.hint("it arrives after the agent's current tool calls; if this session is ending, the next one gets it")
    ui.hint("follow the effect: bonsai watch")
    return 0


def cmd_clean(a, s: Settings) -> int:
    from .clean import clean, clean_all
    if a.all:
        return clean_all(assume_yes=a.yes)
    return clean(Path(a.dir).expanduser(), keep=a.keep, assume_yes=a.yes)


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


def cmd_autostart(a, s: Settings) -> int:
    if a.state == "status":
        on = server.autostart_enabled()
        ui.ok("autostart is " + ("on: the server starts at login" if on else "off"))
        ui.hint("turn it off: bonsai autostart off" if on else "start the server at login: bonsai autostart on")
        return 0
    try:
        if a.state == "on":
            path = server.autostart_on()
            ui.ok(f"the server starts at login {ui.muted('(' + ui.home_path(path) + ')')}")
            ui.hint("macOS may show a one-time 'background item added' notification")
        else:
            removed = server.autostart_off()
            ui.ok("autostart off" + ("" if removed else " (it was not on)"))
    except server.ServerError as exc:
        ui.fail(str(exc))
        return 1
    return 0


def cmd_eval(a, s: Settings) -> int:
    from .evals import analyze, authoring, clean, collection, report, share, suites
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
        if a.eval_cmd == "summary":
            from .evals import summary
            return summary.write(root, check=a.check)
        if a.eval_cmd == "new":
            return authoring.new_problem(root, a.name, a.repo, a.commit, a.description)
        if a.eval_cmd == "check":
            return authoring.check_problem(root, a.problem, a.against or "", unsafe=unsafe)
        if a.eval_cmd == "run":
            return _eval_run(a, s, root, unsafe)
        if a.eval_cmd == "report":
            if not a.all and not a.run:
                for line in incomplete_lines(_subparser("eval", "report")):
                    ui.say(line)
                return 2
            if a.all and a.run:
                raise EvalError("name one run or suite, or --all for every run without a report")
            if a.run and suites.exists(root, a.run):
                from .evals import suitereport
                return suitereport.write(root, a.run, s, run_ref=a.pass_ref or "")
            if a.pass_ref:
                raise EvalError(f"--pass goes with a suite; `{a.run}` is not one (see `bonsai eval list`)")
            if a.force and not a.all:
                raise EvalError("--force goes with --all (a named run is always reported again)")
            if a.all:
                return report.report_all(root, force=a.force, unsafe=unsafe)
            return report.report_cmd(root, a.run, unsafe=unsafe)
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


PROBLEM_OPTIONS = (("mode", "--mode"), ("profile", "-p"), ("model", "-m"), ("variant", "--variant"),
                   ("max_minutes", "--max-minutes"), ("no_compact", "--no-compact"))


def _eval_run(a, s: Settings, root: Path, unsafe: bool) -> int:
    """`bonsai eval run NAME`: a problem once, or a suite's next pass (or the one it stopped in)."""
    from .evals import collection, run, suites
    from .evals.collection import EvalError
    is_suite, is_problem = suites.exists(root, a.name), a.name in collection.problem_names(root)
    if is_suite and is_problem:
        raise EvalError(f"`{a.name}` is both a problem and a suite; rename one of them")
    if is_suite:
        given = [flag for dest, flag in PROBLEM_OPTIONS if getattr(a, dest) is not None]
        if given:
            raise EvalError(f"{', '.join(given)}: a suite's lines set these; edit "
                            f"{ui.home_path(suites.suites_dir(root) / (a.name + '.txt'))}")
        return suites.run(root, a.name, s, list_only=a.dry_run, assume_yes=a.yes, unsafe=unsafe,
                          harness=a.harness or "", fresh=a.new, run_ref=a.pass_ref or "", verbose=a.verbose)
    if a.new or a.pass_ref:
        raise EvalError(f"--new and --pass are for suites; `{a.name}` is a problem")
    return run.run(root, a.name, s, mode=a.mode or "multi", profile_name=a.profile or "",
                   variant=a.variant or "high", dry_run=a.dry_run, model=a.model or "",
                   max_minutes=a.max_minutes or 0, unsafe=unsafe, harness=a.harness or "", verbose=a.verbose,
                   no_compact=bool(a.no_compact))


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
PROFILE_HELP = "local profile (default: {key} in config.json, normally `{default}`)"
MODEL_HELP = "a cloud model through Kilo instead of a local profile (see `kilo models`)"
VARIANT_HELP = "reasoning effort, e.g. low, medium or high (default high)"
HARNESS_HELP = "agent harness: pi or kilo (default: config.json's \"harness\", else Pi if installed)"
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
    sp.add_argument("--model-dir", help="where to download the model (default ~/.local/share/bonsai/models)")
    sp.add_argument("--skip-model", action="store_true", help="do not download the model")
    sp.add_argument("--harness", choices=("pi", "kilo"),
                    help="the agent bonsai uses (default: asks, recommending Pi; installs it if missing)")

    sp = add("uninstall", cmd_uninstall, "Remove bonsai's server, config, Kilo integration and (if you agree) the model.")
    sp.add_argument("-y", "--yes", action="store_true", help="answer yes to every question")
    sp.add_argument("--keep-model", action="store_true", help="keep the downloaded model")

    sp = add("start", cmd_start, "Start the model server. Profiles load on first use; name one to load it now.")
    sp.add_argument("profile", nargs="?", help="profile to load right away (see `bonsai profiles`)")
    sp.add_argument("--only", metavar="PROFILE",
                    help="serve only this profile, so no other request can swap it out (good for long runs)")
    sp.add_argument("--restart", action="store_true", help="restart if already running")
    sp.add_argument("-y", "--yes", action="store_true", help="restart even if a running task uses the server")
    sp.add_argument("--foreground", action="store_true", help=argparse.SUPPRESS)

    sp = add("stop", cmd_stop, "Stop the server and unload the model.")
    sp.add_argument("-y", "--yes", action="store_true", help="stop even if a running task uses the server")
    sp = add("status", cmd_status, "Show the server, loaded model, memory and the task in this directory.")
    sp.add_argument("-v", "--verbose", action="store_true", help="also ask Kilo's daemon whether it runs")
    add("profiles", cmd_profiles, "List profiles: context size, KV cache, memory and speed.")
    sp = add("profile", cmd_profile, "Add, change or remove your own profiles in config.json, one value at a time.")
    psub = sp.add_subparsers(dest="profile_cmd", parser_class=_Parser)
    e = psub.add_parser("add", help="a new profile, starting from another one's values",
                        epilog="examples:\n  bonsai profile add fast36             # asks for each value, lite's in brackets\n"
                               "  bonsai profile add big --from long    # starting from long's values",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    e.add_argument("name", help="its name: lower-case letters, digits and dashes")
    e.add_argument("--from", dest="base", metavar="PROFILE", help="the profile to start from (default: lite)")
    e = psub.add_parser("edit", help="change a profile's values (a built-in one too: only the changes are kept)")
    e.add_argument("profile", help="the profile (see `bonsai profiles`)")
    e = psub.add_parser("remove", help="remove one of your profiles (built-in ones stay)")
    e.add_argument("profile", help="the profile (see `bonsai profiles`)")
    e = psub.add_parser("reset", help="give a built-in profile its built-in values again")
    e.add_argument("profile", help="the built-in profile")

    sp = add("code", cmd_code, "Open the agent's TUI (Pi or Kilo) on the local model in a project.")
    sp.add_argument("-d", "--dir", dest="dir_opt", metavar="DIR",
                    help="project directory, like the other commands (default: current)")
    sp.add_argument("dir", nargs="?", default=".", help="project directory, also as -d (default: current)")
    sp.add_argument("-p", "--profile", help=PROFILE_HELP.format(key="default_profile", default="lite"))
    sp.add_argument("-m", "--model", help=MODEL_HELP)
    sp.add_argument("--variant", help="reasoning effort for Pi, e.g. low, medium or high (default high); "
                                      "in Kilo's TUI you pick it there")
    sp.add_argument("--harness", choices=cfg.HARNESSES, help=HARNESS_HELP)
    sp.add_argument("--unsafe-no-sandbox", action="store_true",
                    help="run Pi without its sandbox (only in a VM or a throwaway account)")
    sp.set_defaults(extra_args=[])
    sp.epilog = "extra harness arguments go after --, e.g. bonsai code -- --continue"

    sp = add("task", cmd_task,
             "Work through a big job: a plan in .bonsai/, one small task per fresh agent session.",
             epilog='examples:\n  bonsai task "Add JSON pointer support to parson; `make test` must pass"\n'
                    "  bonsai task              # resume\n  bonsai task @goal.md     # goal from a file",
             formatter_class=argparse.RawDescriptionHelpFormatter)
    sp.add_argument("goal", nargs="*", help="what to build and how to verify it (omit to resume)")
    sp.add_argument("--restart", action="store_true", help="archive the existing plan and start a new one")
    sp.add_argument("-p", "--profile", help="local profile (default: task_profile in config.json, normally "
                                                "`fast` with Pi and `long` with Kilo)")
    sp.add_argument("-m", "--model", help=MODEL_HELP)
    sp.add_argument("-d", "--dir", default=".", help="project directory (default: current)")
    sp.add_argument("--max-iter", type=int, default=30, help="stop after N sessions (default 30)")
    sp.add_argument("--max-minutes", type=float, default=cfg.TASK_MAX_MINUTES,
                    help="time limit for this call (a resumed run gets a new one); a session still "
                         f"running then is stopped (default {cfg.TASK_MAX_MINUTES:g} = 12 h)")
    sp.add_argument("--commit", action="store_true", help="git commit after every session")
    sp.add_argument("--variant", default="high", help=VARIANT_HELP)
    sp.add_argument("--harness", choices=cfg.HARNESSES, help=HARNESS_HELP)
    sp.add_argument("-v", "--verbose", action="store_true",
                    help="show every thought, the whole tool command, its output and raw lines")
    sp.add_argument("--keep-failed", action="store_true", help="keep harness sessions of failed runs")
    sp.add_argument("--no-daemon", action="store_true", help="Kilo: do not use its shared daemon")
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

    sp = add("clean", cmd_clean, "Delete the agent sessions `bonsai task` left in this project, "
             "or with --all every session bonsai left in Kilo.",
             epilog="examples:\n  bonsai clean          # this project's sessions but the newest\n"
                    "  bonsai clean --all    # every idle bonsai session, any project or eval run",
             formatter_class=argparse.RawDescriptionHelpFormatter)
    sp.add_argument("-d", "--dir", default=".", help="project directory (default: current)")
    sp.add_argument("--keep", type=int, default=1, help="keep the newest N sessions (default 1)")
    sp.add_argument("--all", action="store_true",
                    help="every session bonsai left in Kilo, in any project or eval run (not running ones)")
    sp.add_argument("-y", "--yes", action="store_true", help="do not ask for confirmation")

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

    sp = add("autostart", cmd_autostart, "Start the model server at login (macOS launchd).")
    sp.add_argument("state", nargs="?", default="status", choices=("on", "off", "status"),
                    help="on: start at login; off: don't; status (the default): show which")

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
    e = esub.add_parser("summary", help="every run and benchmark in one page, by machine: evals/runs/README.md",
                        epilog="examples:\n  bonsai eval summary           # rewrite evals/runs/README.md\n"
                               "  bonsai eval summary --check   # is it up to date? (exit 1 if not)",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    e.add_argument("--check", action="store_true", help="only say whether the page is up to date (exit 1 if not)")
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
    e = esub.add_parser("run", help="run a problem once, or work through a suite (resumable)",
                        description="Run a problem once, or work through a suite: its lines in order, one "
                                    "pass at a time. Ctrl-C stops a suite; the same command continues its "
                                    "pass, and once the pass is complete it starts the next one.",
                        epilog="examples:\n  bonsai eval run parson-array-find --dry-run   # what it would do\n"
                               "  bonsai eval run parson-array-find -p long     # one run\n"
                               "  bonsai eval run 16g-defaults                  # a suite: start or continue\n"
                               "  bonsai eval run 16g-defaults --new            # a suite: a new pass now",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    e.add_argument("name", metavar="problem|suite", help="what to run (see `bonsai eval list`)")
    e.add_argument("--mode", choices=("multi", "single"), default=None,
                   help="problem: multi is the bonsai task loop (default), single one agent session")
    e.add_argument("-p", "--profile", help="problem: local profile (default: problem.json's, else the task default)")
    e.add_argument("-m", "--model", help="problem: " + MODEL_HELP)
    e.add_argument("--variant", default=None, help="problem: " + VARIANT_HELP)
    e.add_argument("--max-minutes", type=float,
                   help="problem: time limit for the whole run "
                        f"(default from problem.json, else {cfg.EVAL_MAX_MINUTES:g} = 24 h)")
    e.add_argument("--no-compact", action="store_true", default=None,
                   help="problem, --mode single: end the session at a full context instead of compacting "
                        "(status stopped), so a generous --max-minutes only stops a run that is stuck")
    e.add_argument("--new", action="store_true", help="suite: start a new pass, even if the last one is unfinished")
    e.add_argument("--pass", dest="pass_ref", metavar="PASS", help="suite: continue this pass (an id or unique part)")
    e.add_argument("--harness", choices=cfg.HARNESSES, default=None,
                   help=HARNESS_HELP + "; in a suite, for lines without --harness")
    e.add_argument("--dry-run", action="store_true", help="show what would run; start nothing")
    e.add_argument("-y", "--yes", action="store_true", help="suite: start without asking")
    e.add_argument("-v", "--verbose", action="store_true",
                   help="show every thought, the whole tool command, its output and raw lines")
    e.add_argument("--unsafe-no-sandbox", action="store_true", help=UNSAFE_HELP)
    e = esub.add_parser("report", help="rerun a run's checks and rewrite its report.md, or report a suite's pass",
                        epilog="examples:\n  bonsai eval report 1411-parson     # one run, always rewritten\n"
                               "  bonsai eval report 16g-defaults    # passes/16g-defaults/<latest pass>/report.md\n"
                               "  bonsai eval report --all          # every finished run without report.md\n"
                               "  bonsai eval report --all --force  # every finished run",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    e.add_argument("run", nargs="?", metavar="run|suite",
                   help="run id (or a unique part of it), or a suite: its latest pass (or --pass)")
    e.add_argument("--pass", dest="pass_ref", metavar="PASS", help="with a suite: this pass (an id or unique part)")
    e.add_argument("--all", action="store_true",
                   help="every finished run that has no report.md yet (runs still marked running are skipped)")
    e.add_argument("--force", action="store_true", help="with --all: also rewrite reports that exist")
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


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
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
    known = {name.split()[0] for _, rows in COMMANDS for name, _ in rows} | {"checkpoint", "version", "eval", "completion"}
    if not argv[0].startswith("-") and argv[0] not in known:
        ui.fail(f"unknown command '{argv[0]}'")
        ui.hint("see: bonsai --help")
        return 2
    # `bonsai code -- --continue`: everything after -- goes to kilo untouched
    passthrough: list[str] = []
    if argv[0] == "code" and "--" in argv:
        i = argv.index("--")
        argv, passthrough = argv[:i], argv[i + 1:]
    if argv[0] == "eval" and "suite" in [w for w in argv[1:4] if not w.startswith("-")][:1]:
        rest = argv[argv.index("suite") + 1:]
        name = next((w for w in rest if not w.startswith("-")), "<suite>")
        ui.fail("`bonsai eval suite` is now part of `eval run`, `eval list` and `eval report`")
        ui.hint(f"start or continue:  bonsai eval run {name}       new pass:  --new")
        ui.hint(f"lines and passes:   bonsai eval list {name}      report:    bonsai eval report {name}")
        return 2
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
    if passthrough:
        args.extra_args = passthrough
    if not getattr(args, "func", None):
        print_help()
        return 0
    if args.func not in (cmd_checkpoint, cmd_version) and not getattr(args, "foreground", False):
        checkout = stale_checkout(cwd)
        if checkout:
            ui.warn(f"the bonsai you are running is not the code in {ui.home_path(checkout)}")
            ui.hint(f"to run that code: uv tool install --editable {ui.home_path(checkout)} --force")
    if args.func is not cmd_start or not getattr(args, "foreground", False):
        install_signal_handlers()  # `start --foreground` execs llama-swap, which handles its own
    try:
        settings = Settings.load()
        return int(args.func(args, settings) or 0)
    except cfg.ConfigError as exc:
        ui.fail(str(exc))
        if "profile" in str(exc):
            ui.hint("see them with: bonsai profiles")
        return 2
    except KeyboardInterrupt:
        ui.say("")
        return 130
    except BrokenPipeError:
        return 0

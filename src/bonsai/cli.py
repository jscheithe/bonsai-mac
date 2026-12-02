"""Command line entry point."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__, kilo, server, ui
from . import config as cfg
from .config import Settings
from .plan import Plan, PlanError

COMMANDS = [
    ("Start here", [
        ("setup", "install the runtime and model, connect Kilo"),
        ("code [dir]", "open Kilo on the local model"),
        ('task "goal"', "work through a big job, one small task per session"),
    ]),
    ("Model server", [
        ("start [profile]", "start the server (and load a profile)"),
        ("stop", "stop the server and free the memory"),
        ("status", "server, loaded model, memory, current task"),
        ("profiles", "context sizes and memory use"),
        ("autostart [on|off]", "start the server at login (alone: is it on?)"),
    ]),
    ("Long tasks", [
        ("task", "resume the plan in this directory"),
        ("watch [--tui]", "follow a running task live"),
        ("clean [--all]", "delete Kilo sessions left by task runs"),
    ]),
    ("Measure", [
        ("bench [profile…]", "speed and memory of each profile on this Mac"),
        ("eval list|new|check|run|…", "repeatable agent runs (see evals/)"),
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
        "driven by the Kilo coding agent.",
        "",
        ui.muted("local · private · 16 GB is enough"),
    ])
    for section, rows in COMMANDS:
        ui.say(f"  {ui.style(section, 'trunk')}")
        for name, desc in rows:
            ui.say(f"    {ui.accent(name.ljust(31))}{desc}")
        ui.say("")
    ui.say(f"  {ui.muted('Details:')} {ui.accent('bonsai <command> --help')}")
    ui.say("")


# --------------------------------------------------------------------------
# Commands

def cmd_setup(a, s: Settings) -> int:
    from .install import setup
    return setup(assume_yes=a.yes, model_dir=a.model_dir or "", skip_model=a.skip_model)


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
        from .task import ensure_server
        ensure_server(s, s.profile(target))
    else:
        ui.hint(f"models load on first use; preload one with: bonsai start {s.default_profile}")
    return 0


def _server_in_use(assume_yes: bool, what: str) -> bool:
    """True if a run uses the local model and the user doesn't want to cut it off."""
    from .task import running_tasks
    users = [r for r in running_tasks() if r.get("local", True)]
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
    if server.autostart_enabled():
        ui.hint("autostart is on: it starts again at the next login (bonsai autostart off)")
    return 0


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
    k = cfg.find_kilo()
    if not k:
        rows.append(("kilo", ui.error_text("not installed")))
    elif not kilo.provider_installed():
        rows.append(("kilo", ui.warn_text("not configured · bonsai setup")))
    else:
        d = kilo.daemon_status(k) if a.verbose else None
        rows.append(("kilo", "configured" + (f" {ui.DOT} daemon {d['state']['url']}" if d and d.get("running") else "")))
    from .task import active_project
    here, running = Path.cwd(), active_project()
    plan = _plan_line(here)
    if plan:
        rows.append(("task", plan))
    if running and running != here.resolve():
        line = _plan_line(running)
        rows.append(("running", f"{ui.home_path(running)}" + (f" {ui.DOT} {line}" if line else "")))
    pad = max(len(k) for k, _ in rows)
    lines += [f"{ui.muted(k.ljust(pad))}  {v}" for k, v in rows]
    ui.logo(lines)
    return 0


def cmd_profiles(a, s: Settings) -> int:
    ui.heading("Profiles")
    rows = []
    for p in s.profiles.values():
        tags = []
        if p.name == s.default_profile:
            tags.append("code")
        if p.name == s.task_profile:
            tags.append("task")
        tag = ui.leaf(" ← " + ", ".join(tags)) if tags else ""
        rows.append([ui.accent(p.name), ui.ctx(p.context), p.kv, f"~{p.wired_gb:.1f} GB", p.decode,
                     ui.tokens(p.conversation_budget), p.use + tag])
    ui.table(["name", "context", "KV", "wired", "decode", "room", "use"], rows, align="lrlrlrl", indent=4)
    ui.say("")
    ui.hint("wired = system wired memory with the model loaded (16 GB M1 Pro); keep it under ~13 GB.")
    ui.hint("room  = tokens left for the conversation after Kilo's ~15K prompt and the output reserve.")
    ui.hint(f"measure on your Mac: bonsai bench · change defaults in {ui.home_path(Settings.path())}")
    ui.say("")
    return 0


def cmd_code(a, s: Settings) -> int:
    from .task import ensure_server, require_kilo_setup
    k = require_kilo_setup()
    profile = s.profile(a.profile)
    ensure_server(s, profile)
    directory = Path(a.dir).expanduser().resolve()
    argv = [str(k), str(directory), "--model", profile.kilo_model, *a.kilo_args]
    ui.info(f"opening Kilo with {profile.kilo_model} in {ui.home_path(directory)}")
    sys.stdout.flush()
    os.execv(argv[0], argv)


def cmd_task(a, s: Settings) -> int:
    from .task import TaskOptions, run_task
    opts = TaskOptions(
        directory=Path(a.dir).expanduser(), goal=" ".join(a.goal).strip(), restart=a.restart,
        profile=a.profile or "", model=a.model or "", variant=a.variant, max_iter=a.max_iter,
        max_minutes=a.max_minutes,
        commit=a.commit, verbose=a.verbose, keep_failed=a.keep_failed, use_daemon=not a.no_daemon,
        unsafe_no_sandbox=a.unsafe_no_sandbox,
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
    from .task import resolve_task_dir, watch
    return watch(resolve_task_dir(a.dir), s, tui=a.tui, replay=a.lines)


def cmd_clean(a, s: Settings) -> int:
    from .task import clean, clean_all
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
    from . import evals
    evals.ALLOW_UNSANDBOXED = bool(getattr(a, "unsafe_no_sandbox", False))
    try:
        if a.evals:
            root = Path(a.evals).resolve()
        elif a.eval_cmd == "new":
            try:
                root = evals.find_root()
            except evals.EvalError:
                root = Path.cwd() / "evals"  # first problem: start a collection here
        else:
            try:
                root = evals.find_root()
            except evals.EvalError:
                evals.no_collection()
                return 1 if a.eval_cmd else 0
        if not a.eval_cmd:
            return evals.overview(root, s)
        if a.eval_cmd == "list":
            return evals.list_runs(root)
        if a.eval_cmd == "new":
            return evals.new_problem(root, a.name, a.repo, a.commit, a.description)
        if a.eval_cmd == "check":
            return evals.check_problem(root, a.problem, a.against or "")
        if a.eval_cmd == "run":
            return evals.run(root, a.problem, s, mode=a.mode, profile_name=a.profile or "", variant=a.variant,
                             dry_run=a.dry_run, model=a.model or "", max_minutes=a.max_minutes or 0)
        if a.eval_cmd == "suite":
            from . import suites
            if not a.name or a.name == "list":    # `bonsai eval suite list`, like `bonsai eval list`
                return suites.list_all(root, s)
            return suites.run(root, a.name, s, list_only=a.list, assume_yes=a.yes)
        if a.eval_cmd == "report":
            if not a.all and not a.run:
                for line in incomplete_lines(_subparser("eval", "report")):
                    ui.say(line)
                return 2
            if a.all and a.run:
                raise evals.EvalError("name one run, or --all for every run without a report")
            if a.force and not a.all:
                raise evals.EvalError("--force goes with --all (a named run is always reported again)")
            return evals.report_all(root, force=a.force) if a.all else evals.report_cmd(root, a.run)
        if a.eval_cmd == "clean":
            return evals.clean(root, a.runs, force=a.force, assume_yes=a.yes)
        if a.eval_cmd == "analyze":
            return evals.analyze(root, a.run, model=a.model or "", force=a.force)
    except evals.EvalError as exc:
        ui.fail(str(exc))
        return 1
    return 2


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


# --------------------------------------------------------------------------
# A command given without what it needs

_ARGV: list[str] = []   # the command line being parsed, for `--evals DIR` in an incomplete eval command


def _evals_root() -> Path | None:
    from . import evals
    if "--evals" in _ARGV[:-1]:
        return Path(_ARGV[_ARGV.index("--evals") + 1]).expanduser().resolve()
    try:
        return evals.find_root()
    except evals.EvalError:
        return None


def _problem_choices(parser) -> list[str]:
    from . import evals
    root = _evals_root()
    names = evals.problem_names(root) if root else []
    if not names:
        return []
    rows = []
    for name in names:
        try:
            rows.append((ui.accent(name), evals.load_problem(root, name)[1].get("description", "")))
        except evals.EvalError as exc:
            rows.append((ui.accent(name), ui.error_text(str(exc))))
    first = "parson-array-find" if "parson-array-find" in names else names[0]
    example = f"{parser.prog} {first}" + (" --dry-run" if parser.prog.endswith(" run") else "")
    return ["", f"  {ui.style('Problems', 'trunk')}", *_rows(rows, col=max(len(n) for n in names) + 2),
            "", f"    {ui.muted('for example:')} {ui.accent(example)}"]


def _run_choices(parser, newest: int = 6) -> list[str]:
    from . import evals
    root = _evals_root()
    runs = sorted((p for p in (root / "runs").iterdir() if (p / "run.json").exists()), reverse=True) \
        if root and (root / "runs").is_dir() else []
    if not runs:
        return []
    rows = []
    for r in runs[:newest]:
        try:
            info = evals.read_info(r)
        except (OSError, ValueError):
            continue
        checks = info.get("checks") or []
        passed = sum(1 for c in checks if c.get("passed"))
        verdict = f"{passed}/{len(checks)} pass" if checks else "not checked"
        rows.append((ui.accent(r.name), f"{info.get('status', '?')} · {verdict}"))
    lines = ["", f"  {ui.style('Recent runs', 'trunk')}" + (f"  {ui.muted(f'newest {newest} of {len(runs)}')}"
                                                           if len(runs) > newest else ""),
             *_rows(rows, col=max(ui.visible_len(n) for n, _ in rows) + 2)]
    stamp = "-".join(runs[0].name.split("-")[:4])   # date and time: unique enough
    lines += ["", f"    {ui.muted('for example:')} {ui.accent(f'{parser.prog} {stamp}')}"
              f"  {ui.muted('(any unique part of a run id)')}"]
    if parser.prog.endswith(" report"):
        lines.append(f"    {ui.muted('or every run without a report:')} {ui.accent(f'{parser.prog} --all')}")
    return lines


CHOICES = {"bonsai eval run": _problem_choices, "bonsai eval check": _problem_choices,
           "bonsai eval report": _run_choices, "bonsai eval analyze": _run_choices}


def incomplete_lines(parser) -> list[str]:
    """The command's help, with the things it can be given (problems, runs) right after its description."""
    lines = help_lines(parser)
    extra = CHOICES[parser.prog](parser) if parser.prog in CHOICES else []
    if extra:
        at = next(i for i, line in enumerate(lines) if ui.strip_ansi(line).strip() == "Usage") - 1
        lines[at:at] = extra
    return lines


# --------------------------------------------------------------------------
# `bonsai <command> --help`, in the style of `bonsai --help`

HELP_COL = 31   # width of the name column, as in the top-level help
# Placeholders for option values where the option's own name would just repeat itself
PLACEHOLDERS = {"model_dir": "dir", "variant": "level", "task": "id", "next": "text", "done": "items",
                "remaining": "items", "command": "cmd", "result": "text", "read_ranges": "ranges",
                "sizes": "list", "repo": "url", "commit": "sha", "description": "text"}


def _metavar(a: argparse.Action) -> str:
    if a.choices and not isinstance(a, argparse._SubParsersAction):
        return "|".join(map(str, a.choices))
    if a.metavar:
        return str(a.metavar).lower()
    if a.type in (int, float):
        return "N"
    if a.option_strings and a.dest in PLACEHOLDERS:
        return PLACEHOLDERS[a.dest]
    return a.dest.replace("_", "-")


def _positional(a: argparse.Action) -> str:
    if isinstance(a, argparse._SubParsersAction):
        return "<command>"
    name = _metavar(a)
    return {"?": f"[{name}]", "*": f"[{name} …]", "+": f"{name} …"}.get(a.nargs, name)


def _visible(parser: argparse.ArgumentParser) -> list:
    return [a for a in parser._actions
            if a.help != argparse.SUPPRESS and not isinstance(a, argparse._HelpAction)]


def usage_line(parser: argparse.ArgumentParser) -> str:
    acts = _visible(parser)
    parts = [parser.prog] + (["[options]"] if any(a.option_strings for a in acts) else [])
    return " ".join(parts + [_positional(a) for a in acts if not a.option_strings])


def _rows(rows: list, indent: int = 4, col: int = HELP_COL) -> list[str]:
    """Name/description rows like the top-level help, descriptions wrapped to the terminal."""
    import textwrap
    width, col = col, indent + col
    room = max(30, ui.width() - col)
    out = []
    for name, desc in rows:
        wrapped = textwrap.wrap(desc, room) or [""]
        pad = width - ui.visible_len(name)
        if pad < 2:                       # a long name gets the description on the next line
            out.append(" " * indent + name)
            out += [" " * col + w for w in wrapped]
            continue
        out.append(" " * indent + name + " " * pad + wrapped[0])
        out += [" " * col + w for w in wrapped[1:]]
    return out


def _epilog(text: str) -> list[str]:
    """`examples:` followed by commands with `# comments`, or a plain note."""
    lines = text.strip("\n").splitlines()
    head = lines[0].strip()
    if head.endswith(":") and len(lines) > 1:
        out = ["", f"  {ui.style(head[:-1].capitalize(), 'trunk')}"]
        body = [l.strip() for l in lines[1:] if l.strip()]
        cmds = [l.split("#", 1)[0].rstrip() for l in body]
        # align the comments, but not behind an outlier: long commands without one don't count
        pad = max([len(c) for c, l in zip(cmds, body) if "#" in l and len(c) <= 44] or [0])
        for cmd, line in zip(cmds, body):
            note = line[len(cmd):].strip()
            out.append(f"    {ui.accent(cmd.ljust(pad) if note else cmd)}" + (f"  {ui.muted(note)}" if note else ""))
        return out
    import textwrap
    return [""] + [f"  {ui.muted(w)}" for w in textwrap.wrap(" ".join(lines), ui.width() - 4)]


def help_lines(parser: argparse.ArgumentParser) -> list[str]:
    import textwrap
    acts = _visible(parser)
    out = ["", f"  {ui.style(parser.prog, 'leaf', 'bold')}"]
    if parser.description:
        desc = parser.description[:1].upper() + parser.description[1:]
        out += [f"    {w}" for w in textwrap.wrap(desc, ui.width() - 6)]
    out += ["", f"  {ui.style('Usage', 'trunk')}", f"    {ui.accent(usage_line(parser))}"]
    for a in acts:
        if isinstance(a, argparse._SubParsersAction):
            out += ["", f"  {ui.style('Commands', 'trunk')}"]
            out += _rows([(ui.accent(c.dest), c.help or "") for c in a._choices_actions])
    args = [a for a in acts if not a.option_strings and not isinstance(a, argparse._SubParsersAction)]
    if args:
        out += ["", f"  {ui.style('Arguments', 'trunk')}"]
        out += _rows([(ui.accent(_positional(a)), a.help or "") for a in args])
    opts = [a for a in acts if a.option_strings]
    if opts:
        out += ["", f"  {ui.style('Options', 'trunk')}"]
        out += _rows([(ui.accent(", ".join(a.option_strings))
                       + (" " + ui.muted(_metavar(a)) if a.nargs != 0 else ""), a.help or "") for a in opts])
    if parser.epilog:
        out += _epilog(parser.epilog)
    tail = "  " + ui.muted("Details:") + " " + ui.accent(f"{parser.prog} <command> --help") \
        if any(isinstance(a, argparse._SubParsersAction) for a in acts) else ""
    out += ["", tail] if tail else []
    return out + [""]


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="bonsai", add_help=False)
    p.add_argument("-h", "--help", action="store_true")
    p.add_argument("-V", "--version", action="store_true")
    sub = p.add_subparsers(dest="command", parser_class=_Parser)

    def add(name, func, help_text, **kw):
        sp = sub.add_parser(name, help=help_text, description=help_text, **kw)
        sp.set_defaults(func=func)
        return sp

    sp = add("setup", cmd_setup, "Install the runtime and model and connect Kilo (safe to rerun).")
    sp.add_argument("-y", "--yes", action="store_true", help="answer yes to every question")
    sp.add_argument("--model-dir", help="where to download the model (default ~/.local/share/bonsai/models)")
    sp.add_argument("--skip-model", action="store_true", help="do not download the model")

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
    sp.add_argument("-v", "--verbose", action="store_true", help="also query the Kilo daemon")
    add("profiles", cmd_profiles, "List profiles: context size, KV cache, memory and speed.")

    sp = add("code", cmd_code, "Open the Kilo TUI on the local model.")
    sp.add_argument("dir", nargs="?", default=".", help="project directory (default: current)")
    sp.add_argument("-p", "--profile", help="profile to use (default from config, normally `lite`)")
    sp.set_defaults(kilo_args=[])
    sp.epilog = "extra Kilo arguments go after --, e.g. bonsai code -- --continue"

    sp = add("task", cmd_task,
             "Work through a big job: a plan in .bonsai/, one small task per fresh Kilo session.",
             epilog='examples:\n  bonsai task "Add JSON pointer support to parson; `make test` must pass"\n'
                    "  bonsai task              # resume\n  bonsai task @goal.md     # goal from a file",
             formatter_class=argparse.RawDescriptionHelpFormatter)
    sp.add_argument("goal", nargs="*", help="what to build and how to verify it (omit to resume)")
    sp.add_argument("--restart", action="store_true", help="archive the existing plan and start a new one")
    sp.add_argument("-p", "--profile", help="local profile (default `long`, 96K)")
    sp.add_argument("-m", "--model", help="any Kilo model instead of a local profile (see `kilo models`)")
    sp.add_argument("-d", "--dir", default=".", help="project directory (default: current)")
    sp.add_argument("--max-iter", type=int, default=30, help="stop after N sessions (default 30)")
    sp.add_argument("--max-minutes", type=float, default=cfg.TASK_MAX_MINUTES,
                    help="time limit for this call (a resumed run gets a new one); a session still "
                         f"running then is stopped (default {cfg.TASK_MAX_MINUTES:g} = 12 h)")
    sp.add_argument("--commit", action="store_true", help="git commit after every session")
    sp.add_argument("--variant", default="high", help="reasoning effort: low, medium, high (default)")
    sp.add_argument("-v", "--verbose", action="store_true", help="show all assistant text and raw output")
    sp.add_argument("--keep-failed", action="store_true", help="keep Kilo sessions of failed runs")
    sp.add_argument("--no-daemon", action="store_true", help="do not use the shared Kilo daemon")
    sp.add_argument("--unsafe-no-sandbox", action="store_true",
                    help="run even if Kilo's sandbox is off (only in a VM or throwaway account)")

    sp = add("watch", cmd_watch, "Follow the running task from any directory (terminal view, or Kilo with --tui).")
    sp.add_argument("-d", "--dir", help="project to watch (default: the running task, else this directory)")
    sp.add_argument("--tui", action="store_true", help="attach the Kilo TUI to the shared daemon instead")
    sp.add_argument("-n", "--lines", type=int, default=30, help="lines of history to replay (default 30)")

    sp = add("clean", cmd_clean, "Delete the Kilo sessions created by `bonsai task` in this project, "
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
    sp.add_argument("--max-tokens", type=int, default=64, help="tokens to generate per request")

    sp = add("autostart", cmd_autostart, "Start the model server at login (macOS launchd).")
    sp.add_argument("state", nargs="?", default="status", choices=("on", "off", "status"),
                    help="on: start at login; off: don't; status (the default): show which")

    sp = add("eval", cmd_eval, "Repeatable agent runs collected in evals/runs/ for later analysis.")
    sp.add_argument("--evals", metavar="DIR", help="evals directory (default: ./evals or the nearest parent)")
    esub = sp.add_subparsers(dest="eval_cmd", parser_class=_Parser)
    esub.add_parser("list", help="problems and runs")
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
    e.add_argument("--unsafe-no-sandbox", action="store_true", help="run checks without a sandbox (VM only)")
    e = esub.add_parser("run", help="start a run of a problem")
    e.add_argument("problem", help="problem name (see `bonsai eval list`)")
    e.add_argument("--mode", choices=("multi", "single"), default="multi",
                   help="multi: bonsai task loop (default); single: one Kilo session")
    e.add_argument("-p", "--profile", help="local profile (default from problem.json, else `long`)")
    e.add_argument("-m", "--model", help="any Kilo model instead, e.g. anthropic/claude-sonnet-4-5 (see `kilo models`)")
    e.add_argument("--variant", default="high", help="reasoning effort variant (default high)")
    e.add_argument("--max-minutes", type=float,
                   help="time limit for the whole run, both modes "
                        f"(default from problem.json, else {cfg.EVAL_MAX_MINUTES:g} = 24 h)")
    e.add_argument("--dry-run", action="store_true", help="show what the run would do; start nothing")
    e.add_argument("--unsafe-no-sandbox", action="store_true",
                   help="run without Kilo's sandbox and without the check sandbox (VM only)")
    e = esub.add_parser("suite", help="work through a list of runs in evals/suites/ (resumable)",
                        description="Run every entry of evals/suites/<name>.txt that has no finished run yet, "
                                    "one after another. Ctrl-C stops; the same command continues.")
    e.add_argument("name", nargs="?", help="suite name; `list` or nothing lists the suites")
    e.add_argument("--list", action="store_true", help="show the entries and their runs; start nothing")
    e.add_argument("-y", "--yes", action="store_true", help="start without asking")
    e.add_argument("--unsafe-no-sandbox", action="store_true",
                   help="run without Kilo's sandbox and without the check sandbox (VM only)")
    e = esub.add_parser("report", help="rerun the checks and rewrite report.md",
                        epilog="examples:\n  bonsai eval report 1411-parson     # one run, always rewritten\n"
                               "  bonsai eval report --all          # every finished run without report.md\n"
                               "  bonsai eval report --all --force  # every finished run",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    e.add_argument("run", nargs="?", help="run id (or a unique part of it)")
    e.add_argument("--all", action="store_true",
                   help="every finished run that has no report.md yet (runs still marked running are skipped)")
    e.add_argument("--force", action="store_true", help="with --all: also rewrite reports that exist")
    e.add_argument("--unsafe-no-sandbox", action="store_true", help="run checks without a sandbox (VM only)")
    e = esub.add_parser("clean", help="delete failed and interrupted runs (asks first)",
                        epilog="examples:\n  bonsai eval clean               # failed and interrupted runs, "
                               "leftover folders\n  bonsai eval clean 1353-parson   # this run, whatever its status",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    e.add_argument("runs", nargs="*", metavar="run",
                   help="run ids (or unique parts) to delete instead, whatever their status")
    e.add_argument("-y", "--yes", action="store_true", help="delete without asking")
    e.add_argument("--force", action="store_true",
                   help="also delete a named run marked running (one that stopped without finishing)")
    e = esub.add_parser("analyze", help="write an AI analysis bundle; with --model, run it through Kilo")
    e.add_argument("run", help="run id (or a unique part of it)")
    e.add_argument("-m", "--model", help="Kilo model for the analysis, e.g. anthropic/claude-sonnet-4-5")
    e.add_argument("--force", action="store_true", help="send it even if it may contain secrets")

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
    _ARGV[:] = argv
    args = parser.parse_args(argv)
    if passthrough:
        args.kilo_args = passthrough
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
    except KeyboardInterrupt:
        ui.say("")
        return 130
    except BrokenPipeError:
        return 0

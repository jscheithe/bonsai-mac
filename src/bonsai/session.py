"""One agent session: run Pi or Kilo, show it live, end it when told to.

The task loop (task.py), single-session eval runs and `bonsai eval analyze` all
run sessions through run_session(). It tees the events to a log, renders them
(events.View), keeps the statistics (events.Stats) and samples memory. Callers
decide when a session should end (`should_end`, `deadline`); ending one that way
is not a failure (RunResult.ended_early). Pi's JSON events are translated to the
same shape by harness.PiAdapter before they reach the log and the renderer.
"""
from __future__ import annotations

import json
import os
import queue
import signal
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import events, harness as harnesses, server, steer, ui
from .config import Settings
from .plan import PlanError, ensure_dir, open_for_write

MEMORY_SAMPLE_SECS = 15   # how often run_session reads memory and power (macOS: vm_stat, sysctl, ioreg, a few ms)
MEMORY_LOG_EVERY = 4      # every 4th reading (a minute) also goes to the session's memory log
TIME_LIMIT = "the time limit was reached"
ABORT_GRACE_SECS = 5      # a session ended for a hung tool call: Pi's time to abort it before SIGTERM


def tool_limit(settings: Settings | None = None) -> float:
    """Seconds a single tool call may run before the session is ended ("tool_minutes" in
    config.json, default 10; 0 = no limit). Pi's bash has no timeout unless the model gives
    one, so a query that never ends held a session for the run's whole time limit
    (sqlite-reports, 2026-12-17: a recursive CTE whose next month was '2024--01')."""
    return float(max(0, settings.tool_minutes if settings else 10) * 60)


def running_text(part: dict) -> str:
    """'bash `sqlite3 velo.db < …`' for a running tool call (a tool_start part), one line."""
    tool = part.get("tool") or "?"
    inp = (part.get("state") or {}).get("input") or {}
    if inp.get("command"):
        return f"{tool} `{ui.shorten(ui.safe(str(inp['command'])), 80)}`"
    detail = ui.strip_ansi(events.tool_summary(part)[0])
    return f"{tool} {ui.shorten(detail, 80)}".strip()


def status_interval(settings: Settings | None = None) -> float:
    """Seconds between status lines in a session; 0 = off.
    BONSAI_HEARTBEAT_SECS overrides "status_minutes" in config.json (default 10 minutes)."""
    env = os.environ.get("BONSAI_HEARTBEAT_SECS", "")
    if env.strip().isdigit():
        return float(env)
    return float((settings.status_minutes if settings else 10) * 60)


@dataclass
class RunResult:
    rc: int
    stats: events.Stats
    seconds: float
    stderr_tail: list = field(default_factory=list)
    interrupted: bool = False
    ended_early: str = ""     # why the runner ended the session itself (not a failure)
    hung_tool: str = ""       # the tool call that ran past `tool_limit` and ended it (running_text)

    @property
    def timed_out(self) -> bool:
        return self.ended_early == TIME_LIMIT

    @property
    def failed(self) -> bool:
        if self.ended_early:
            return False
        return self.interrupted or self.rc != 0 or (bool(self.stats.errors) and self.stats.steps == 0)


def _terminate(proc: subprocess.Popen) -> None:
    for sig, wait in ((signal.SIGTERM, 5), (signal.SIGKILL, 2)):
        if proc.poll() is not None:
            return
        try:
            os.killpg(proc.pid, sig)
        except (ProcessLookupError, PermissionError):
            return
        try:
            proc.wait(timeout=wait)
        except subprocess.TimeoutExpired:
            pass


def log_event(log_path: Path, ev: dict, root: Path | None = None) -> None:
    """Append a synthetic event (status line, session summary) to a session log so
    `bonsai watch --verbose` can show what the live terminal showed. `root` defaults
    to the log's folder, which is the directory `run_session` trusts for it."""
    try:
        with open_for_write(log_path, Path(root) if root else log_path.parent, append=True) as fh:
            fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
    except (OSError, PlanError, ValueError):
        pass


def run_session(launch, log_path: Path, *, root: str = "",
                context_limit: int = 0, verbose: bool = False, label: str = "working",
                should_end=None, abort=None, deadline: float | None = None,
                log_root: Path | None = None, status_every: float | None = None,
                memory_log: Path | None = None, harness: str = "kilo", nudge=None,
                memory_guard=None, ends_at: int = 0, tool_limit: float = 0) -> RunResult:
    """Start `launch` (a harness.Launch, or a plain argv list), tee its JSON events to
    `log_path`, render a live view.

    `should_end(event)` may return a reason to end the session early (the
    process is terminated and the run is not counted as failed). `abort(session_id)`
    is called first when the session runs inside a daemon, so it stops there too.
    `deadline` (a time.monotonic() value) ends the session the same way.
    `log_root`: a folder the agent can write to that contains the log; the logs are
    then opened without following links planted below it (see plan.open_for_write).
    `status_every`: seconds between status lines (speed, context, memory) that stay in
    the output, in a terminal too; default status_interval(), 0 = none.
    Memory and power are sampled every MEMORY_SAMPLE_SECS for the session's peaks (macOS).
    `memory_log`: also write a reading a minute there (JSON lines), to see memory grow
    over a session, not just its peak.
    `harness`: "kilo" (raw events already in Kilo's shape) or "pi" (translated on the way in).
    `nudge(event)` may return a message for the agent, sent like `bonsai steer` (Pi in RPC
    mode; elsewhere it is not called). One that can't be delivered any more is dropped: it
    was about this session.
    `memory_guard(memory)` is asked after every memory reading and may return a reason to
    end the session, like `should_end`.
    `ends_at`: the context at which bonsai ends the session (task sessions); the live
    context is shown against it instead of the window, so 80% means what the nudge means.
    `tool_limit`: seconds one tool call may run (harnesses that report a tool's start: Pi);
    past it the call is aborted and the session ended like `should_end`, with
    RunResult.hung_tool naming the call. 0 = no limit.
    """
    if isinstance(launch, list):
        argv, env, cwd, prompt, sid, inbox = launch, None, None, None, "", None
    else:
        argv, env, cwd = launch.argv, launch.env, launch.cwd
        prompt, sid, inbox = launch.prompt, launch.session_id, launch.steer_inbox
    if status_every is None:
        status_every = status_interval()
    if log_root is None:
        log_root = log_path.parent
        log_root.mkdir(parents=True, exist_ok=True)
    ensure_dir(log_root, log_path.parent)
    err_path = log_path.with_suffix(".stderr.log")
    stats = events.Stats()
    lines: "queue.Queue[str | None]" = queue.Queue()
    start = time.monotonic()
    trusted = log_root
    mem = server.memory()
    with open_for_write(log_path, trusted) as log, open_for_write(err_path, trusted) as err:
        # Opened before the agent starts, like the logs: the agent can move or delete the
        # folder at once, and an open file keeps working (the loop then reports the folder gone).
        memlog = open_for_write(memory_log, trusted) if mem is not None and memory_log is not None else None
        try:
            proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=err,
                                    stdin=subprocess.PIPE if prompt is not None else subprocess.DEVNULL,
                                    text=True, encoding="utf-8", errors="replace", bufsize=1, env=env,
                                    cwd=str(cwd) if cwd else None, start_new_session=True)
        except BaseException:
            if memlog is not None:
                memlog.close()
            raise
        adapter = harnesses.PiAdapter(session_id=sid) if harness == "pi" else None
        log_lock = threading.Lock()
        stdin_lock = threading.Lock()

        def command(record: dict) -> bool:
            """Send one RPC record; False once stdin is closed (the agent settled or exited)."""
            with stdin_lock:
                if proc.stdin is None or proc.stdin.closed:
                    return False
                try:
                    proc.stdin.write(json.dumps(record, ensure_ascii=False) + "\n")
                    proc.stdin.flush()
                    return True
                except (BrokenPipeError, OSError, ValueError):
                    return False

        def close_stdin() -> None:
            with stdin_lock:
                if proc.stdin is not None and not proc.stdin.closed:
                    try:
                        proc.stdin.close()
                    except OSError:
                        pass

        if prompt is not None:
            command({"id": "prompt", "type": "prompt", "message": prompt})

        def write_log(text: str) -> None:
            with log_lock:
                log.write(text)
                log.flush()

        write_log(json.dumps({"type": "session_meta", "timestamp": int(time.time() * 1000),
                              "label": label, "context_limit": context_limit}, ensure_ascii=False) + "\n")

        def reader():
            assert proc.stdout is not None
            for line in proc.stdout:
                if adapter is None:
                    write_log(line)
                    lines.put(line)
                    continue
                ev = events.parse(line)
                if ev is None:
                    continue
                if ev.get("type") == "agent_settled":
                    close_stdin()       # RPC mode: nothing more to send, so Pi exits
                for out in adapter.feed(ev):
                    text = json.dumps(out, ensure_ascii=False) + "\n"
                    write_log(text)
                    lines.put(text)
            lines.put(None)

        t = threading.Thread(target=reader, daemon=True)
        t.start()
        view = events.View(root, verbose)
        spinner = ui.Spinner(label).begin()
        last_beat = last_mem = last_event = time.monotonic()
        last_kind = ""
        noted = -1      # the compaction count the quiet-context note was last shown for
        running: dict = {}   # call id -> (tool_start part, time.monotonic() at its start)
        hung, hung_id = "", ""
        stop_by = None       # a time.monotonic(): the agent was asked to abort; terminate it then
        baseline_swap = mem.swap_used if mem else 0
        if mem is not None:   # who else holds memory: the headroom the model has depends on it
            stats.memory_users = {name: round(gb, 2) for name, gb in server.memory_hogs(6)}
        readings = 0

        def sample(m) -> None:
            nonlocal readings
            footprint = server.model_footprint()
            stats.add_memory(m.wired, m.free, m.swap_used, m.pressure, baseline_swap, m.stored, footprint)
            pw = server.power()
            if pw is not None:
                stats.add_power(time.monotonic() - start, pw.watts, pw.accumulated, pw.count)
            if memlog is not None and readings % MEMORY_LOG_EVERY == 0:
                gb = lambda b: round(b / 2**30, 2)
                row = {"s": round(time.monotonic() - start), "step": stats.steps, "context": stats.context,
                       "wired_gb": gb(m.wired), "available_gb": gb(m.free), "swap_gb": gb(m.swap_used),
                       "compressed_gb": gb(m.stored), "server_gb": gb(footprint), "pressure": m.pressure}
                if pw is not None:
                    # the latest minute's average where the running sums gave one, else the latest reading
                    row.update(power_w=round(stats.minute_power or pw.watts, 1), power_from=pw.source)
                memlog.write(json.dumps(row) + "\n")
                memlog.flush()
            readings += 1

        def end(why: str, terminate: bool = True) -> str:
            """End the session for `why` ('' does nothing). Returns `why`. `terminate=False`:
            the agent was asked to stop and gets ABORT_GRACE_SECS to do so (see stop_by)."""
            if why:
                ui.say(f"    {ui.warn_text('↳')} {ui.muted('ending the session: ' + why)}")
                if abort and stats.session_id:
                    abort(stats.session_id)
                if terminate:
                    _terminate(proc)
            return why

        if mem:
            sample(mem)
        interrupted = False
        ended = ""
        try:
            while True:
                try:
                    line = lines.get(timeout=0.2)
                except queue.Empty:
                    line = ""
                if line is None:
                    break
                if line:
                    ev = events.parse(line)
                    if ev is None:
                        for out in view.raw(line):
                            ui.say(out)
                        continue
                    stats.add(ev, after_end=bool(ended))
                    kind = ev.get("type")
                    if kind == "tool_start":
                        running[str((ev.get("part") or {}).get("callID") or len(running))] = (
                            ev.get("part") or {}, time.monotonic())
                    elif kind == "tool_use" and running:
                        cid = str((ev.get("part") or {}).get("callID") or "")
                        running.pop(cid if cid in running else next(iter(running)), None)
                    last_event = time.monotonic()
                    last_kind = ev.get("type") or ""
                    if ev.get("type") == "step_finish" and not stats.first_step_s:
                        stats.first_step_s = time.monotonic() - start
                    if ended and events.is_abort(ev):
                        continue   # our own abort, already announced ("ending the session: …")
                    for out in view.lines(ev):
                        ui.say(out)
                    if should_end and not ended:
                        ended = end(should_end(ev) or "")
                    if nudge is not None and inbox is not None and not ended:
                        note = nudge(ev)
                        if note and command({"type": "steer", "message": note}):
                            write_log(json.dumps({"type": "status", "timestamp": int(time.time() * 1000),
                                                  "text": "bonsai told the agent: " + note},
                                                 ensure_ascii=False) + "\n")
                if inbox is not None and not ended:
                    for msg in steer.take(inbox):
                        if not command({"type": "steer", "message": msg}):
                            steer.put(inbox, msg)    # this session is done: the next one gets it
                            ui.say(f"    {ui.accent('↪')} " + ui.muted("steering kept for the next session: "
                                                                        + ui.shorten(msg, 100)))
                            break
                        ui.say(f"    {ui.accent('↪')} " + ui.muted("steering, delivered after the current "
                                                                    "tool calls: " + ui.shorten(msg, 100)))
                        write_log(json.dumps({"type": "status", "timestamp": int(time.time() * 1000),
                                              "text": "steering queued: " + msg}, ensure_ascii=False) + "\n")
                if deadline is not None and not ended and time.monotonic() >= deadline:
                    ended = end(TIME_LIMIT)
                if tool_limit and running and not ended:
                    hung_id, (part, since) = min(running.items(), key=lambda r: r[1][1])
                    if time.monotonic() - since >= tool_limit:
                        hung = running_text(part)
                        # Pi's abort kills the call's process tree (its bash runs in a process group
                        # of its own) and settles; SIGTERM only follows if it doesn't in time.
                        asked = command({"type": "abort"})
                        stop_by = time.monotonic() + ABORT_GRACE_SECS if asked else None
                        ended = end(f"{hung} ran {ui.duration(tool_limit)} without finishing (an endless "
                                    "loop or a command waiting for something?)", terminate=not asked)
                if stop_by is not None and time.monotonic() >= stop_by:
                    stop_by = None
                    _terminate(proc)
                spinner.update(detail=events.live_detail(stats, ends_at or context_limit))
                now = time.monotonic()
                if mem is not None and now - last_mem >= MEMORY_SAMPLE_SECS:
                    last_mem = now
                    mem = server.memory() or mem
                    sample(mem)
                    if memory_guard is not None and not ended:
                        ended = end(memory_guard(mem) or "")
                if status_every and now - last_beat >= status_every:
                    last_beat = now
                    longest = min(running.values(), key=lambda r: r[1]) if running else None
                    status = status_line(spinner.elapsed, stats, ends_at or context_limit, mem, baseline_swap,
                                         running=running_text(longest[0]) if longest and now - longest[1] >= 60
                                         else "", running_s=now - longest[1] if longest else 0)
                    ui.say(status)
                    write_log(json.dumps({"type": "status", "timestamp": int(time.time() * 1000),
                                          "text": ui.strip_ansi(status)}, ensure_ascii=False) + "\n")
                    note = compaction_note(stats, context_limit, now - last_event, status_every, last_kind)
                    if note and noted != stats.compactions:
                        noted = stats.compactions
                        shown = f"    {ui.warn_text('⟳')} {ui.muted(note)}"
                        ui.say(shown)
                        write_log(json.dumps({"type": "status", "timestamp": int(time.time() * 1000),
                                              "text": ui.strip_ansi(shown)}, ensure_ascii=False) + "\n")
        except KeyboardInterrupt:
            interrupted = True
            # A second Ctrl-C must not cut the cleanup short: that would leave the
            # harness (in its own process group) running the agent unattended.
            previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
            try:
                spinner.update(text=f"stopping {'Pi' if harness == 'pi' else 'Kilo'} (a few seconds)…")
                if abort and stats.session_id:
                    abort(stats.session_id)
                _terminate(proc)
            finally:
                signal.signal(signal.SIGINT, previous)
        finally:
            spinner.stop()
            if memlog is not None:
                memlog.close()
            if proc.poll() is None:  # never leave the agent behind, whatever happened above
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
        close_stdin()
        rc = proc.wait()
        t.join(timeout=2)
        if proc.stdout and not t.is_alive():
            proc.stdout.close()
    try:
        tail = [l for l in err_path.read_text(errors="replace").splitlines() if l.strip()][-3:]
    except OSError:
        tail = []
    if err_path.exists() and err_path.stat().st_size == 0:
        err_path.unlink()
    return RunResult(rc=rc, stats=stats, seconds=time.monotonic() - start, stderr_tail=tail,
                     interrupted=interrupted, ended_early=ended, hung_tool=hung)


def status_line(elapsed: float, stats: events.Stats, window: int, mem, baseline_swap: int = 0,
                running: str = "", running_s: float = 0) -> str:
    """The periodic line during a session: time, progress, context, speed and memory now,
    and `running` (running_text), a tool call that has run `running_s` seconds. It fits the
    terminal: the least useful details ("peak", "avg") go first."""
    def build(full: bool) -> str:
        bits = [f"step {stats.steps}"]
        if stats.context:
            ctx = f"ctx {ui.tokens(stats.context)}"
            if window:
                ctx += f"/{ui.ctx(window)} ({stats.context * 100 // window}%)"
            if full and stats.peak_context > stats.context + 1024:
                ctx += f", peak {ui.tokens(stats.peak_context)}"
            bits.append(ctx)
        if stats.tok_per_s:
            bits.append(f"{stats.tok_per_s:.1f} t/s" + (f" (avg {stats.avg_tok_per_s:.1f})" if full else ""))
        if stats.compactions:
            bits.append(ui.warn_text(f"compacted ×{stats.compactions}"))
        if mem is not None:
            bits.append(f"{ui.gib(mem.wired)} wired, {ui.gib(mem.free)} available" if full
                        else f"wired {ui.gib(mem.wired)}, {ui.gib(mem.free)} free")
            if mem.swap_used - baseline_swap > 64 * 2**20:
                bits.append(ui.warn_text(f"swap +{ui.gib(mem.swap_used - baseline_swap)}"))
            if mem.pressure and mem.pressure != "normal":
                bits.append(ui.warn_text(f"pressure {mem.pressure}"))
        if running:     # second: a command that may never end matters more than the figures
            bits.insert(1, ui.warn_text(f"{running if full else ui.shorten(running, 40)} "
                                        f"running {ui.duration(running_s)}"))
        return f"    {ui.faint('⏱ ' + ui.duration(elapsed))}  " + ui.muted(f" {ui.DOT} ").join(
            ui.muted(b) if "\x1b" not in b else b for b in bits)
    line = build(full=True)
    if ui.visible_len(line) > ui.width():
        line = build(full=False)
    return ui.clip(line)


NEAR_FULL_TENTHS = 9   # 90% of the window: the harness is likely to compact next


def compaction_note(stats: events.Stats, window: int, quiet: float, every: float,
                    last_kind: str = "") -> str:
    """The line after a status tick when a nearly full context has been quiet for a whole
    tick: the harness is likely writing its compaction summary, which can take many minutes at
    local speed; a long-running tool looks the same. Empty when the context is fine, the
    window is unknown, or events arrived."""
    if (not window or not every or last_kind == "tool_use" or quiet < every
            or stats.context * 10 < window * NEAR_FULL_TENTHS):
        return ""
    pct = stats.context * 100 // window
    return (f"no events for {ui.duration(quiet)} at {pct}% context — "
            "likely a compaction summary or a long tool; either can take minutes")

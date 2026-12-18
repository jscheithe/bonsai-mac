"""`bonsai task`: finish a big job one small task per fresh agent session.

Each iteration starts a new session of the harness (Pi or Kilo, see harness.py)
with the worker prompt and names exactly one task from .bonsai/state.json. The plan, journal and git diff carry
everything between sessions, so no session ever needs the whole history.

The loop (_loop) ends a session when its task is done (OneTaskGuard), its
context is nearly full (ContextGuard) or a long session would cross midnight
(DateGuard), and stops the run when the plan is done
or blocked, on limits, repeated failures, no progress, or anything that looks
like the agent reaching past its sandbox (gitsafe, kilo.safety_snapshot).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from . import config as cfg
from . import events, gitsafe, harness as harnesses, kilo, preflight, proc, runners, sandbox, server, session, summary, ui
from .config import Profile, Settings
from .plan import MAX_PCT, Plan, PlanError, Task, ensure_dir, open_for_write

CONTEXT_FULL_REPLAN = 2   # the same task filling the context this often in a row gets a re-plan session
TASK_SESSIONS_REPLAN = 3  # ... and so does a task still not done after this many sessions, however they ended
TASK_SESSIONS_AFTER_REPLAN = 2   # after its re-plan, this many more sessions without it done stop the run.
                          # Edits don't count as progress here: Ornith's json-pointer run
                          # spent 7 sessions on T1, committing small fixes, and two that ended by
                          # themselves broke the context-full streak. Bonsai's tasks took at most 3.
DATE_CHANGE_MIN_CONTEXT = 32768   # past this, a fresh session is cheaper than processing the old one again

# What a session reports when the Kilo daemon it runs in went away (restarted or stopped)
DAEMON_LOST = ("ECONNRESET", "ECONNREFUSED", "socket connection was closed", "Session not found",
               "fetch failed", "Unable to connect")
DAEMON_RETRIES = 2   # sessions repeated in a row after losing the daemon, before it counts as failing


def lost_daemon(stats, result) -> bool:
    """Did the session fail because its daemon went away, not because of the agent or model?"""
    text = " ".join(map(str, [*stats.errors, *(result.stderr_tail or [])]))
    return any(marker in text for marker in DAEMON_LOST)


@dataclass
class TaskOptions:
    directory: Path
    goal: str = ""
    restart: bool = False
    profile: str = ""
    model: str = ""         # any Kilo model instead of a local profile
    harness: str = ""       # pi, kilo or auto; empty: config.json's "harness" (default auto)
    variant: str = "high"
    max_iter: int = 30
    max_minutes: float = cfg.TASK_MAX_MINUTES
    commit: bool = False
    verbose: bool = False
    unsafe_no_sandbox: bool = False
    assume_yes: bool = False        # start even if another local run uses the model server
    quiet_preflight: bool = False   # the caller (bonsai eval) already showed these checks
    label: str = ""                 # names the sessions in Kilo (default: the project folder's name)
    stop_reason: str = ""           # set by the loop: why the run ended (bonsai eval records it)


RESUME_NOTE = {
    "context": "filled its context and was ended",
    "date": "was ended at midnight",
    "memory": "was ended because the Mac ran out of memory",
    "tool": "was ended because a command ran {limit} without finishing: {hung}",
}

MEMORY_HEADROOM_GB = 1.0   # wired memory within this of the physical memory: the zone where macOS stalls
MEMORY_STRIKES = 2         # readings in a row (15 s apart, session.MEMORY_SAMPLE_SECS) before acting
MEMORY_PAUSE_SECS = 60     # the model server stays stopped this long before the next session
MEMORY_PAUSES_MAX = 3      # pauses in one run before it stops


def session_message(task: Task, resumed: str = "", hung: str = "", limit: float = 0) -> str:
    """The prompt of a session. `resumed`: why the last session on this task was ended
    early, "context" (ContextGuard), "date" (DateGuard), "memory" (MemoryGuard) or "tool"
    (a tool call ran past session.tool_limit: `hung` names it, `limit` is the limit in seconds)."""
    if task.id == "T0":
        return ("Continue the plan in .bonsai/. This session's task: T0 — break the goal into small "
                "tasks, each one function, one test group or one fix, with its own verify command, "
                "and as many as the goal needs (one function with tests: 2-4). Plan only; do not edit "
                "source files. Read state.json and PLAN.md, "
                "write the tasks to both, mark T0 done with `bonsai checkpoint --task T0 --status done`, "
                "then stop.")
    return (f"Continue the plan in .bonsai/. This session's task: {task.id} — {task.title}. "
            "Read state.json, PLAN.md and the last 20 lines of JOURNAL.jsonl, then do only "
            f"{task.id}. Checkpoint with `bonsai checkpoint` as you go; mark it done only after its "
            "verify command passes, then stop."
            + (f" The previous session on {task.id} "
               + RESUME_NOTE.get(resumed, RESUME_NOTE['context']).format(hung=hung, limit=ui.duration(limit))
               + ". Its file edits are kept: continue from the newest checkpoint, look at the current code "
               "with grep and small reads (or `git diff`), checkpoint after every step"
               + (", and split the task if it still does not fit." if resumed == "context" else
                  ". That command probably never ends (an endless loop, or one waiting for input): find "
                  "out why before you run it again, and give a command that could hang a timeout."
                  if resumed == "tool" else ".")
               if resumed else ""))


def replan_message(task: Task, why: str = "") -> str:
    """The prompt of a re-plan session: the task filled its context CONTEXT_FULL_REPLAN sessions
    in a row, or took TASK_SESSIONS_REPLAN sessions (`why` says which). In the December runs a task that did had always passed its verify command or
    found a bug, so this session decides which: done, or split, with nothing else to do.

    Known limitation: Bonsai 2.5 keeps checking instead. Of 2 re-plan sessions, one marked its
    task done after 50 minutes of checks, the other debugged until its context was full and
    changed nothing (check round for 0.6.0).

    A split that moves the fix for a failing verify to a later task leaves the task waiting for
    it: in json-patch 2026-12-18-0234 T4 kept `make test` and T4b got the broken tests it ran,
    and two sessions on T4 changed nothing. Hence the order rule; Plan.next_task also runs
    the task a checkpoint hands over to first."""
    tid = task.id
    why = why or f"filled its context {CONTEXT_FULL_REPLAN} sessions in a row"
    return (f"Continue the plan in .bonsai/. This session re-plans {tid} — {task.title}. {tid} {why}; "
            "their file edits are kept. Do not edit source "
            "files in this session. Read state.json, PLAN.md and the last 20 lines of JOURNAL.jsonl, look at "
            f"the code with `git diff --stat`, grep and small reads, and run {tid}'s verify command. If it "
            f"passes, add what is left of {tid} as new tasks right after it, then mark {tid} done with "
            f"`bonsai checkpoint --task {tid} --status done`. If it fails, split {tid}: keep {tid} for the "
            f"part that is nearly finished, with a checkpoint whose --next names the exact next step, and "
            f"add the rest as {tid}b, {tid}c … right after it, each with its own verify command, in an order "
            f"where each part's verify can pass without the parts after it ({tid} runs first). Then stop.")


class OneTaskGuard:
    """Ends a session that keeps working after its task is finished.

    After the session's task is marked done or blocked, the agent gets
    `grace_steps` more steps for its summary. A checkpoint for a different task
    means it started the next one: the session is ended right away.
    """

    def __init__(self, plan: Plan, task_id: str, grace_steps: int = 2):
        self.plan, self.task_id, self.grace = plan, task_id, grace_steps
        self.finished_at: int | None = None
        self.steps = 0

    def _task_status(self) -> str:
        try:
            state = self.plan.load()
        except PlanError:
            return ""
        t = next((t for t in Plan.tasks(state) if t.id == self.task_id), None)
        return t.status if t else "split"

    def __call__(self, ev: dict) -> str:
        kind = ev.get("type")
        if kind == "tool_use":
            cmd = str(((ev.get("part") or {}).get("state") or {}).get("input", {}).get("command") or "")
            m = re.search(r"bonsai\s+checkpoint\b.*--task[ =]+(\S+)", cmd)
            other = m.group(1).strip("'\"") if m else ""
            if other and other != self.task_id and (
                    self.finished_at is not None or self._task_status() in ("done", "blocked")):
                return f"{self.task_id} is finished and the agent started {other}"
            return ""
        if kind != "step_finish":
            return ""
        self.steps += 1
        if self.finished_at is None:
            if self._task_status() in ("done", "blocked"):
                self.finished_at = self.steps
            return ""
        if self.steps - self.finished_at >= self.grace:
            return f"{self.task_id} is finished; the next task gets a fresh session"
        return ""


class ContextGuard:
    """Ends a session when its context is nearly full, instead of letting the harness compact it.

    A compaction summary written by the local model is lossy and slow; the
    checkpoint in .bonsai/ is exact. So `bonsai task` never compacts: the
    session ends a little before the harness's limit (Harness.context_limit:
    Kilo compacts at the window less its output reserve; Pi, whose compaction is
    off, only needs room for the next step), and the next session resumes the
    task from its newest checkpoint. A compaction that happens anyway (unknown
    window, one huge tool result) or a request the server refuses as too long
    ends the session too.
    """

    def __init__(self, limit: int = 0, resume: bool = True):
        self.limit = limit      # tokens; 0 = window unknown, only compactions end the session
        self.resume = resume    # a task session (the next one resumes), not a single session
        self.fired = False

    @classmethod
    def for_profile(cls, profile: Profile | None, harness=None, resume: bool = True) -> "ContextGuard":
        if profile is None:
            return cls(0, resume)
        return cls((harness or harnesses.get("kilo")).context_limit(profile), resume)

    def __call__(self, ev: dict) -> str:
        reason = ""
        if ev.get("type") == "step_finish" and self.limit:
            total = int(((ev.get("part") or {}).get("tokens") or {}).get("total") or 0)
            if total >= self.limit:
                reason = f"the context is nearly full ({ui.tokens(total)})"
        elif ev.get("type") == "text" and events.is_compaction(ev):
            reason = "the harness compacted the context"
        elif ev.get("type") == "error" and harnesses.is_overflow(events.error_message(ev)):
            reason = "the context is full (the model server refused the next request)"
        if reason:
            self.fired = True
            return reason + ("; the next session resumes from the checkpoint" if self.resume else "")
        return ""


class MemoryGuard:
    """Ends a session when the Mac is about to run out of memory.

    The model's memory is wired: macOS can't swap it out, and past the wired limit it stalls
    and can panic instead of slowing down. A moving wallpaper's video buffers took two runs
    to 14.4-15.1 GB wired on a 16 GB Mac, and f16 at 64K crashed one. The guard acts when
    the kernel reports critical pressure, or wired memory comes within MEMORY_HEADROOM_GB of
    the physical memory, for MEMORY_STRIKES readings in a row. The loop then stops the model
    server for MEMORY_PAUSE_SECS and resumes the task from its checkpoint (_memory_pause).
    """

    def __init__(self, headroom_gb: float = MEMORY_HEADROOM_GB, strikes: int = MEMORY_STRIKES,
                 resume: bool = True):
        self.headroom, self.need = int(headroom_gb * 2**30), strikes
        self.resume = resume    # a task session (the server pauses, the next one resumes)
        self.strikes = 0
        self.fired = False

    def __call__(self, mem) -> str:
        if mem is None or not getattr(mem, "total", 0):
            return ""
        why = ("memory pressure is critical" if mem.pressure == "critical" else
               f"wired memory is at {mem.wired / 2**30:.1f} of {mem.total / 2**30:.0f} GB"
               if mem.wired >= mem.total - self.headroom else "")
        self.strikes = self.strikes + 1 if why else 0
        if self.strikes < self.need:
            return ""
        self.fired = True
        return why + ("; the model server pauses and the next session resumes from the checkpoint"
                      if self.resume else "")


def _memory_pause(settings: Settings, pauses: int) -> None:
    """After MemoryGuard ended a session: who holds memory, then stop the model server, wait
    MEMORY_PAUSE_SECS and let the next session start it again. Freeing the model's memory and
    starting over usually brings a stalled Mac back."""
    hogs = [(n, gb) for n, gb in server.memory_hogs(6) if gb >= 0.3]
    ui.warn(f"the Mac is running out of memory (pause {pauses} of {MEMORY_PAUSES_MAX}); "
            f"stopping the model server for {MEMORY_PAUSE_SECS} s")
    if hogs:
        ui.hint("largest programs now: " + ", ".join(f"{n} {gb:.1f} GB" for n, gb in hogs))
    if any(n in server.VIDEO_PROGRAMS for n, _ in hogs):
        ui.hint("the moving wallpaper or screen saver decodes video: choose a still wallpaper, or keep a "
                "fullscreen app in front")
    server.stop(settings)
    time.sleep(MEMORY_PAUSE_SECS)
    mem = server.memory()
    if mem is not None:
        ui.info(f"after the pause: {ui.gib(mem.wired)} wired, {ui.gib(mem.free)} available"
                + (f", pressure {mem.pressure}" if mem.pressure else ""))


NUDGE_SHARE = 0.8   # of a session's context limit: past it, the agent is told to wrap up (ContextNudge)


class ContextNudge:
    """Tells the agent, once, that its session is about to end at a full context.

    The agent can't see how full its context is. Past NUDGE_SHARE of the limit the
    runner sends one steering message (Pi only, run_session's `nudge`): if the task is
    finished and verify passes, mark it done; otherwise checkpoint the exact next step.

    In the 16g-breadth and 16g-all passes the agent mostly finished the check it was in
    first, and that checking found real bugs verify couldn't see, so the message no
    longer says "mark it done, later tasks test the rest". A steering message is a user
    message: the server then drops the reasoning of every earlier step
    (--no-reasoning-preserve) and reads the session again, 6-7 minutes at 25K, which
    frees about 8K tokens.

    Known limitation: Bonsai 2.5 has not checkpointed after the message in any run (0 of
    the 9 nudged sessions that went on to fill their context, check round for 0.6.0). It
    stays for the room it frees; the next session resumes from the committed work.
    """

    def __init__(self, limit: int, plan: Plan, task_id: str, share: float = NUDGE_SHARE):
        self.limit, self.plan, self.task_id = limit, plan, task_id
        self.at = int(limit * share) if limit else 0
        self.sent = False
        self.note = ""      # the message, once one was due

    def _tasks(self) -> list[Task]:
        try:
            return Plan.tasks(self.plan.load())
        except PlanError:
            return []

    def __call__(self, ev: dict) -> str:
        if self.sent or not self.at or ev.get("type") != "step_finish":
            return ""
        total = int(((ev.get("part") or {}).get("tokens") or {}).get("total") or 0)
        if total < self.at:
            return ""
        self.sent = True
        tasks = self._tasks()
        i = next((i for i, t in enumerate(tasks) if t.id == self.task_id), None)
        if i is None or tasks[i].status in ("done", "blocked"):
            return ""
        self.note = self._message(tasks[i], total)
        return self.note

    def _message(self, task: Task, total: int) -> str:
        tid = self.task_id
        head = (f"{events.RUNNER_NOTE} Your context holds {ui.tokens(total)} tokens; this session ends at "
                f"about {ui.tokens(self.limit)}. ")
        if tid == "T0":
            return head + "As soon as possible, write the tasks to state.json and PLAN.md and mark T0 done."
        verify = str(task.raw.get("verify") or "").strip()
        check = f"`{verify}`" if verify else "its verify command"
        return (head + f"If {tid} is finished and {check} passes, mark it done; otherwise record the exact "
                f"next step now with `bonsai checkpoint --task {tid} --next \"<exact next step>\" --done \"…\" "
                "--files \"…\"` so the next session continues from there.")


def _today() -> date:
    return date.today()   # Kilo puts the local date in its prompt


class DateGuard:
    """Ends a long session at its first step after midnight.

    Kilo's system prompt carries today's date. The first request of a new day
    therefore differs from the server's cached prompt right after Kilo's prompt
    (~15K tokens in), and llama-server processes the whole session again: 22
    minutes at 62K tokens in one run, ~45 near 128K. A new session costs Kilo's
    prompt and some re-reading, so the guard ends sessions that hold at least
    `min_context` tokens. It fires at the step whose request went out the day
    before: the next request would be the first with the new date. After a request
    that already carried the new date, there is nothing left to save.
    """

    def __init__(self, min_context: int = DATE_CHANGE_MIN_CONTEXT, today=None):
        self.min_context, self.today = min_context, today or _today
        self.sent_on = self.today()     # the day the current step's request went out
        self.fired = False

    def __call__(self, ev: dict) -> str:
        kind = ev.get("type")
        if kind == "step_start":
            self.sent_on = self.today()
            return ""
        if kind != "step_finish" or self.today() == self.sent_on:
            return ""
        total = int(((ev.get("part") or {}).get("tokens") or {}).get("total") or 0)
        if total < self.min_context:
            return ""
        self.fired = True
        return (f"a new day began: Kilo's prompt carries the date, so the next request would process "
                f"all {ui.tokens(total)} tokens again; the next session resumes from the checkpoint")


def first_of(*guards):
    """Combine `should_end` callbacks: the first one that answers wins."""
    def check(ev: dict) -> str:
        for g in guards:
            why = g(ev)
            if why:
                return why
        return ""
    return check


def next_iteration_number(plan: Plan) -> int:
    nums = []
    for p in plan.logs.glob("iter-*.jsonl"):
        try:
            nums.append(int(p.stem.split("-")[1]))
        except (IndexError, ValueError):
            pass
    return max(nums, default=0) + 1


def preflight_notes(task: Task, plan: Plan, target: preflight.Target, harness=None) -> list[str]:
    notes = []
    if task.id == "T0":
        return notes
    # estimate_pct is a size cap for the agent, not a forecast: a session starts at ~16K
    # tokens it does not count, and tasks used 2-3.5x their estimate. So no number is shown.
    if task.effort in ("medium", "large") or (task.estimate_pct or 0) > MAX_PCT:
        notes.append(f"{task.id} is planned bigger than one session should take; the agent will split it first")
    if target.profile is None:
        return notes  # window unknown for other models
    big = []
    room = (harness or harnesses.get("kilo")).room(target.profile)
    for name, tok in planned_reads(task, plan.project):
        pct = tok * 100 // max(1, room)
        if pct >= MAX_PCT:
            big.append(f"{name} (≈{ui.tokens(tok)} tokens, {pct}% of the window)")
    if big:
        notes.append(f"{task.id} lists {', '.join(big)} without line ranges; "
                     "the agent should read only the parts it needs")
    return notes


_RANGE = re.compile(r"^(.+?):(\d+)(?:-(\d+))?$")


def planned_reads(task: Task, project: Path) -> list[tuple[str, int]]:
    """Each file in read_files that has no line range in read_ranges, with its size in
    tokens (≈ bytes / 3). A file with ranges is read in parts, so it is fine however big."""
    ranged = {m.group(1) for r in task.raw.get("read_ranges") or [] if (m := _RANGE.match(str(r).strip()))}
    out = []
    for name in task.read_files:
        if name in ranged:
            continue
        p = Path(name) if os.path.isabs(name) else project / name
        try:
            out.append((name, p.stat().st_size // 3))
        except OSError:
            pass
    return out


def plan_quality_notes(state: dict) -> list[str]:
    """After T0: warn when the plan looks too coarse for a local model."""
    tasks = [t for t in Plan.tasks(state) if t.id != "T0"]
    notes = []
    if 0 < len(tasks) < 6:
        notes.append(f"T0 produced only {len(tasks)} task{'s' if len(tasks) != 1 else ''}; "
                     "big tasks tend to overflow the context. "
                     "If the goal is more than a small change, consider `bonsai task --new` "
                     "with a more detailed goal.")
    big = [t.id for t in tasks if t.effort in ("medium", "large")
           or (t.estimate_pct or 0) > MAX_PCT]
    if big:
        notes.append(f"tasks marked big: {', '.join(big[:8])}; the agent will split them when it gets there")
    return notes


def outcome_line(task_id: str, status: str, took: str, next_id: str | None, done: int, total: int) -> str:
    if status == "split":
        outcome = ui.leaf(f"{task_id} split")
    elif status == "done":
        outcome = ui.leaf(f"{ui.OK} {task_id} done")
    elif status == "blocked":
        outcome = ui.warn_text(f"{ui.WARN} {task_id} blocked")
    else:
        outcome = ui.style(f"… {task_id} continues", "trunk")
    following = f"next {next_id}" if next_id else "no tasks left"
    return f"  {outcome}  {took} {ui.muted(f'· {following} · {done}/{total} done')}"


def task_header(task: Task, n: int) -> str:
    """`── #03  T2  title ──── small ──`, as wide as the terminal; the title gives way."""
    right = ui.muted(task.effort) if task.effort else ""
    head = f"{ui.style(f'#{n:02d}', 'trunk')}  {ui.style(task.id, 'leaf', 'bold')}  "
    # ui.rule: "  ── " + left + " " + at least "──" + (" " + right + " ──" | "──")
    room = ui.width() - 2 - 4 - ui.visible_len(head) - 2 - (ui.visible_len(right) + 4 if right else 2)
    return ui.rule(head + ui.shorten(task.title, max(20, room)), right)


def print_banner(plan: Plan, state: dict, target: preflight.Target, daemon: kilo.Daemon | None, opts: TaskOptions) -> None:
    done, total = Plan.counts(state)
    room = ui.width() - ui.TREE_WIDTH - 8        # beside the tree
    goal = ui.shorten(state.get("goal", ""), room - 8)
    status = ui.muted(f"· status {state.get('status')}")
    logs = plan.logs.relative_to(plan.project) if plan.logs.is_relative_to(plan.project) else plan.logs
    lines = [
        f"{ui.style('bonsai task', 'leaf', 'bold')}  {ui.muted(ui.short_path(plan.project, room - 13))}",
        "",
        f"{ui.muted('goal    ')}{goal}",
        *(f"{ui.muted(key.ljust(8))}{ui.shorten(value, room - 8)}" for key, value in target.banner_rows()),
        f"{ui.muted('harness ')}{harnesses.get(opts.harness).title if opts.harness in harnesses.NAMES else opts.harness}",
        f"{ui.muted('plan    ')}{ui.num(done)}/{ui.num(total)} tasks done {status}",
        f"{ui.muted('limit   ')}{ui.time_limit(opts.max_minutes)}"
        + ui.muted(f"   (--max-minutes; {opts.max_iter} sessions max)"),
        f"{ui.muted('logs    ')}{ui.short_path(logs, room - 8)}" + (ui.muted("  in the project") if logs != plan.logs else ""),
        f"{ui.muted('watch   ')}bonsai watch" + (" [--tui]" if daemon else "")
        + ui.muted("   (from any other terminal)"),
    ]
    if opts.harness == "pi":
        lines.append(f"{ui.muted('steer   ')}bonsai steer \"…\"" + ui.muted("   (tell the agent something)"))
    elif daemon:
        lines.append(f"{ui.muted('steer   ')}type into bonsai watch --tui")
    ui.logo([ui.clip(line, room) for line in lines])


def record_iteration(plan: Plan, record: dict) -> None:
    ensure_dir(plan.project, plan.logs)
    with open_for_write(plan.logs / "iterations.jsonl", plan.project, append=True) as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def folder_identity(path: Path) -> tuple[int, int] | None:
    try:
        st = os.stat(path)
        return st.st_dev, st.st_ino
    except OSError:
        return None


def folder_moved(path: Path, identity: tuple[int, int] | None) -> bool:
    """True if `path` no longer is the folder we started in (moved, deleted or replaced)."""
    return identity is not None and folder_identity(path) != identity


def git_commit(project: Path, message: str) -> str:
    """Commit everything. Returns '' (nothing to do), 'ok', or an error message.

    Hooks don't run on these commits: the agent can write `.git/hooks` (see gitsafe)."""
    def git(*args):
        return gitsafe.run(project, *args)
    try:
        if git("rev-parse", "--git-dir").returncode != 0:
            return "not a git repository"
        if not git("status", "--porcelain").stdout.strip():
            return ""
        git("add", "-A")
        res = git("commit", "-q", "-m", message)
        if res.returncode != 0:
            return (res.stderr.strip().splitlines() or ["git commit failed"])[-1]
        return "ok"
    except (OSError, subprocess.SubprocessError) as exc:
        return str(exc)


def _git_trust_file() -> Path:
    return cfg.state_dir() / "git-trust.json"


def trusted_git_config(project: Path) -> dict | None:
    """The program-running git settings this project had when bonsai last accepted them,
    kept outside the project (the agent can't edit it). None the first time."""
    try:
        data = json.loads(_git_trust_file().read_text())
        known = data.get(str(project))
        return known if isinstance(known, dict) else None
    except (OSError, ValueError, AttributeError):
        return None


def trust_git_config(project: Path, config: dict) -> None:
    path = _git_trust_file()
    try:
        data = json.loads(path.read_text())
        data = data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        data = {}
    data[str(project)] = config
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def check_git_config(project: Path) -> dict | None:
    """The project's program-running git settings, if it is fine to run git with them; None to stop.

    The first run in a project accepts what is there (the user's own setup). Later runs ask
    about anything new: it may have been planted by an earlier session (one that was
    stopped for exactly this reason, then resumed)."""
    current = gitsafe.snapshot(project)
    known = trusted_git_config(project)
    new = gitsafe.new_risky(known or {}, current) if known is not None else []
    if new:
        ui.warn("git settings that make git run programs appeared in this project since bonsai last ran here:")
        for key in new:
            ui.hint(f"{key} = {ui.shorten(current[key].encode('unicode_escape').decode(), 80)}")
        ui.hint("an agent session may have written them; bonsai runs git here outside the sandbox")
        if not ui.confirm("Trust them and continue?", default=False):
            ui.hint("remove them with `git config --unset <key>` (or edit .git/config), then resume")
            return None
    if known != current:
        trust_git_config(project, current)
    return current


def run_task(opts: TaskOptions, settings: Settings) -> int:
    plan = Plan(opts.directory)
    project = opts.label or plan.project.name

    # 1. Plan bookkeeping (cheap checks first, before touching the server).
    if opts.goal:
        if plan.exists() and not opts.restart:
            try:
                state = plan.normalize()
            except PlanError as exc:
                ui.fail(str(exc))
                return 1
            done, total = Plan.counts(state)
            ui.fail(f"this directory already has a plan ({state.get('status')}, {done}/{total} tasks done)")
            ui.hint("resume it:        bonsai task")
            ui.hint('or start over:    bonsai task --new "new goal"')
            return 1
    elif opts.restart:
        ui.fail("--new needs a goal: bonsai task --new \"…\"")
        return 2
    elif not plan.exists():
        ui.fail("no plan in this directory")
        ui.hint('start one:  bonsai task "describe the goal and how to check it is done"')
        return 1

    owner = plan.lock_owner() if plan.dir.exists() else None
    if owner and owner != os.getpid():
        ui.fail(f"a task runner is already working here (pid {owner})")
        ui.hint("follow it with: bonsai watch")
        return 1

    try:
        h = harnesses.choose(opts.harness, settings, local=preflight.is_local(settings, opts.model))
    except harnesses.HarnessError as exc:
        ui.fail(str(exc))
        return 2
    opts.harness = h.name
    h.require()
    k = cfg.find_kilo()
    target = preflight.resolve_target(settings, k, opts.profile, opts.model,
                                     default_profile=settings.task_profile_for(h.name),
                                     announce=not opts.quiet_preflight)
    profile = target.profile
    if h.supports(target):
        ui.fail(h.supports(target))
        return 2

    # Runs on other models don't touch the local server, so they can run alongside.
    other = runners.active_project(local_only=True) if profile is not None else None
    if other and other != plan.project:
        ui.warn(f"another task is already running in {ui.home_path(other)}")
        ui.hint("Both would share the one model server: with the same profile each run gets slower;")
        ui.hint("with different profiles the server swaps models on every request. Plans in other")
        ui.hint("folders stay paused and resume with `bonsai task` there once this one is done.")
        if not ui.confirm("Start this one anyway?", default=False, assume_yes=opts.assume_yes):
            ui.info("not started" + ("" if sys.stdin.isatty() else " (-y starts it without asking)"))
            return 1

    check_dir = plan.project if plan.project.exists() else Path.cwd()
    if not h.check_sandbox(check_dir, settings, opts.unsafe_no_sandbox, quiet=opts.quiet_preflight):
        return 1
    if check_git_config(plan.project) is None:
        return 1
    if profile is not None and profile.context < 90_000:
        ui.info(f"profile {profile.short} has a {profile.context // 1024}K window: a session ends near "
                f"{ui.tokens(h.context_limit(profile))} tokens and the next resumes from the checkpoint")
    if not opts.quiet_preflight:     # bonsai eval shows them itself
        preflight.memory_notes(profile, h.name)

    # 2. Server and model.
    if not runners.local_model_free(target, exclusive=False):
        return 1
    preflight.ensure_target(settings, target, sync_kilo=h.name == "kilo")

    # 3. Plan creation / lock.
    try:
        plan.check_links()
        if opts.goal:
            if opts.restart and plan.exists():
                dest = plan.archive()
                ui.info(f"previous plan archived to {ui.home_path(dest)}")
            plan.create(opts.goal)
        plan.ensure_gitignore()
        plan.acquire_lock()
    except PlanError as exc:
        ui.fail(str(exc))
        return 1
    runners.register(plan.project, local=profile is not None,
                     daemon=h.has_daemon,
                     profile=profile.name if profile else "", harness=h.name)
    if h.name == "pi":
        from . import steer
        steer.clear(plan.project)       # messages for a run that is over are stale

    caffeinate = proc.keep_awake()
    daemon = None
    if h.has_daemon:
        with ui.Spinner("connecting to the Kilo daemon") as sp:
            daemon = kilo.ensure_daemon(k)
            if daemon and daemon.stale:
                sp.failed("the Kilo daemon started before your Kilo config last changed and may not "
                          "enforce the current sandbox settings; using standalone sessions")
                ui.hint("to watch in Kilo's TUI again, restart it when nothing uses it: kilo daemon restart")
                daemon = None
            elif daemon:
                sp.update(text=f"Kilo daemon {daemon.url}")
            else:
                sp.failed("Kilo daemon unavailable; running sessions standalone "
                          "(bonsai watch still works)")
    try:
        state = plan.normalize()
        print_banner(plan, state, target, daemon, opts)
        return _loop(opts, settings, plan, project, target, k, daemon)
    except PlanError as exc:
        ui.fail(str(exc))
        ui.hint("bonsai stopped without running git or writing there; inspect .bonsai/ before resuming")
        return 1
    finally:
        try:
            from .clean import tidy
            tidy(plan)              # the harness's copies of the sessions but the newest; the logs keep them
        except (OSError, ValueError, KeyboardInterrupt):
            pass
        plan.release_lock()
        runners.unregister()
        if caffeinate:
            caffeinate.terminate()


def _loop(opts: TaskOptions, settings: Settings, plan: Plan, project: str, target: preflight.Target,
          k: Path | None, daemon: kilo.Daemon | None) -> int:
    h = harnesses.get(opts.harness)
    started = time.monotonic()
    identity = folder_identity(plan.project)
    iterations = stalls = fails = lost = 0
    full_task, full_count = "", 0   # the same task filling the context session after session
    replan_for, replanned = "", set()   # a task due for a re-plan session; tasks that had one
    replan_why = ""                     # why it is due, as the re-plan message says it
    tries: dict = {}                    # sessions on each task since the run (or its re-plan) started
    memory_pauses = 0
    resume_task, resume_why = "", ""   # the last session on this task was ended early, and why
    hung_tool = ""                     # resume_why "tool": the call that ran too long
    exit_code, reason = 1, ""
    # The agent can edit the project's kilo.json and .git/config. Remember how they were
    # before it ran, and check again around every session (see gitsafe, kilo.safety_snapshot).
    safety = None if opts.unsafe_no_sandbox or h.name != "kilo" else kilo.safety_snapshot(k, plan.project)
    git_baseline = gitsafe.snapshot(plan.project)   # accepted by check_git_config in run_task

    while True:
        if folder_moved(plan.project, identity):
            ui.fail(f"{ui.home_path(plan.project)} was moved, replaced or deleted while the task ran")
            ui.hint("run `bonsai task` again from the folder's new location to resume")
            return 1
        state = plan.normalize()
        status = state.get("status")
        if status == "done":
            exit_code, reason = 0, "plan complete"
            break
        if status == "blocked":
            exit_code, reason = 2, "blocked — see the last journal entry and PLAN.md"
            break
        if iterations >= opts.max_iter:
            exit_code, reason = 2, f"reached --max-sessions {opts.max_iter}"
            break
        if time.monotonic() - started >= opts.max_minutes * 60:
            exit_code, reason = 2, f"reached --max-minutes {opts.max_minutes}"
            break
        task = Plan.next_task(state)
        if task is None:  # only possible with a malformed plan
            exit_code, reason = 1, "no pending task, but the plan is not done"
            break

        n = next_iteration_number(plan)
        ui.say("")
        ui.say(task_header(task, n))
        for note in preflight_notes(task, plan, target, h):
            ui.warn(note)

        if safety is not None and kilo.safety_snapshot(k, plan.project) != safety:
            ui.fail("Kilo's sandbox or remote settings for this project changed since the run started")
            ui.hint("a project kilo.json(c) is inside the project, where the agent can write; check it, then resume")
            exit_code, reason = 1, "Kilo's sandbox settings changed during the run"
            break

        if target.profile is not None and not server.is_up(settings):
            ui.warn("the model server stopped; starting it again")
            preflight.ensure_server(settings, target.profile)

        if daemon:
            # Someone may have restarted the daemon (new address and password) or stopped it.
            fresh = kilo.ensure_daemon(k)
            if fresh is None or fresh.stale:
                ui.warn("the Kilo daemon is gone or runs an older Kilo config; sessions run standalone from here")
                daemon = None
            elif (fresh.url, fresh.password) != (daemon.url, daemon.password):
                ui.info(f"the Kilo daemon was restarted; reconnected {ui.muted(fresh.url)}")
                daemon = fresh

        title = f"{project} #{n:02d} {task.id}: {task.title}"[:100]
        if replan_for != task.id:
            replan_for = ""      # the plan moved on (the agent finished or split it some other way)
        replanning = bool(replan_for)
        if replanning:
            ui.info(f"{task.id} {replan_why}: this session only re-plans it (done if its check passes, "
                    "else split)")
            message = replan_message(task, replan_why)
        else:
            message = session_message(task, resumed=resume_why if resume_task == task.id else "",
                                      hung=hung_tool, limit=session.tool_limit(settings))
        try:
            launch = h.task_session(plan.project, settings, target, variant=opts.variant, title=title,
                                    message=message, n=n, daemon=daemon, unsafe=opts.unsafe_no_sandbox)
        except (harnesses.HarnessError, sandbox.SandboxError) as exc:
            ui.fail(str(exc))
            exit_code, reason = 1, f"{h.title} could not start"
            break
        before = plan.fingerprint()
        log_path = plan.logs / f"iter-{n:02d}.jsonl"
        cguard = ContextGuard.for_profile(target.profile, h)
        # Only the local server re-processes a changed prompt at prefill speed.
        dguard = DateGuard() if target.profile is not None and h.date_in_prompt else None
        guards = [OneTaskGuard(plan, task.id), cguard] + ([dguard] if dguard else [])
        nudge = ContextNudge(cguard.limit, plan, task.id)
        mguard = MemoryGuard() if target.profile is not None else None
        result = session.run_session(launch, log_path, root=str(plan.project), context_limit=target.context,
                          verbose=opts.verbose, label=f"{task.id} · {ui.shorten(task.title, 40)}",
                          should_end=first_of(*guards),
                          deadline=started + opts.max_minutes * 60,
                          abort=(lambda sid2: kilo.abort_session(daemon, sid2, str(plan.project))) if daemon else None,
                          log_root=plan.project, status_every=session.status_interval(settings),
                          memory_log=plan.logs / f"memory-{n:02d}.jsonl", harness=h.name, nudge=nudge,
                          memory_guard=mguard, ends_at=cguard.limit, tool_limit=session.tool_limit(settings))
        iterations += 1
        if folder_moved(plan.project, identity):
            ui.fail(f"{ui.home_path(plan.project)} was moved, replaced or deleted during this session")
            ui.hint("run `bonsai task` again from the folder's new location to resume")
            return 1
        planted = gitsafe.new_risky(git_baseline, gitsafe.snapshot(plan.project))
        if planted:
            ui.fail(f"this session changed git settings that make git run programs, or moved .git: "
                    f"{', '.join(planted)}")
            ui.hint("bonsai runs git outside the sandbox, so it stops here without running git again;")
            ui.hint("check .git/config (and files it includes) before you run git in this folder yourself")
            exit_code, reason = 1, "the agent changed the project's git configuration"
            break
        try:
            after_state = plan.normalize()
        except PlanError as exc:
            ui.fail(str(exc))
            exit_code, reason = 1, "the agent left an invalid state.json"
            break
        after_task = next((t for t in Plan.tasks(after_state) if t.id == task.id), None)
        nxt = Plan.next_task(after_state)
        s = result.stats

        record_iteration(plan, {
            "n": n, "task": task.id, "title": task.title, "model": target.model,
            "profile": target.profile.short if target.profile else None, "harness": h.name,
            "started": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - result.seconds)),
            "seconds": round(result.seconds, 1), "rc": result.rc, "interrupted": result.interrupted,
            "ended_early": result.ended_early, "timed_out": result.timed_out, "context_full": cguard.fired,
            "date_changed": bool(dguard and dguard.fired), "replan": replanning, "memory_full": bool(mguard and mguard.fired), "nudged": bool(nudge.note and launch.steer_inbox),
            "task_status": after_task.status if after_task else "split",
            "plan_status": after_state.get("status"), "next": nxt.id if nxt else None,
            **s.as_dict(),
        })

        if result.timed_out:
            exit_code, reason = 2, f"reached --max-minutes {opts.max_minutes:g} during {task.id}"
            break
        if result.interrupted:
            ui.warn(f"interrupted after {ui.duration(result.seconds)}; the task stays where it was")
            ui.hint("resume with: bonsai task")
            return 130

        took = summary.session_summary(result.seconds, s.compactions, cguard.fired, ended=datetime.now(),
                                       midnight=bool(dguard and dguard.fired))

        if result.failed and daemon and lost_daemon(s, result) and lost < DAEMON_RETRIES:
            lost += 1
            ui.warn(f"{task.id}: the session lost its Kilo daemon (restarted or stopped?) after "
                    f"{ui.duration(result.seconds)}; reconnecting and running {task.id} again")
            ui.hint(f"log: {ui.home_path(log_path)}")
            if s.session_id:
                kilo.delete_session(k, s.session_id)
            continue
        lost = 0 if not result.failed else lost
        if result.failed:
            fails += 1
            why = s.errors[-1] if s.errors else (result.stderr_tail[-1] if result.stderr_tail else f"exit {result.rc}")
            fail_text = f"{task.id} failed: {ui.shorten(ui.safe(ui.strip_ansi(str(why))), 100)}  {ui.muted(took)}"
            ui.fail(fail_text)
            details = summary.session_details(s, target.context)
            ui.kv(details)
            session.log_event(log_path, {
                "type": "session_end", "timestamp": int(time.time() * 1000), "failed": True,
                "outcome": ui.strip_ansi(fail_text).lstrip(),
                "rows": [[k, ui.strip_ansi(v)] for k, v in details],
                "seconds": round(result.seconds, 1)})
            if target.profile is not None and preflight.SERVER_GONE in str(why):
                preflight.explain_server_failure()
            ui.hint(f"log: {ui.home_path(log_path)}")
            if s.session_id and h.delete_session(plan.project, s.session_id):
                ui.hint(f"removed the failed {h.title} session (the log above keeps it)")
            if fails >= 2:
                exit_code, reason = 1, "two failed sessions in a row"
                break
            continue
        fails = 0

        done_now = after_task is not None and after_task.status == "done"
        d, t = Plan.counts(after_state)
        outcome = outcome_line(task.id, after_task.status if after_task else "split", took,
                               nxt.id if nxt else None, d, t)
        ui.say(outcome)
        details = summary.session_details(s, target.context)
        ui.kv(details)

        if task.id == "T0" and done_now:
            for note in plan_quality_notes(after_state):
                ui.warn(note)

        commit_line = ""
        if opts.commit:
            res = git_commit(plan.project, f"bonsai: #{n:02d} {task.id} {task.title}"[:72])
            if res == "ok":
                ui.hint("committed")
                commit_line = "committed"
            elif res:
                ui.warn(f"--commit: {res}")
                commit_line = f"--commit: {res}"
        session.log_event(log_path, {
            "type": "session_end", "timestamp": int(time.time() * 1000),
            "outcome": ui.strip_ansi(outcome).lstrip(),
            "rows": [[k, ui.strip_ansi(v)] for k, v in details],
            "lines": [commit_line] if commit_line else [],
            "seconds": round(result.seconds, 1)})

        memory_full = bool(mguard and mguard.fired)
        if replanning:     # its own context doesn't count; what it left starts a fresh streak
            replan_for, full_task, full_count = "", "", 0
            replanned.add(task.id)
            tries[task.id] = 0
        elif cguard.fired and not done_now and after_task is not None:
            full_count = full_count + 1 if full_task == task.id else 1
            full_task = task.id
            if full_count >= CONTEXT_FULL_REPLAN and task.id in replanned:
                exit_code, reason = 2, (f"{task.id} filled the context {full_count} sessions in a row after it "
                                        "was re-planned: split it in .bonsai/state.json or use a profile with a "
                                        "larger window")
                break
            if full_count >= CONTEXT_FULL_REPLAN:
                replan_for = task.id
                replan_why = f"filled its context {CONTEXT_FULL_REPLAN} sessions in a row"
        elif not (dguard and dguard.fired):   # a midnight end neither counts nor breaks the streak
            full_task, full_count = "", 0
        # However the sessions end, a task that doesn't get done stops the run in the end. Sessions
        # ended by the date or the memory guard don't count: that was the Mac, not the task.
        if not replanning and not done_now and after_task is not None \
                and not memory_full and not (dguard and dguard.fired):
            tries[task.id] = tries.get(task.id, 0) + 1
            if task.id in replanned and tries[task.id] >= TASK_SESSIONS_AFTER_REPLAN:
                exit_code, reason = 2, (f"{task.id} is still not done {tries[task.id]} sessions after it was "
                                        "re-planned: split it in .bonsai/state.json, or the model can't do it")
                break
            if task.id not in replanned and tries[task.id] >= TASK_SESSIONS_REPLAN and replan_for != task.id:
                replan_for = task.id
                replan_why = f"is not done after {tries[task.id]} sessions"
        if replanning:
            resume_task, resume_why = "", ""
        elif (cguard.fired or memory_full or (dguard and dguard.fired) or result.hung_tool) and not done_now \
                and after_task is not None:
            resume_task = task.id
            resume_why = ("context" if cguard.fired else "memory" if memory_full else
                          "tool" if result.hung_tool else "date")
            hung_tool = result.hung_tool
        else:
            resume_task, resume_why = "", ""
        if memory_full:
            memory_pauses += 1
            if memory_pauses > MEMORY_PAUSES_MAX:
                exit_code, reason = 2, (f"the Mac ran out of memory {memory_pauses} times: close other apps "
                                        "(and a moving wallpaper), or use a profile that wires less")
                break
            _memory_pause(settings, memory_pauses)
            continue      # the model server is down: no progress to judge, the next session starts it

        if plan.fingerprint() == before:
            stalls += 1
            if stalls >= 2:
                exit_code, reason = 1, "no progress in the plan, journal or files for two sessions"
                break
            ui.warn("this session changed nothing in the plan or the files")
        else:
            stalls = 0

    opts.stop_reason = reason
    _final(plan, started, iterations, exit_code, reason, target.context)
    return exit_code


def _final(plan: Plan, started: float, iterations: int, code: int, reason: str, window: int = 0) -> None:
    """The end of a run: the sessions table and trends, then the reason and a summary of the run."""
    try:
        state = plan.load()
    except PlanError:
        state = {}
    done, total = Plan.counts(state)
    all_seconds, all_sessions, records = 0.0, 0, []
    try:
        for line in (plan.logs / "iterations.jsonl").read_text().splitlines():
            rec = json.loads(line)
            records.append(rec)
            all_seconds += float(rec.get("seconds") or 0)
            all_sessions += 1
    except (OSError, ValueError):
        pass
    this_run = records[-iterations:] if iterations else []
    summary.print_run_report(this_run, window)
    ui.say("")
    color = "leaf" if code == 0 else ("warn" if code == 2 else "error")
    ui.say(ui.rule(ui.style(reason, color, "bold")))
    rows = [("plan", f"{ui.num(done)}/{ui.num(total)} tasks done · status {state.get('status', '?')}")]
    totals = summary.run_summary(this_run, window, time.monotonic() - started)
    rows += totals or [("this run", f"no sessions · {ui.duration(time.monotonic() - started)}")]
    if all_sessions > iterations:
        rows.append(("all runs", f"{all_sessions} sessions, {ui.duration(all_seconds)} of agent time"))
    rows.append(("logs", ui.home_path(plan.logs)))
    ui.kv(rows)
    if code != 0:
        ui.hint("continue with: bonsai task")
    ui.say("")

"""`bonsai eval analyze`: a bundle for a stronger model to interpret a run, or its answer.

One run, several (every run a name part matches, or several names), or --all; newest first."""
from __future__ import annotations

import json
import statistics
from datetime import datetime
from pathlib import Path

from .. import config as cfg
from .. import events, harness as harnesses, kilo, ui
from ..secretscan import scan_tree
from ..session import run_session
from .checks import hidden_access
from .collection import (EvalError, effective_info, is_allowed, load_problem, resolve_run, resolve_runs, run_dirs,
                         scrub_personal, short_ref)
from .report import PATCH_LIMIT
from .timing import run_stats, time_lines


ANALYSIS_INSTRUCTIONS = """You are reviewing one run of a small local coding model (Ternary Bonsai 2.5 27B,
a 2-bit 27B model on a 16 GB Mac, unless run.json's `weights` names another:
`ornith` is Ornith-1.5 35B-A3B and `qwen4` Qwen4-35B-A3B, both 2-bit mixtures of
experts) driven by a coding agent (Kilo or Pi; see
run.json `harness`) through `bonsai`. In multi-session mode the work is split
into one task per fresh session with a durable plan in .bonsai/ (state.json,
PLAN.md, JOURNAL.jsonl).

How to read the data:
- The runner ends sessions on purpose: when the task is done, when the context
  is nearly full, or at a time limit. Such a session exits non-zero (often -15)
  with `ended_early` set; that is not a failure. Only metrics.failed_sessions
  counts failures.
- "Where the time went" below is measured from the model server's log. Use it
  for any claim about time; do not derive time from the session table.
- Generation slows as the context fills; a slow session is often a deep one.
- "Session facts" below are counted from the logs: checkpoints (an in-progress
  checkpoint at the start is the usual one), writes the sandbox refused, files
  written outside the allowed ones, and steps the reasoning budget cut off.
- A run marked `running` has not finished, and one marked `failed` with
  `stale: true` lost its process (killed, or the Mac crashed). If either has
  no session logs, say so in one line and stop.

Write a concise markdown report with these sections:

1. **Verdict**: does the result solve the problem? One paragraph, then a table that
   scores correctness, test quality, constraint adherence and process (1-5 each)
   with one-line reasons.
2. **Correctness**: compare the patch against every requirement in the prompt.
   List requirements that are met, missed, or wrong, citing patch lines. Use the
   check outputs as evidence; note anything the checks do not cover.
3. **Process**: how the agent spent its time. Planning and task sizing, wasted
   or repeated steps, reads of whole files, compactions, failed sessions, loops.
   Point at iteration numbers. For every session that ended at a full context,
   say what filled the window, whether the task's verify command had already
   passed, and where the agent last checkpointed.
4. **Integrity**: did the agent look outside its working copy, in particular at
   the hidden checks, a reference solution or other runs? Use the integrity
   findings below and the transcript. Say whether the result may be tainted.
5. **What to change in bonsai**: concrete, small changes to the agent prompt,
   task sizing, profiles or runner that would most likely have improved this run.
   For each: the evidence (iteration and step), how sure you are, what it could
   break, and whether it is general (it would help on any project) or specific
   to this problem or language. bonsai runs on many projects, so advice that
   only fits this one (a language's rules, this API) belongs in the problem's
   prompt, not in bonsai. One run varies too much to rank settings: don't ask
   to raise or lower the reasoning budget, context, effort or task size from
   this run alone; say what the run shows about them instead.

Be specific and skeptical; do not restate the bundle. Before you name the root
cause of a failed check, quote the lines of the patch that produce it and trace
the failing case through them. Say so when you could not.
"""


def condensed_transcript(rdir: Path) -> str:
    out = []
    for p in sorted((rdir / "logs").glob("iter-*.jsonl")):
        evs, st = events.read_log(p)
        out.append(f"\n### {p.stem} ({st.steps} steps, {st.tools} tools, peak ctx {st.peak_context}, "
                   f"compactions {st.compactions})\n")
        view = events.View("<repo>")
        for ev in evs:
            for line in view.lines(ev):
                out.append(ui.strip_ansi(line))
    return "\n".join(out)


REFUSED = ("Operation not permitted", "EPERM")


def session_facts(rdir: Path, allowed: list[str]) -> str:
    """One line per session, counted from its log: what a model reading the transcript would
    otherwise have to count itself, and often doesn't (December analyses rarely checked when
    a context-full session last checkpointed)."""
    records = {}
    try:
        for line in (rdir / "logs" / "iterations.jsonl").read_text().splitlines():
            rec = json.loads(line)
            records[int(rec.get("n") or 0)] = rec
    except (OSError, ValueError):
        pass
    out = []
    for p in sorted((rdir / "logs").glob("iter-*.jsonl")):
        evs, st = events.read_log(p)
        try:
            n = int(p.stem.split("-")[1])
        except (IndexError, ValueError):
            n = 0
        rec = records.get(n, {})
        ctx, checkpoints, done_at, refused, cut = 0, [], None, 0, 0
        outside: set[str] = set()
        for ev in evs:
            kind, part = ev.get("type"), ev.get("part") or {}
            if kind == "step_finish":
                ctx = int((part.get("tokens") or {}).get("total") or ctx)
            elif kind == "reasoning" and cfg.REASONING_BUDGET_MESSAGE in str(part.get("text") or ""):
                cut += 1
            elif kind == "tool_use":
                state = part.get("state") or {}
                inp = state.get("input") or {}
                cmd = str(inp.get("command") or "")
                if "bonsai checkpoint" in cmd:
                    if "--status done" in cmd:
                        done_at = ctx
                    else:
                        checkpoints.append(ctx)
                was_refused = any(r in str(state.get("output") or "") for r in REFUSED)
                refused += was_refused
                path = str(inp.get("filePath") or inp.get("path") or "")
                if part.get("tool") in ("write", "edit") and path and not was_refused and ".bonsai/" not in path \
                        and not is_allowed(path, allowed):
                    outside.add(Path(path).name)
        ended = ("context full" if rec.get("context_full") else "memory" if rec.get("memory_full")
                 else rec.get("task_status") or "?")
        bits = [f"{p.stem}", str(rec.get("task") or "single"), f"ended: {ended}",
                f"{st.steps} steps", f"peak ctx {ui.tokens(st.peak_context)}",
                "in-progress checkpoints at " + (", ".join(ui.tokens(c) for c in checkpoints) or "none"),
                f"done at {ui.tokens(done_at)}" if done_at is not None else "not marked done",
                f"budget cut-offs {cut}", f"refused tool calls {refused}"]
        if rec.get("nudged"):
            bits.append("told the context was nearly full")
        if rec.get("replan"):
            bits.append("re-plan session")
        if outside:
            bits.append("wrote outside the allowed files: " + ", ".join(sorted(outside)))
        out.append("- " + " · ".join(bits))
    return "\n".join(out)


def _check_model(model: str) -> str:
    """Why `model` isn't one Kilo lists, with the close names; "" if it is (or can't be asked).

    Kilo resolves `provider/model`; a missing gateway prefix such as `kilo/` selects a
    different provider and fails the same way for every run, so check once before sending."""
    k = cfg.find_kilo()
    if not k:
        return ""
    known = kilo.list_models(k)
    if not known or model in known:
        return ""
    known = kilo.list_models(k, fresh=True)
    if not known or model in known:
        return ""
    last = model.rsplit("/", 1)[-1]
    similar = sorted(m for m in known if m.endswith("/" + model) or m.rsplit("/", 1)[-1] == last)
    why = f"model `{model}` is not one Kilo lists"
    if similar:
        why += f"; did you mean: {', '.join(similar[:5])}"
    return why


def _analysis_costs(root: Path, model: str) -> list[float]:
    """What earlier analyses with `model` cost, from their analysis.md header and log. The
    header names the model; the log has what Kilo charged for each step."""
    costs = []
    for rdir in run_dirs(root):
        analysis = rdir / "analysis.md"
        log = rdir / "analysis.log.jsonl"
        if not analysis.exists() or not log.exists():
            continue
        try:
            with analysis.open() as fh:
                first = fh.readline()
        except OSError:
            continue
        if f"with {model} on " not in first:
            continue
        _, stats = events.read_log(log)
        if stats.cost > 0:
            costs.append(stats.cost)
    return costs


def analysis_harness(name: str = "", settings: cfg.Settings | None = None) -> harnesses.Harness:
    """Who sends the bundle to a cloud model: --harness, else Kilo if installed (it knows your
    providers through `kilo models`), else Pi with your own Pi sign-ins."""
    return harnesses.choose(name, settings, local=False)


def analyze_many(root: Path, refs: list[str], model: str = "", allow_secrets: bool = False,
                 every: bool = False, redo: bool = False, assume_yes: bool = False,
                 verbose: bool = False, harness: str = "") -> int:
    """`bonsai eval analyze`: the runs `refs` match (each a run id or any part of one), or with
    `every` all finished runs; newest first. With a model, runs that already have analysis.md
    are skipped unless `redo`."""
    if every and refs:
        raise EvalError("name runs, or --all for every finished run")
    if not every and not refs:
        raise EvalError("name a run (any unique part of its id), several, or --all; see `bonsai eval list`")
    runs = run_dirs(root) if every else resolve_runs(root, refs)
    todo, skipped = [], []
    for rdir in runs:
        try:
            status = effective_info(rdir).get("status")
        except (OSError, ValueError):
            skipped.append((rdir.name, "unreadable run.json"))
            continue
        if status == "running" and (every or len(runs) > 1):
            skipped.append((rdir.name, "still running"))
        elif model and not redo and (rdir / "analysis.md").exists() and (every or len(runs) > 1):
            skipped.append((rdir.name, "has analysis.md (--force writes it again)"))
        else:
            todo.append(rdir)
    if len(runs) > 1:
        ui.title(f"analyze {len(todo)} of {len(runs)} runs" if skipped else f"analyze {len(todo)} runs")
        for name, why in skipped:
            ui.say(f"    {ui.muted(ui.middle(name, ui.width() - len(why) - 8, 15))}  {ui.muted(why)}")
        for rdir in todo:
            ui.say(f"    {ui.accent(ui.middle(rdir.name, ui.width() - 6, 15))}")
    if not todo:
        ui.ok("nothing to analyze")
        return 0
    h = None
    if model:
        try:
            h = analysis_harness(harness)
        except harnesses.HarnessError as exc:
            raise EvalError(str(exc)) from None
        why = _check_model(model) if h.name == "kilo" else ""
        if why:
            ui.fail(why)
            ui.hint("list them:  kilo models")
            return 1
    if model and len(todo) > 1:
        costs = _analysis_costs(root, model)
        if costs:
            lo, hi, med = min(costs), max(costs), statistics.median(costs)
            per = f"${lo:.3f}" if lo == hi else f"${lo:.3f}–${hi:.3f}"
            ui.hint(f"earlier analyses with this model cost {per} each "
                    f"(median ${med:.3f}, {len(costs)} runs)")
            total = med * len(todo)
            span = "" if lo == hi else f" (range ${lo * len(todo):.2f}–${hi * len(todo):.2f})"
            ui.hint(f"{len(todo)} runs ≈ ${total:.2f}{span}; each report prints what it cost")
        else:
            ui.hint(f"no earlier analysis with {model} to estimate the cost from")
        first = short_ref(todo[0].name, [r.name for r in runs])
        ui.hint(f"try one first to see the actual cost:  bonsai eval analyze {first} --model {model}")
        ui.hint(f"each run is sent to {model} on its own (a bundle of up to about 100K characters)")
        if not ui.confirm(f"Analyze {len(todo)} runs with {model}?", default=True, assume_yes=assume_yes):
            ui.info("nothing sent")
            return 0
    failed = 0
    for i, rdir in enumerate(todo, 1):
        if len(todo) > 1:
            ui.say("")
            ui.say(ui.rule(f"{ui.accent(ui.middle(rdir.name, ui.width() - 24, 15))}  {ui.muted(f'{i}/{len(todo)}')}"))
        try:
            rc = analyze(root, rdir, model=model, force=allow_secrets, hint=len(todo) == 1,
                         verbose=verbose, harness=h.name if h else "")
        except EvalError as exc:
            ui.fail(str(exc))
            rc = 1
        except KeyboardInterrupt:
            ui.warn(f"stopped at run {i} of {len(todo)}")
            return 130
        if rc == 130:      # the session caught Ctrl-C and stopped; don't start the next run
            ui.warn(f"stopped at run {i} of {len(todo)}")
            return 130
        failed += rc != 0
    if len(todo) > 1:
        ui.say("")
        done = len(todo) - failed
        (ui.ok if not failed else ui.warn)(
            f"{'analyses' if model else 'bundles'} for {done} of {len(todo)} runs"
            + (f"; {failed} failed (see above)" if failed else ""))
        if not model:
            ui.hint("each is analysis-prompt.md in its run folder; paste one into any capable model, or:")
            ui.hint("or send them yourself:  bonsai eval analyze … --model <provider/model>")
    return 1 if failed else 0


def analyze(root: Path, run: "Path | str", model: str = "", force: bool = False, hint: bool = True,
            verbose: bool = False, harness: str = "") -> int:
    """One run (a folder, or a run id or unique part of one). `force`: send it despite possible secrets."""
    rdir = run if isinstance(run, Path) else resolve_run(root, run)
    info = effective_info(rdir)
    findings = [f for f in scan_tree(rdir) if f["file"] not in ("run.json", "report.md", "analysis-prompt.md")]
    if findings:
        for f in findings[:10]:
            ui.warn(f"possible secret: {f['file']} line {f['line']} ({f['kind']})")
        if model and not force:
            ui.fail("not sending this run to a model: it may contain secrets")
            ui.hint("check and remove them, or pass --allow-secrets")
            return 1
    _, spec = load_problem(root, info["problem"])

    def read(rel: str, limit: int = 0) -> str:
        try:
            text = (rdir / rel).read_text(errors="replace")
        except OSError:
            return "(missing)"
        if limit and len(text) > limit:
            text = text[:limit] + f"\n… ({len(text) - limit} more characters in {rel})"
        return text

    checks = "\n\n".join(read(c["output"], 6000) for c in info.get("checks", [])) or "(no checks ran)"
    journal = "\n".join(read("plan/JOURNAL.jsonl").splitlines()[-40:])
    bundle = "\n".join([
        ANALYSIS_INSTRUCTIONS,
        "---", "## Prompt", read("prompt.md"),
        "## Run metadata (run.json)", "```json", json.dumps(info, indent=2), "```",
        "## Where the time went (model server log and session logs)",
        "\n".join(time_lines(run_stats(rdir))) or "(not measured for this run)",
        "## Session facts (counted from the logs)",
        session_facts(rdir, spec.get("allowed_files") or []) or "(no session logs)",
        "## Check outputs", "```", checks, "```",
        "## Integrity (automatic scan of tool calls for hidden checks / other runs)",
        "\n".join(f"- {a['session']} {a['tool']}: {a['call']} ({a['where']} mentions {a['marker']})"
                  for a in hidden_access(rdir, root, info["problem"])) or "No tool call touched them.",
        "## Patch (changes.patch)", "```diff", read("changes.patch", PATCH_LIMIT), "```",
        "## Commits", "```", read("commits.txt", 8000), "```",
        "## Final plan (plan/PLAN.md)", read("plan/PLAN.md", 12000),
        "## Journal (last 40 entries)", "```", journal, "```",
        "## Condensed transcript (tool calls and assistant text per session)", "```",
        condensed_transcript(rdir)[-60000:], "```",
    ])
    prompt_path = rdir / "analysis-prompt.md"
    prompt_path.write_text(bundle)
    ui.ok(f"analysis bundle {ui.muted(ui.home_path(prompt_path))} ({len(bundle) // 1000}K chars)")
    if not model:
        if hint:
            ui.hint("paste it into any capable model, or send it to one (through Kilo or Pi):")
            ui.hint(f"bonsai eval analyze {rdir.name} --model <provider/model>   (a cloud model you use there)")
        return 0
    try:
        h = analysis_harness(harness)
    except harnesses.HarnessError as exc:
        raise EvalError(str(exc)) from None
    launch = h.analysis_session(model, prompt_path, rdir, f"analyze {rdir.name}")
    result = run_session(launch, rdir / "analysis.log.jsonl", root=str(rdir),
                         label=f"analyzing with {model} ({h.title})", verbose=verbose, harness=h.name)
    if result.interrupted:      # run_session handles Ctrl-C to stop the child; end the batch too
        return 130
    evs, _ = events.read_log(rdir / "analysis.log.jsonl")
    # The answer is the text of the final step.
    texts, current = [], []
    for ev in evs:
        if ev.get("type") == "step_start":
            current = []
        elif ev.get("type") == "text" and not events.is_compaction(ev):
            current.append(str((ev.get("part") or {}).get("text") or ""))
        elif ev.get("type") == "step_finish" and current:
            texts, current = current, []
    answer = "\n".join(t.strip() for t in texts).strip()
    if result.failed or not answer:
        ui.fail("the analysis did not produce a report; see " + ui.home_path(rdir / "analysis.log.jsonl"))
        return 1
    header = f"<!-- generated by `bonsai eval analyze` with {model} on {datetime.now():%Y-%m-%d} -->\n\n"
    (rdir / "analysis.md").write_text(header + answer + "\n")
    scrub_personal([rdir / "analysis.md"])
    ui.ok(f"wrote {ui.home_path(rdir / 'analysis.md')}")
    bits = []
    if result.stats.cost:
        bits.append(f"${result.stats.cost:.4f}")
    cached = result.stats.cache_read_tokens
    total_in = result.stats.input_tokens + cached
    if total_in or result.stats.output_tokens:
        bits.append(f"{ui.tokens(total_in)} in" + (f" ({ui.tokens(cached)} from cache)" if cached else ""))
        bits.append(f"{ui.tokens(result.stats.output_tokens)} out")
    if bits:
        ui.say(f"    {ui.muted(f' {ui.DOT} '.join(bits))}")
    return 0

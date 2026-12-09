"""`bonsai eval info [problem|suite]`: what a problem or a suite is, from its own files.

Everything shown is read from what is already there: problem.json, PROMPT.md and the
check/ folder of a problem, the comment lines of a suite file (its description and the
heading above each group of lines), its `profile` and `price` lines, and run.json of the
runs that exist. Nothing is run and nothing is written. Without a name: every problem
and suite in one line each.
"""
from __future__ import annotations

import re
import statistics
import textwrap
from pathlib import Path

from .. import ui
from ..config import Settings, machine_tag_of
from . import suites
from .collection import EvalError, load_problem, problem_names, read_info, run_dirs

DIFFICULTY = re.compile(r"^(easy|medium|hard|easy-medium|medium-hard|easy to medium|medium to large)\s*:\s*",
                        re.I)
SUMMARY_COUNTS = re.compile(r"(\d+) passed(?:, (\d+) failed)?")


def first_sentence(lines: list[str], limit: int = 90) -> str:
    """The first sentence of a comment block (its lines up to the first blank one), cut at a
    word with '…' past `limit` characters."""
    block = []
    for line in lines:
        if not line.strip():
            break
        block.append(line.strip())
    text = " ".join(block)
    m = re.search(r"[.?!](\s|$)", text)
    text = text[:m.start() + 1] if m else text
    if len(text) <= limit:
        return text
    cut = text[:limit - 1]
    if text[limit - 1] != " ":       # mid-word: drop the partial word
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(",;: ") + " …"


def _wrap(text: str, indent: int = 4) -> None:
    for line in textwrap.wrap(" ".join(text.split()), max(40, min(ui.width(), 100) - indent)):
        ui.say(" " * indent + line)


def _split_description(text: str) -> tuple[str, str]:
    """'medium: RFC 6901 …' → ('medium', 'RFC 6901 …')."""
    m = DIFFICULTY.match(text or "")
    return (m.group(1).lower(), text[m.end():]) if m else ("", text or "")


def _prompt_lead(path: Path, limit: int = 500) -> tuple[str, int]:
    """The prompt's first paragraphs, up to about `limit` characters, and its length in words."""
    try:
        text = path.read_text(errors="replace")
    except OSError:
        return "", 0
    paragraphs = [p for p in re.split(r"\n\s*\n", text.strip()) if p.strip() and not p.lstrip().startswith("#")]
    lead = ""
    for p in paragraphs:
        if lead and len(lead) + len(p) > limit:
            break
        lead = (lead + " " if lead else "") + " ".join(p.split())
    return (lead if len(lead) <= limit else lead[:limit - 1].rsplit(" ", 1)[0] + " …"), len(text.split())


def _problem_runs(root: Path, name: str) -> list[tuple[Path, dict]]:
    out = []
    for rdir in run_dirs(root):
        try:
            info = read_info(rdir)
        except (OSError, ValueError):
            continue
        if info.get("problem") == name:
            out.append((rdir, info))
    return out


def _hidden_total(runs: list[tuple[Path, dict]]) -> dict[str, int]:
    """How many tests each check counts, from the newest run whose summary says
    `N passed, M failed` (problem.json doesn't record it)."""
    out: dict[str, int] = {}
    for _, info in runs:
        for c in info.get("checks") or []:
            m = SUMMARY_COUNTS.search(c.get("summary") or "")
            if m and c.get("name") not in out:
                out[c["name"]] = int(m.group(1)) + int(m.group(2) or 0)
    return out


def _who(info: dict) -> str:
    who = info.get("profile") or (info.get("model") or "").split("/")[-1] or "?"
    return f"{who} · {info.get('harness') or 'kilo'}"


def _passed_all(info: dict) -> bool:
    checks = info.get("checks") or []
    return bool(checks) and all(c.get("passed") for c in checks)


def _results(runs: list[tuple[Path, dict]]) -> None:
    """One row per machine, mode and setup: runs, how many passed every check, median time."""
    groups: dict[tuple, list[dict]] = {}
    for _, info in runs:
        if info.get("status") not in suites.DONE:
            continue
        machine = info.get("machine_tag") or (machine_tag_of(info["machine"]) if info.get("machine") else "unknown")
        key = (machine, info.get("mode") or "?", _who(info))
        groups.setdefault(key, []).append(info)
    if not groups:
        ui.hint("no finished run yet")
        return
    rows = []
    for (machine, mode, who), infos in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        ok = sum(1 for i in infos if _passed_all(i))
        secs = [i.get("seconds") or (i.get("metrics") or {}).get("seconds") for i in infos]
        secs = [s for s in secs if s]
        verdict = f"{ok}/{len(infos)}"
        rows.append([machine, mode, who, str(len(infos)),
                     ui.leaf(verdict) if ok == len(infos) else ui.warn_text(verdict) if ok else ui.error_text(verdict),
                     ui.duration(statistics.median(secs)) if secs else "–"])
    ui.table(["machine", "mode", "setup", "runs", "all checks", "median time"], rows[:10], align="lllrrr", indent=4)
    if len(rows) > 10:
        ui.hint(f"and {len(rows) - 10} more setups: bonsai eval list")


def _used_by(root: Path, name: str, settings: Settings) -> list[str]:
    out = []
    for s in suites.names(root):
        try:
            suite = suites.parse(root, s, settings, check_models=False)
        except EvalError:
            continue
        lines = [e for e in suite.entries if e.problem == name]
        if lines:
            out.append(f"{s} {ui.muted('×' + str(len(lines)))}" if len(lines) > 1 else s)
    return out


def problem_info(root: Path, name: str, settings: Settings) -> int:
    pdir, spec = load_problem(root, name)
    level, what = _split_description(spec.get("description", ""))
    ui.title(f"problem {name}" + (f"  {ui.muted(level)}" if level else ""))
    _wrap(what)
    ui.say("")
    runs = _problem_runs(root, name)
    repo = spec.get("repo", "")
    if repo and not re.match(r"[a-z]+://|git@", repo):
        folder = pdir / repo
        files = [p for p in folder.rglob("*") if p.is_file()] if folder.is_dir() else []
        source = f"{repo}/ in the problem folder, {len(files)} files, commit {spec.get('commit', '?')}"
    else:
        source = f"{repo} at {spec.get('commit', '?')}"
    totals = _hidden_total(runs)
    checks = [c.get("name", "?") + (ui.muted(f" ({totals[c.get('name')]})") if c.get("name") in totals else "")
              for c in spec.get("checks") or []]
    limit = spec.get("max_minutes")
    rows = [("source", source),
            ("checks", ", ".join(checks) or ui.muted("none")),
            ("may change", ", ".join(spec.get("allowed_files") or []) or ui.muted("anything")),
            ("sessions", f"at most {spec['max_iter']} in multi mode" if spec.get("max_iter") else "–"),
            ("time limit", ui.duration(limit * 60) if limit else ui.muted("24 h (the default)"))]
    if (pdir / "check" / "reference.patch").is_file():
        patch = (pdir / "check" / "reference.patch").read_text(errors="replace").splitlines()
        added = sum(1 for line in patch if line.startswith("+") and not line.startswith("+++"))
        rows.append(("reference", f"check/reference.patch, {added} lines added"))
    used = _used_by(root, name, settings)
    if used:
        rows.append(("in suites", ", ".join(used)))
    ui.kv(rows)
    lead, words = _prompt_lead(pdir / (spec.get("prompt") or "PROMPT.md"))
    if lead:
        prompt_file = spec.get("prompt") or "PROMPT.md"
        ui.heading("The prompt  " + ui.muted(f"{words} words, {prompt_file}"))
        for line in textwrap.wrap(lead, max(40, min(ui.width(), 100) - 6)):
            ui.say("    " + ui.muted("│ ") + line)
    ui.heading(f"Results  {ui.muted(f'{len(runs)} runs in runs/')}" if runs else "Results")
    _results(runs)
    ui.say("")
    ui.hint(f"try it:  bonsai eval run {name} --dry-run      validate its checks:  bonsai eval check {name}")
    ui.say("")
    return 0


# --------------------------------------------------------------------------
# Suites

def _heading(block: list[str]) -> str:
    """A comment block above suite lines as a heading: its first sentence, without its number."""
    return first_sentence([re.sub(r"^\(?\d+[.)]\s*", "", block[0]), *block[1:]], 100)


def _sections(path: Path) -> dict[int, str]:
    """The heading of each line: the first line of the comment block above it, without its
    number ('# 1. Speed and memory …' → 'Speed and memory …'). The block at the top of the file
    is the suite's description, not a heading."""
    lines = path.read_text().splitlines()
    out, heading, block, top = {}, "", [], True
    for n, raw in enumerate(lines, 1):
        text = raw.strip()
        if text.startswith("#"):
            block.append(text.lstrip("#").strip())
            continue
        if not text:
            if top and block:
                top = False         # the description ends at the first blank line after it
            elif block:
                heading = _heading(block)
            block = []
            continue
        if block and not top:
            heading = _heading(block)
        top, block = False, []
        if not text.startswith(("profile ", "price ")):
            out[n] = heading
    return out


def _span(minutes: float) -> str:
    """90 → '1.5 h', 26 → '26 min'."""
    return f"{minutes / 60:.3g} h" if minutes >= 60 else f"{minutes:.0f} min"


def _limit(root: Path, e: suites.Entry) -> float:
    return suites._limit_minutes(root, e)


def suite_info(root: Path, name: str, settings: Settings) -> int:
    suite = suites.parse(root, name, settings, check_models=False)
    path = suites.suite_file(root, name)
    tags = [f"{len(suite.entries)} lines"]
    if suite.retired:
        tags.insert(0, ui.warn_text("retired"))
    if name == suites.FIRST:
        tags.insert(0, ui.leaf(START))
    ui.title(f"suite {name}  " + "  ".join(tags[:-1] + [ui.muted(tags[-1])]))
    about = [line for line in suite.about
             if not re.match(r"(Start or continue|Progress|Share the results):\s+bonsai eval\b", line)]
    about = [line for i, line in enumerate(about) if line.strip() or (i and about[i - 1].strip())]
    while about and not about[-1].strip():
        about.pop()
    for line in about:
        ui.say(ui.clip("    " + line if line.strip() else ""))
    sections = _sections(path)
    ui.heading("Lines")
    groups: list[tuple[str, list]] = []
    for i, e in enumerate(suite.entries, 1):
        heading = sections.get(e.line, "")
        if not groups or heading != groups[-1][0]:
            groups.append((heading, []))
        if e.kind == "bench":
            row = [str(i), "bench", "", e.profile, ", ".join(suites._k(x) for x in e.size_list) + " tokens"]
        else:
            extra = [f"effort {e.variant}"] if e.variant != "high" else []
            if e.no_compact:
                extra.append("no compaction")
            extra.append("≤ " + _span(_limit(root, e)))
            row = [str(i), e.problem, e.mode, e.who, e.error or ", ".join(extra)]
        groups[-1][1].append((row, bool(e.error)))
    widths = [max(len(r[c]) for _, rows in groups for r, _ in rows) for c in range(4)]
    for g, (heading, rows) in enumerate(groups):
        if heading:
            if g:
                ui.say("")
            ui.say(ui.clip("    " + ui.style(heading, "trunk")))
        for (n, what, mode, who, extra), bad in rows:
            ui.say(ui.clip(f"    {ui.muted(n.rjust(widths[0]))}  {ui.accent(what.ljust(widths[1]))}  "
                           f"{mode.ljust(widths[2])}  {who.ljust(widths[3])}  "
                           + (ui.error_text(extra) if bad else ui.muted(extra))))
    facts = []
    runs = [e for e in suite.entries if e.kind != "bench" and not e.error]
    benches = [e for e in suite.entries if e.kind == "bench" and not e.error]
    if benches:
        facts.append(("benchmarks", f"{len(benches)}, about "
                      + _span(sum(suites.bench_minutes(suite, e) for e in benches))))
    if runs:
        facts.append(("agent runs", f"{len(runs)}, at most {_span(sum(_limit(root, e) for e in runs))} "
                      "together (their time limits)"))
    for pname, p in suite.profiles.items():
        facts.append((f"profile {pname}", f"{ui.ctx(p.context)} · {p.kv} KV · ~{p.wired_gb:g} GB wired"
                      + (f" · -ub {p.ubatch}" if p.ubatch else "")))
    for model, price in suite.prices.items():
        cache = f", cached ${price.cache_read:g}" if price.cache_read is not None else ""
        facts.append(("price", f"{model}: ${price.input:g} in, ${price.output:g} out{cache} per million tokens"))
    passes = suites.read_passes(root, name)
    if passes:
        latest = passes[0]
        status = suites.pass_status(root, latest) if latest.id != suites.LEGACY else "before passes had ids"
        facts.append(("passes", f"{len(passes)}; latest {latest.id} ({status})"))
        for r in passes:
            for fname in ("analysis.md", "report.md"):
                doc = suites.passes_dir(root, name) / r.id / fname
                if doc.is_file():
                    facts.append(("written up" if fname == "analysis.md" else "report",
                                  ui.home_path(doc)))
                    break
            else:
                continue
            break
    facts.append(("file", ui.home_path(path)))
    ui.heading("About")
    ui.kv(facts)
    for error in suite.errors:
        ui.warn(error)
    ui.say("")
    if suite.retired:
        ui.hint(f"retired: its runs and passes stay readable;  bonsai eval list {name}")
    else:
        ui.hint(f"what is done:  bonsai eval list {name}      start or continue:  bonsai eval run {name}")
    ui.say("")
    return 0


# --------------------------------------------------------------------------

def _rows(rows: list[tuple[str, str, str]]) -> None:
    """name, a short tag, a description cut to the terminal's width."""
    if not rows:
        ui.hint("none yet")
        return
    w0 = max(len(r[0]) for r in rows)
    w1 = max(len(r[1]) for r in rows)
    room = max(30, min(ui.width(), 140) - 4 - w0 - 2 - (w1 + 2 if w1 else 0))
    for name, tag, what in rows:
        tag_text = (ui.leaf(tag.ljust(w1)) if tag == START else ui.muted(tag.ljust(w1))) + "  " if w1 else ""
        ui.say(f"    {ui.accent(name.ljust(w0))}  {tag_text}{ui.muted(ui.shorten(what, room))}")


START = "start here"


def catalogue(root: Path, settings: Settings) -> int:
    """Every problem and suite, one line each."""
    ui.title(f"Evals  {ui.muted(ui.home_path(root))}")
    ui.heading("Problems")
    rows = []
    for name in problem_names(root):
        _, spec = load_problem(root, name)
        level, what = _split_description(spec.get("description", ""))
        rows.append((name, level, what))
    _rows(rows)
    ui.heading("Suites")
    rows = []
    for name in suites.names(root):
        try:
            about = suites._about(suites.suite_file(root, name).read_text().splitlines())
        except OSError:
            about = []
        rows.append((name, START if name == suites.FIRST else "", first_sentence(about, 200)))
    _rows(rows)
    retired = suites.retired_names(root)
    if retired:
        ui.hint("retired: " + ", ".join(retired))
    ui.say("")
    ui.hint("more on one:  bonsai eval info <problem|suite>")
    ui.say("")
    return 0


def info(root: Path, name: str, settings: Settings) -> int:
    if not name:
        return catalogue(root, settings)
    is_suite, is_problem = suites.exists(root, name), name in problem_names(root)
    if is_suite and is_problem:
        raise EvalError(f"`{name}` is both a problem and a suite; rename one of them")
    if is_suite:
        return suite_info(root, name, settings)
    if is_problem:
        return problem_info(root, name, settings)
    raise EvalError(f"no problem or suite `{name}`; see: bonsai eval info")

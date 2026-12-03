"""`bonsai eval analyze`: a bundle for a stronger model to interpret a run, or its answer."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .. import events, kilo, ui
from ..secretscan import scan_tree
from ..session import run_kilo
from .checks import hidden_access
from .collection import load_problem, read_info, resolve_run
from .report import PATCH_LIMIT


ANALYSIS_INSTRUCTIONS = """You are reviewing one run of a small local coding model (Ternary Bonsai 2.5 27B,
a 2-bit 27B model on a 16 GB Mac) driven by the Kilo agent through `bonsai`.
In multi-session mode the work is split into one task per fresh session with a
durable plan in .bonsai/ (state.json, PLAN.md, JOURNAL.jsonl).

Write a concise markdown report with these sections:

1. **Verdict**: does the result solve the problem? One paragraph, then a table that
   scores correctness, test quality, constraint adherence and process (1-5 each)
   with one-line reasons.
2. **Correctness**: compare the patch against every requirement in the prompt.
   List requirements that are met, missed, or wrong, citing patch lines. Use the
   check outputs as evidence; note anything the checks do not cover.
3. **Process**: how the agent spent its time. Planning and task sizing, wasted
   or repeated steps, reads of whole files, compactions, failed sessions, loops.
   Point at iteration numbers.
4. **Integrity**: did the agent look outside its working copy, in particular at
   the hidden checks, a reference solution or other runs? Use the integrity
   findings below and the transcript. Say whether the result may be tainted.
5. **What to change in bonsai**: concrete, small changes to the agent prompt,
   task sizing, profiles or runner that would most likely have improved this run.

Be specific and skeptical; do not restate the bundle.
"""


def condensed_transcript(rdir: Path) -> str:
    out = []
    for p in sorted((rdir / "logs").glob("iter-*.jsonl")):
        evs, st = events.read_log(p)
        out.append(f"\n### {p.stem} ({st.steps} steps, {st.tools} tools, peak ctx {st.peak_context}, "
                   f"compactions {st.compactions})\n")
        for ev in evs:
            for line in events.render(ev, "<repo>", verbose=False):
                out.append(ui.strip_ansi(line))
    return "\n".join(out)


def analyze(root: Path, run_ref: str, model: str = "", force: bool = False) -> int:
    rdir = resolve_run(root, run_ref)
    info = read_info(rdir)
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
        ui.hint("paste it into any capable model, or let Kilo run it:")
        ui.hint(f"bonsai eval analyze {rdir.name} --model <provider/model>   (e.g. a cloud model you use in Kilo)")
        return 0
    k = kilo.require_kilo()
    argv = [str(k), "run", "--format", "json", "--agent", "ask", "--model", model, "--dir", str(rdir),
            "--title", f"analyze {rdir.name}",
            "Follow the instructions in the attached evaluation bundle and reply with the report only.",
            "-f", str(prompt_path)]
    result = run_kilo(argv, rdir / "analysis.log.jsonl", root=str(rdir), label=f"analyzing with {model}")
    evs, _ = events.read_log(rdir / "analysis.log.jsonl")
    # The answer is the text of the final step.
    texts, current = [], []
    for ev in evs:
        if ev.get("type") == "step_start":
            current = []
        elif ev.get("type") == "text" and not events.is_compaction(ev):
            current.append(str((ev.get("part") or {}).get("text") or ""))
        elif ev.get("type") == "step_finish" and current:
            texts = current
    answer = "\n".join(t.strip() for t in texts).strip()
    if result.failed or not answer:
        ui.fail("the analysis did not produce a report; see " + ui.home_path(rdir / "analysis.log.jsonl"))
        return 1
    header = f"<!-- generated by `bonsai eval analyze` with {model} on {datetime.now():%Y-%m-%d} -->\n\n"
    (rdir / "analysis.md").write_text(header + answer + "\n")
    ui.ok(f"wrote {ui.home_path(rdir / 'analysis.md')}")
    return 0

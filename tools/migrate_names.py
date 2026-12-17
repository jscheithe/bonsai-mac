#!/usr/bin/env python3
"""Rename runs, benchmarks and passes to the names bonsai 0.7 gives them.

0.7 names model and profile apart: a run is `…-single-pi-bonsai-fast` where it was
`…-single-pi-fast`, a benchmark file `…-m1pro-16g-bonsai-lite.json`, the pass of a suite
whose lines follow the chosen model `…-m1pro-16g-bonsai`; run.json and a benchmark's file
say `"model": "qwen4", "model_name": "Qwen4 35B-A3B", "quant": "UD-IQ2_XXS", "profile":
"fast"`. This rewrites
older records that way and fixes every reference to a renamed id: a run's `suite_run`, the
pass's file and folder, report.md files and analyses under evals/ and docs/, and
runs/README.md. Raw logs (logs/, plan/, checks/) keep the old names.

    python3 tools/migrate_names.py                  # what would change (nothing is written)
    python3 tools/migrate_names.py 16g-defaults …   # only these suites' runs, benches, passes
    python3 tools/migrate_names.py --apply …        # do it; then `git add -A evals docs`

Skips runs under dev/; --apply refuses while an eval run or `bonsai task` is going on. Running it twice changes
nothing the second time.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bonsai import config as cfg  # noqa: E402
from bonsai.evals import names, suites  # noqa: E402

SLUG = re.compile(r"[^a-z0-9.]+")


def _slug(text: str) -> str:
    return SLUG.sub("-", text.lower()).strip("-")


def _read(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write(path: Path, data: dict) -> None:
    # as bonsai writes them: run.json in UTF-8, pass and benchmark records in ASCII
    path.write_text(json.dumps(data, indent=2, ensure_ascii=path.name != "run.json") + "\n")


def _renamed(old_id: str, old_slug: str, new_slug: str) -> str | None:
    """old_id with its trailing model/profile slug (and any -N) replaced, or None if it
    doesn't end with that slug."""
    m = re.fullmatch(rf"(.*)-{re.escape(old_slug)}(-\d+)?", old_id)
    if not m:
        return None
    return f"{m.group(1)}-{new_slug}{m.group(2) or ''}"


class Plan:
    def __init__(self, evals: Path, only: list[str]):
        self.evals = evals
        from bonsai import runners
        self.live = runners.live_projects()      # working copies of runs going on now
        self.only = set(only)
        self.renames: dict[str, str] = {}     # old id -> new id (runs, passes), for references
        self.moves: list[tuple[Path, Path]] = []
        self.writes: list[tuple[Path, dict]] = []
        self.texts: list[tuple[Path, str]] = []
        self.notes: list[str] = []

    def wanted(self, suite: str | None) -> bool:
        return not self.only or (suite or "") in self.only

    # -- passes ------------------------------------------------------------
    def passes(self) -> None:
        settings = cfg.Settings.load()
        root = self.evals / "passes"
        for sdir in sorted(p for p in root.iterdir() if p.is_dir() and p.name != "dev") if root.is_dir() else []:
            if not self.wanted(sdir.name):
                continue
            try:
                follows = suites.follows_model(suites.parse(self.evals, sdir.name, settings, check_models=False))
            except Exception as exc:     # a suite file gone or unreadable: its passes stay as they are
                self.notes.append(f"passes of {sdir.name}: left as they are ({exc})")
                continue
            for f in sorted(sdir.glob("*.json")):
                data = _read(f)
                if data is None:
                    continue
                pid = data.get("id") or f.stem
                if not follows or pid.endswith(tuple(f"-{k}" for k in cfg.FAMILIES)):
                    continue
                model = data.get("model") or cfg.DEFAULT_FAMILY    # before models, every pass ran on Bonsai
                new = f"{pid}-{model}"
                self.renames[pid] = new
                data = dict(data, id=new, model=model)
                self.writes.append((f.with_name(new + ".json"), data))
                self.moves.append((f, f.with_name(new + ".json")))
                if (sdir / pid).is_dir():
                    self.moves.append((sdir / pid, sdir / new))

    # -- runs --------------------------------------------------------------
    def runs(self) -> None:
        root = self.evals / "runs"
        for rdir in sorted(p for p in root.iterdir() if p.is_dir() and p.name != "dev") if root.is_dir() else []:
            info = _read(rdir / "run.json")
            if info is None or not self.wanted(info.get("suite")):
                continue
            if (rdir / "repo").resolve() in self.live:
                self.notes.append(f"{rdir.name} is running: --apply waits until it is done")
                continue
            new = names.new_form(info)
            if info.get("suite_run") in self.renames:
                new["suite_run"] = self.renames[info["suite_run"]]
            rid = new_id = rdir.name
            if names.is_local(info) and info.get("model_name") is None:   # ids from before 0.7
                old_slug = _slug(info.get("profile") or "")
                new_id = _renamed(rid, old_slug, names.slug(info)) if old_slug else None
                if new_id is None:
                    self.notes.append(f"{rid}: id doesn't end in its profile `{old_slug}`; run.json rewritten, "
                                      "folder kept")
                    new_id = rid
            new["id"] = new_id
            if new == info and new_id == rid:
                continue
            if new_id != rid:
                self.renames[rid] = new_id
                self.moves.append((rdir, rdir.with_name(new_id)))
            self.writes.append((rdir.with_name(new_id) / "run.json", new))
            report = rdir / "report.md"
            if report.is_file():
                self.texts.append((rdir.with_name(new_id) / "report.md", _report_text(report.read_text(), new, rid)))

    # -- benches -----------------------------------------------------------
    def benches(self) -> None:
        root = self.evals / "benches"
        for sdir in sorted(p for p in root.iterdir() if p.is_dir() and p.name != "dev") if root.is_dir() else []:
            if not self.wanted(sdir.name):
                continue
            for f in sorted(sdir.glob("*.json")):
                info = _read(f)
                if info is None or (info.get("model_name") and "quant" in info):
                    continue
                new = names.new_form(dict(info, kind=info.get("kind") or "bench"))
                if info.get("suite_run") in self.renames:
                    new["suite_run"] = self.renames[info["suite_run"]]
                stem = _renamed(f.stem, _slug(info.get("profile") or ""), names.slug(info)) or f.stem
                if stem != f.stem:
                    self.moves.append((f, f.with_name(stem + ".json")))
                self.writes.append((f.with_name(stem + ".json"), new))

    # -- references --------------------------------------------------------
    def references(self) -> None:
        """Every mention of a renamed id in markdown under evals/ and docs/, except raw logs."""
        if not self.renames:
            return
        # longest first, and never inside a longer id: a pass id is the start of its runs' ids
        ids = sorted(self.renames, key=len, reverse=True)
        pattern = re.compile("(?<![\\w-])(" + "|".join(map(re.escape, ids)) + ")(?![\\w-])")
        rewritten = {p for p, _ in self.texts}
        files = [p for p in list(self.evals.rglob("*.md")) + list((self.evals.parent / "docs").rglob("*.md"))
                 if not ({"logs", "plan", "checks", "repo", "problems"} & set(p.relative_to(self.evals.parent).parts))]
        for path in files:
            target = self._after_moves(path)
            if target in rewritten:
                continue
            text = path.read_text(errors="replace")
            new = pattern.sub(lambda m: self.renames[m.group(1)], text)
            if new != text:
                self.texts.append((target, new))

    def _after_moves(self, path: Path) -> Path:
        for old, new in self.moves:
            if path == old:
                return new
            if old in path.parents:
                return new / path.relative_to(old)
        return path

    # -- doing it ----------------------------------------------------------
    def show(self) -> None:
        moved = [(a, b) for a, b in self.moves]
        for a, b in moved:
            print(f"rename  {a.relative_to(self.evals.parent)}  ->  {b.name}")
        print(f"{len(moved)} renames, {len(self.writes)} records rewritten, {len(self.texts)} markdown files updated")
        for note in self.notes:
            print("note: " + note)

    def apply(self) -> None:
        for old, new in self.moves:
            if new.exists():
                sys.exit(f"{new} exists already; nothing after it was changed")
            old.rename(new)
        for path, data in self.writes:
            _write(path, data)
        for path, text in self.texts:
            path.write_text(text)


def _report_text(text: str, info: dict, old_id: str) -> str:
    """report.md with the new id and the model line of 0.7 (the rest as it was)."""
    lines = text.splitlines()
    if lines and lines[0] == f"# {old_id}":
        lines[0] = f"# {info['id']}"
    for i, line in enumerate(lines):
        m = re.match(r"- problem: (`[^`]+` \([^)]*\)), model `[^`]+` \((.*)\)$", line)
        if m:
            model = (f"- model: {names.model_text(info)} (`{names.model_of(info)}`), "
                     f"profile `{names.profile_of(info)}` ({m.group(2)})" if names.is_local(info)
                     else f"- model: `{names.model_of(info)}` ({m.group(2)})")
            lines[i:i + 1] = [f"- problem: {m.group(1)}", model]
            break
    return "\n".join(lines) + ("\n" if text.endswith("\n") else "")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("suites", nargs="*", help="only the runs, benchmarks and passes of these suites")
    ap.add_argument("--apply", action="store_true", help="make the changes (without it: show them)")
    ap.add_argument("--evals", type=Path, default=ROOT / "evals", help="the evals folder (default: this checkout's)")
    a = ap.parse_args(argv)
    plan = Plan(a.evals.resolve(), a.suites)
    if a.apply and plan.live:
        sys.exit("an eval run or `bonsai task` is going on: let it finish first (nothing was changed)")
    plan.passes()
    plan.runs()
    plan.benches()
    plan.references()
    plan.show()
    if not a.apply:
        print("nothing written; --apply does it")
        return 0
    plan.apply()
    from bonsai.evals import summary
    summary.write(plan.evals)
    print("done; runs/README.md rewritten. Check with `git status`, then `git add -A evals docs`.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

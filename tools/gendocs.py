#!/usr/bin/env python3
"""Build bonsai-mac's HTML documentation in docs/html/ (stdlib only).

    python3 tools/gendocs.py            # write docs/html/ (not in git), then open docs/html/index.html
    python3 tools/gendocs.py --check    # build in a temporary folder: fails on a broken reference or link

Two kinds of pages:

* Learning pages are written by hand as HTML fragments in docs/src/*.html.
  The first line of a fragment is `<!-- title: … | nav: Learn | order: 10 -->`.
  Inside, `[[task.run_task]]` links to the API reference for that function and
  `[[plan.py]]` to a module; every such reference is checked against the code,
  so a renamed function breaks the build instead of leaving a dead link.
* Reference pages are generated from the code: the command line from
  cli.build_parser(), settings and profiles from config.py, environment
  variables from every os.environ lookup, and the API of every module from its
  syntax tree (signatures, docstrings, constants, who calls what).
"""
from __future__ import annotations

import argparse
import ast
import html
import json
import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "bonsai"
FRAGMENTS = ROOT / "docs" / "src"
OUT = ROOT / "docs" / "html"
REPO_URL = "https://github.com/jscheithe/bonsai-mac/blob/main"

sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("NO_COLOR", "1")


def esc(text) -> str:
    return html.escape(str(text), quote=True)


# --------------------------------------------------------------------------
# Reading the code

@dataclass
class Func:
    name: str
    qual: str                 # "run_task" or "Plan.normalize"
    signature: str
    doc: str
    line: int
    kind: str = "function"    # function | method | classmethod | staticmethod | property
    calls: set = field(default_factory=set)       # "module.qual" this function references
    called_by: set = field(default_factory=set)


@dataclass
class Klass:
    name: str
    doc: str
    line: int
    bases: list
    dataclass: bool
    fields: list              # [(name, annotation, default)]
    methods: list


@dataclass
class Module:
    name: str
    path: Path
    doc: str
    lines: int
    imports: set              # sibling module names
    constants: list           # [(name, value, line, comment)]
    funcs: list
    classes: list
    env: list                 # [(variable, line)]
    aliases: dict             # local name -> "module" or "module.attr"

    @property
    def file(self) -> str:
        """'task.py', 'evals/run.py': the path below src/bonsai/."""
        return self.path.relative_to(SRC).as_posix()


def unparse(node) -> str:
    """ast.unparse, normalised so every supported Python prints the same (3.9 writes `lambda :`)."""
    return ast.unparse(node).replace("lambda :", "lambda:")


def _doc(node) -> str:
    return ast.get_docstring(node) or ""


def _signature(fn: ast.FunctionDef, drop_self: bool) -> str:
    args = fn.args
    if drop_self and args.args and args.args[0].arg in ("self", "cls"):
        args = ast.arguments(posonlyargs=args.posonlyargs, args=args.args[1:], vararg=args.vararg,
                             kwonlyargs=args.kwonlyargs, kw_defaults=args.kw_defaults,
                             kwarg=args.kwarg, defaults=args.defaults)
    sig = f"({unparse(args)})"
    if fn.returns is not None:
        sig += f" -> {unparse(fn.returns)}"
    return sig


def _kind(fn: ast.FunctionDef, in_class: bool) -> str:
    names = {unparse(d) for d in fn.decorator_list}
    for k in ("classmethod", "staticmethod", "property"):
        if k in names:
            return k
    return "method" if in_class else "function"


def _line_comment(source_lines: list[str], line: int) -> str:
    text = source_lines[line - 1]
    m = re.search(r"#\s*(.+)$", text)
    return m.group(1).strip() if m and "#" not in text.split("=", 1)[0] else ""


def module_name(path: Path) -> str:
    """'task' for task.py, 'evals.run' for evals/run.py, 'evals' for evals/__init__.py."""
    parts = list(path.relative_to(SRC).with_suffix("").parts)
    if parts[-1] == "__init__" and len(parts) > 1:
        parts.pop()
    return ".".join(parts)


def read_module(path: Path) -> Module:
    source = path.read_text()
    lines = source.splitlines()
    tree = ast.parse(source)
    name = module_name(path)
    # the package `from .x import` is relative to: the module's own for a package's __init__
    package = name.split(".") if path.name == "__init__.py" and name != "__init__" else name.split(".")[:-1]
    imports, aliases = set(), {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level >= 1:
            base = package[:len(package) - (node.level - 1)]
            if node.module:                       # from .plan import Plan, from ..config import Settings
                target = ".".join(base + [node.module])
                imports.add(target)
                for a in node.names:
                    aliases[a.asname or a.name] = f"{target}.{a.name}"
            else:                                 # from . import ui, config as cfg
                for a in node.names:
                    target = ".".join(base + [a.name])
                    imports.add(target)
                    aliases[a.asname or a.name] = target
    imports.discard(name)

    constants, funcs, classes = [], [], []
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t, ast.Name) and re.fullmatch(r"[A-Z][A-Z0-9_]*", t.id) and node.value is not None:
                    value = unparse(node.value)
                    if len(value) > 160:
                        value = value[:157] + "…"
                    constants.append((t.id, value, node.lineno, _line_comment(lines, node.lineno)))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.append(Func(node.name, node.name, _signature(node, False), _doc(node), node.lineno,
                              calls=_references(node, aliases)))
        elif isinstance(node, ast.ClassDef):
            decorators = {unparse(d) for d in node.decorator_list}
            is_dc = any(d.startswith("dataclass") for d in decorators)
            fields_, methods = [], []
            for item in node.body:
                if is_dc and isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                    default = unparse(item.value) if item.value is not None else ""
                    fields_.append((item.target.id, unparse(item.annotation), default,
                                    _line_comment(lines, item.lineno)))
                elif isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    methods.append(Func(item.name, f"{node.name}.{item.name}", _signature(item, True),
                                        _doc(item), item.lineno, _kind(item, True),
                                        calls=_references(item, aliases)))
            classes.append(Klass(node.name, _doc(node), node.lineno, [unparse(b) for b in node.bases],
                                 is_dc, fields_, methods))
    env = []
    for node in ast.walk(tree):
        var = _env_lookup(node)
        if var:
            env.append((var, node.lineno))
    return Module(name, path, _doc(tree), len(lines), imports, constants, funcs, classes, env, aliases)


def _env_lookup(node) -> str:
    """'HOME' for os.environ.get("HOME"), os.environ["HOME"], env.get("X") on os.environ copies."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get":
        owner = unparse(node.func.value)
        if owner in ("os.environ", "env", "environ") and node.args and isinstance(node.args[0], ast.Constant):
            value = node.args[0].value
            return value if isinstance(value, str) and value.isupper() else ""
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_xdg"
            and node.args and isinstance(node.args[0], ast.Constant)):
        return str(node.args[0].value)            # config._xdg("XDG_CONFIG_HOME", …)
    if (isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load)
            and unparse(node.value) in ("os.environ", "env")):
        sl = node.slice
        if isinstance(sl, ast.Constant) and isinstance(sl.value, str) and sl.value.isupper():
            return sl.value
    return ""


def _references(fn, aliases: dict) -> set:
    """Names this function refers to, as 'module.qual' (resolved later against the index)."""
    refs = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            target = aliases.get(node.value.id)
            if target and "." not in target:            # ui.say → ui.say
                refs.add(f"{target}.{node.attr}")
            elif target:                                 # Plan.load → plan.Plan.load
                refs.add(f"{target}.{node.attr}")
            refs.add(f"@self.{node.value.id}.{node.attr}")
        elif isinstance(node, ast.Name):
            target = aliases.get(node.id)
            if target and "." in target:
                refs.add(target)
            refs.add(f"@self.{node.id}")
    return refs


def read_package() -> dict[str, Module]:
    mods = {m.name: m for m in (read_module(p) for p in sorted(SRC.rglob("*.py")))}
    index = {}
    for m in mods.values():
        for f in m.funcs:
            index[f"{m.name}.{f.qual}"] = f
        for c in m.classes:
            for f in c.methods:
                index[f"{m.name}.{f.qual}"] = f
    known_classes = {f"{m.name}.{c.name}" for m in mods.values() for c in m.classes}
    for m in mods.values():
        everything = list(m.funcs) + [f for c in m.classes for f in c.methods]
        for f in everything:
            resolved = set()
            for ref in f.calls:
                if ref.startswith("@self."):
                    local = ref[len("@self."):]
                    key = f"{m.name}.{local}"
                else:
                    key = ref
                if key in index and index[key] is not f:
                    resolved.add(key)
                elif key in known_classes:
                    resolved.add(key)
            f.calls = resolved
            for key in resolved:
                if key in index:
                    index[key].called_by.add(f"{m.name}.{f.qual}")
    return mods


# --------------------------------------------------------------------------
# Targets for [[refs]] and anchors

def anchor(qual: str) -> str:
    return qual.replace(".", "-")


def ref_targets(mods: dict[str, Module]) -> dict[str, tuple[str, str]]:
    """'task.run_task' → ('api-task.html#run_task', label)."""
    t = {}
    for m in mods.values():
        t[m.file] = (f"api-{m.name}.html", m.file)
        t[m.name] = (f"api-{m.name}.html", m.file)
        for f in m.funcs:
            t[f"{m.name}.{f.qual}"] = (f"api-{m.name}.html#{anchor(f.qual)}", f"{m.name}.{f.qual}()")
        for c in m.classes:
            t[f"{m.name}.{c.name}"] = (f"api-{m.name}.html#{anchor(c.name)}", f"{m.name}.{c.name}")
            for f in c.methods:
                label = f"{m.name}.{f.qual}" + ("" if f.kind == "property" else "()")
                t[f"{m.name}.{f.qual}"] = (f"api-{m.name}.html#{anchor(f.qual)}", label)
        for name, *_ in m.constants:
            t[f"{m.name}.{name}"] = (f"api-{m.name}.html#{anchor(name)}", f"{m.name}.{name}")
    return t


def link(targets, key: str, text: str | None = None) -> str:
    href, label = targets[key]
    return f'<a class="ref" href="{href}"><code>{esc(text or label)}</code></a>'


# --------------------------------------------------------------------------
# Page layout

@dataclass
class Page:
    file: str
    title: str
    nav: str          # section in the sidebar
    order: int
    body: str
    summary: str = ""


NAV_SECTIONS = ("Start", "Learn", "Guides", "Reference", "API")

CSS = """
:root { --bg:#fbfaf7; --fg:#22241f; --muted:#666b60; --line:#e3e0d6; --card:#ffffff; --accent:#3d7a4f;
        --accent-soft:#e6f0e3; --code:#f3f1ea; --warn:#9a6a14; --warn-soft:#fbf1dc; --danger:#a33b32;
        --danger-soft:#f8e3e0; --link:#2f6a9a; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#181a17; --fg:#e4e3dc; --muted:#9da196; --line:#30332d; --card:#1f221e; --accent:#8cc79a;
          --accent-soft:#233026; --code:#262923; --warn:#e0b35e; --warn-soft:#332a17; --danger:#ec8a80;
          --danger-soft:#3a201d; --link:#8db9e0; }
}
* { box-sizing: border-box; }
html { font-size: 16px; }
body { margin:0; background:var(--bg); color:var(--fg); line-height:1.6;
       font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif; }
a { color: var(--link); text-decoration: none; }
a:hover { text-decoration: underline; }
code, pre, kbd { font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace; font-size: .88em; }
code { background: var(--code); padding: .1em .35em; border-radius: 4px; }
pre { background: var(--code); padding: .9em 1.1em; border-radius: 8px; overflow-x: auto; line-height: 1.45;
      border: 1px solid var(--line); }
pre code { background: none; padding: 0; font-size: .85rem; }
.layout { display: grid; grid-template-columns: 270px minmax(0, 1fr); min-height: 100vh; }
nav.side { border-right: 1px solid var(--line); padding: 1.4rem 1.1rem 3rem; position: sticky; top: 0;
           height: 100vh; overflow-y: auto; font-size: .92rem; background: var(--card); }
nav.side .brand { font-weight: 700; font-size: 1.15rem; color: var(--fg); display:block; margin-bottom:.2rem; }
nav.side .brand span { color: var(--accent); }
nav.side .version { color: var(--muted); font-size: .8rem; margin-bottom: 1.2rem; }
nav.side h4 { margin: 1.3rem 0 .35rem; font-size: .72rem; text-transform: uppercase; letter-spacing: .08em;
              color: var(--muted); }
nav.side ul { list-style: none; margin: 0; padding: 0; }
nav.side li a { display: block; padding: .18rem .55rem; border-radius: 6px; color: var(--fg); }
nav.side li a:hover { background: var(--accent-soft); text-decoration: none; }
nav.side li a.current { background: var(--accent-soft); color: var(--accent); font-weight: 600; }
main { padding: 2.2rem 3rem 5rem; max-width: 980px; }
main h1 { font-size: 2rem; line-height: 1.2; margin: 0 0 .4rem; }
main .lede { color: var(--muted); font-size: 1.08rem; margin-top: 0; }
main h2 { margin-top: 2.6rem; padding-top: .4rem; border-top: 1px solid var(--line); font-size: 1.4rem; }
main h3 { margin-top: 1.8rem; font-size: 1.12rem; }
table { border-collapse: collapse; width: 100%; margin: 1rem 0; font-size: .92rem; }
th, td { text-align: left; padding: .45rem .6rem; border-bottom: 1px solid var(--line); vertical-align: top; }
th { color: var(--muted); font-weight: 600; font-size: .82rem; text-transform: uppercase; letter-spacing: .04em; }
.note, .warn, .danger, .tip { border-left: 4px solid var(--accent); background: var(--accent-soft);
        padding: .8rem 1rem; border-radius: 0 8px 8px 0; margin: 1.2rem 0; }
.warn { border-color: var(--warn); background: var(--warn-soft); }
.danger { border-color: var(--danger); background: var(--danger-soft); }
.note > :first-child, .warn > :first-child, .danger > :first-child, .tip > :first-child { margin-top: 0; }
.note > :last-child, .warn > :last-child, .danger > :last-child, .tip > :last-child { margin-bottom: 0; }
.cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 1rem; margin: 1.2rem 0; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 1rem 1.1rem; }
.card h3 { margin: 0 0 .3rem; font-size: 1.02rem; }
.card p { margin: 0; color: var(--muted); font-size: .92rem; }
.steps { counter-reset: step; list-style: none; padding-left: 0; }
.steps > li { counter-increment: step; position: relative; padding-left: 2.6rem; margin-bottom: 1.1rem; }
.steps > li::before { content: counter(step); position: absolute; left: 0; top: .05rem; width: 1.8rem;
        height: 1.8rem; border-radius: 50%; background: var(--accent); color: var(--bg); font-weight: 700;
        display: flex; align-items: center; justify-content: center; font-size: .85rem; }
details { border: 1px solid var(--line); border-radius: 8px; padding: .6rem .9rem; margin: .7rem 0;
          background: var(--card); }
details summary { cursor: pointer; font-weight: 600; }
details[open] summary { margin-bottom: .5rem; }
.api-item { border: 1px solid var(--line); border-radius: 10px; padding: .8rem 1.1rem; margin: 1rem 0;
            background: var(--card); }
.api-item h3 { margin: 0; font-size: 1rem; font-family: ui-monospace, "SF Mono", Menlo, monospace;
               word-break: break-word; }
.api-item h3 .sig { color: var(--muted); font-weight: 400; }
.api-item .doc { white-space: pre-wrap; margin: .5rem 0 0; font-size: .95rem; }
.api-item .meta { font-size: .82rem; color: var(--muted); margin-top: .5rem; }
.badge { display: inline-block; font-size: .7rem; padding: .05rem .45rem; border-radius: 999px;
         background: var(--code); color: var(--muted); margin-left: .4rem; vertical-align: middle;
         font-family: -apple-system, sans-serif; font-weight: 600; }
.badge.internal { background: transparent; border: 1px solid var(--line); }
svg.diagram { width: 100%; height: auto; margin: 1rem 0; }
svg.diagram text { font-family: -apple-system, "Segoe UI", sans-serif; fill: var(--fg); font-size: 13px; }
svg.diagram .box { fill: var(--card); stroke: var(--line); stroke-width: 1.5; }
svg.diagram .box.accent { stroke: var(--accent); }
svg.diagram .box.warn { stroke: var(--warn); }
svg.diagram .zone { fill: var(--accent-soft); stroke: var(--accent); stroke-dasharray: 6 4; }
svg.diagram .zone.out { fill: transparent; stroke: var(--line); }
svg.diagram .arrow { stroke: var(--muted); stroke-width: 1.5; fill: none; marker-end: url(#arrowhead); }
svg.diagram .small { font-size: 11px; fill: var(--muted); }
svg.diagram .title { font-weight: 700; }
footer { margin-top: 4rem; color: var(--muted); font-size: .82rem; border-top: 1px solid var(--line);
         padding-top: 1rem; }
.search { margin: -.4rem 0 .6rem; }
.search input { width: 100%; padding: .45rem .65rem; border: 1px solid var(--line); border-radius: 8px;
                background: var(--bg); color: var(--fg); font: inherit; font-size: .9rem; }
.search input:focus { outline: 2px solid var(--accent); outline-offset: 0; border-color: transparent; }
#search-results { position: fixed; top: 1rem; left: 290px; width: min(720px, calc(100vw - 310px)); max-height: 80vh;
                  overflow-y: auto; background: var(--card); border: 1px solid var(--line); border-radius: 10px;
                  box-shadow: 0 12px 40px rgba(0,0,0,.18); z-index: 10; padding: .4rem; }
#search-results a { display: block; padding: .5rem .7rem; border-radius: 7px; color: var(--fg); }
#search-results a:hover, #search-results a.active { background: var(--accent-soft); text-decoration: none; }
#search-results .r-title { font-weight: 600; }
#search-results .r-page { color: var(--muted); font-size: .8rem; margin-left: .4rem; }
#search-results .r-text { color: var(--muted); font-size: .85rem; margin-top: .15rem; }
#search-results mark { background: var(--warn-soft); color: inherit; border-radius: 3px; padding: 0 .1rem; }
#search-results .r-none { padding: .7rem; color: var(--muted); }
.pager { display: flex; justify-content: space-between; gap: 1rem; margin-top: 3rem; }
.pager a { border: 1px solid var(--line); border-radius: 8px; padding: .6rem 1rem; background: var(--card); }
@media (max-width: 900px) {
  .layout { grid-template-columns: 1fr; }
  nav.side { position: static; height: auto; border-right: 0; border-bottom: 1px solid var(--line); }
  main { padding: 1.5rem 1.2rem 4rem; }
  #search-results { left: .6rem; right: .6rem; width: auto; top: .6rem; }
}
"""


def render(page: Page, pages: list[Page], version: str) -> str:
    groups = []
    for section in NAV_SECTIONS:
        items = sorted((p for p in pages if p.nav == section), key=lambda p: (p.order, p.title))
        if not items:
            continue
        lis = "".join(f'<li><a href="{p.file}"{" class=current" if p is page else ""}>{esc(p.title)}</a></li>'
                      for p in items)
        groups.append(f"<h4>{section}</h4><ul>{lis}</ul>")
    seq = [p for s in NAV_SECTIONS for p in sorted((q for q in pages if q.nav == s), key=lambda q: (q.order, q.title))]
    i = seq.index(page)
    prev_ = f'<a href="{seq[i - 1].file}">← {esc(seq[i - 1].title)}</a>' if i > 0 else "<span></span>"
    next_ = f'<a href="{seq[i + 1].file}">{esc(seq[i + 1].title)} →</a>' if i + 1 < len(seq) else "<span></span>"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(page.title)} · bonsai-mac docs</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<div class="layout">
<nav class="side">
<a class="brand" href="index.html"><span>bonsai-mac</span> docs</a>
<div class="version">version {esc(version)} · command <code>bonsai</code></div>
<div class="search"><input id="search" type="search" placeholder="Search  ( / )" autocomplete="off"
  aria-label="Search the docs" aria-controls="search-results"></div>
{"".join(groups)}
</nav>
<main>
{page.body}
<div class="pager">{prev_}{next_}</div>
<footer>Generated by <code>tools/gendocs.py</code> from the bonsai-mac {esc(version)} source. Learning pages live in
<code>docs/src/</code>; reference pages are built from the code. Run <code>python3 tools/gendocs.py</code> after
changing either.</footer>
</main>
</div>
<div id="search-results" role="listbox" hidden></div>
<script src="search-index.js"></script>
<script src="search.js"></script>
</body>
</html>
"""


# --------------------------------------------------------------------------
# Learning pages (fragments)

HEADER = re.compile(r"^<!--\s*(.*?)\s*-->\s*\n", re.S)
REF = re.compile(r"\[\[([A-Za-z0-9_.]+)(?:\|([^\]]+))?\]\]")


def load_fragments(targets) -> list[Page]:
    pages, errors = [], []
    for path in sorted(FRAGMENTS.glob("*.html")):
        text = path.read_text()
        m = HEADER.match(text)
        if not m:
            raise SystemExit(f"{path}: first line must be <!-- title: … | nav: … | order: N -->")
        meta = dict(part.split(":", 1) for part in m.group(1).split("|"))
        meta = {k.strip(): v.strip() for k, v in meta.items()}
        body = text[m.end():]

        def sub(mm, path=path):
            key, text_ = mm.group(1), mm.group(2)
            if key not in targets:
                errors.append(f"{path.name}: [[{key}]] does not name a module, function, class or constant")
                return mm.group(0)
            return link(targets, key, text_)
        body = REF.sub(sub, body)
        pages.append(Page(f"{path.stem}.html", meta["title"], meta.get("nav", "Learn"),
                          int(meta.get("order", 50)), body, meta.get("summary", "")))
    if errors:
        raise SystemExit("unresolved references:\n  " + "\n  ".join(errors))
    return pages


# --------------------------------------------------------------------------
# Reference: command line

def cli_page(targets) -> Page:
    from bonsai import cli
    parser = cli.build_parser()
    sub = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    summary = {name.split()[0]: (name, desc) for _, rows in cli.COMMANDS for name, desc in rows}
    handlers = {}
    for name, sp in sub.choices.items():
        func = sp.get_default("func")
        handlers[name] = func.__name__ if func else ""

    def args_table(sp) -> str:
        rows = []
        for a in sp._actions:
            if isinstance(a, (argparse._HelpAction, argparse._SubParsersAction)) or a.help == argparse.SUPPRESS:
                continue
            flags = ", ".join(a.option_strings) or a.dest
            if a.choices and not a.option_strings:
                flags += " {" + ",".join(map(str, a.choices)) + "}"
            elif a.choices:
                flags += " {" + ",".join(map(str, a.choices)) + "}"
            if a.nargs in ("*", "?") and not a.option_strings:
                flags = f"[{flags}]" + ("…" if a.nargs == "*" else "")
            default = "" if a.default in (None, False, "", [], argparse.SUPPRESS) else repr(a.default)
            rows.append(f"<tr><td><code>{esc(flags)}</code></td><td>{esc(a.help or '')}</td>"
                        f"<td>{'<code>' + esc(default) + '</code>' if default else ''}</td></tr>")
        if not rows:
            return "<p>No options.</p>"
        return ("<table><thead><tr><th>argument</th><th>meaning</th><th>default</th></tr></thead><tbody>"
                + "".join(rows) + "</tbody></table>")

    parts = ["<h1>Command line</h1>",
             '<p class="lede">Every <code>bonsai</code> command and option, generated from '
             f'{link(targets, "cli.build_parser")}. Each command is handled by a <code>cmd_*</code> '
             f'function in {link(targets, "cli.py")}.</p>',
             "<table><thead><tr><th>command</th><th>what it does</th><th>handler</th></tr></thead><tbody>"]
    for name, sp in sub.choices.items():
        shown = summary.get(name, (name, sp.description or ""))
        h = handlers[name]
        parts.append(f'<tr><td><a href="#cmd-{name}"><code>bonsai {esc(name)}</code></a></td>'
                     f"<td>{esc(sp.description or shown[1])}</td>"
                     f"<td>{link(targets, 'cli.' + h) if 'cli.' + h in targets else ''}</td></tr>")
    parts.append("</tbody></table>")
    parts.append('<div class="note"><p><code>bonsai checkpoint</code> is the one command meant for the agent: '
                 'it is how a Kilo session records progress in <code>.bonsai/</code>. '
                 'See <a href="plan-files.html">The plan in .bonsai/</a>.</p></div>')
    for name, sp in sub.choices.items():
        parts.append(f'<h2 id="cmd-{name}"><code>bonsai {esc(name)}</code></h2>')
        parts.append(f"<p>{esc(sp.description or '')}</p>")
        if sp.epilog:
            parts.append(f"<pre><code>{esc(sp.epilog)}</code></pre>")
        parts.append(args_table(sp))
        inner = [a for a in sp._actions if isinstance(a, argparse._SubParsersAction)]
        for group in inner:
            for sname, ssp in group.choices.items():
                parts.append(f'<h3 id="cmd-{name}-{sname}"><code>bonsai {esc(name)} {esc(sname)}</code></h3>')
                desc = ssp.description or next((c.help for c in group._choices_actions if c.dest == sname), "")
                parts.append(f"<p>{esc(desc or '')}</p>")
                parts.append(args_table(ssp))
    return Page("cli.html", "Command line", "Reference", 10, "\n".join(parts))


# --------------------------------------------------------------------------
# Reference: configuration, profiles, environment, files

def config_page(mods, targets) -> Page:
    from dataclasses import fields as dc_fields

    from bonsai import config as cfg, harness
    s = cfg.Settings()
    rows = []
    comments = {f[0]: f[3] for c in mods["config"].classes if c.name == "Settings" for f in c.fields}
    for f in dc_fields(cfg.Settings):
        if f.name == "profiles":
            continue
        rows.append(f"<tr><td><code>{f.name}</code></td><td><code>{esc(repr(getattr(s, f.name)))}</code></td>"
                    f"<td>{esc(comments.get(f.name, ''))}</td></tr>")
    profile_rows = []
    for p in cfg.PROFILES.values():
        profile_rows.append(
            f"<tr><td><code>{p.name}</code></td><td>{p.context:,}</td><td>{p.kv}</td><td>{p.output:,}</td>"
            f"<td>{p.reasoning_budget:,}</td><td>~{p.wired_gb:.1f} GB</td><td>{esc(p.decode)}</td>"
            f"<td>{harness.get('pi').room(p):,}</td><td>{harness.get('kilo').room(p):,}</td>"
            f"<td>{'<em>experimental</em>; ' if p.experimental else ''}"
            f"{esc(p.use)}</td></tr>")
    pfields = [f for c in mods["config"].classes if c.name == "Profile" for f in c.fields]
    pfield_rows = "".join(f"<tr><td><code>{n}</code></td><td><code>{esc(a)}</code></td>"
                          f"<td>{'<code>' + esc(d) + '</code>' if d else 'required'}</td><td>{esc(c)}</td></tr>"
                          for n, a, d, c in pfields)
    env: dict[str, list] = {}
    for m in mods.values():
        for var, line in m.env:
            env.setdefault(var, []).append((m.name, line))
    env_meaning = {
        "HOME": "your home folder (all default paths hang off it)",
        "XDG_CONFIG_HOME": "base for ~/.config (bonsai-mac's and Kilo's config)",
        "XDG_STATE_HOME": "base for ~/.local/state (bonsai-mac's state, Kilo's daemon file)",
        "XDG_DATA_HOME": "base for ~/.local/share (the downloaded model)",
        "BONSAI_CONFIG_DIR": "use this folder instead of ~/.config/bonsai",
        "BONSAI_STATE_DIR": "use this folder instead of ~/.local/state/bonsai (also moves the logs on macOS)",
        "BONSAI_PORT": "llama-swap's port (default 1235)",
        "BONSAI_MODEL_DIR": "folder to look for models in and download them to (setting model_dir)",
        "BONSAI_MODEL": "the model for this shell: bonsai or qwen4 (setting model, `bonsai model`)",
        "BONSAI_LLAMA_SERVER": "llama-server binary to use",
        "BONSAI_LLAMA_SWAP": "llama-swap binary to use",
        "BONSAI_HEARTBEAT_SECS": "seconds between status lines in a session; overrides status_minutes (0 = off)",
        "BONSAI_COLOR": "1 forces colour",
        "NO_COLOR": "turns colour off",
        "FORCE_COLOR": "turns colour on even without a terminal",
        "TERM": "dumb turns colour off",
        "KILO_REMOTE": "Kilo's remote mode; bonsai-mac only reports it",
    }
    env_rows = "".join(
        f"<tr><td><code>{v}</code></td><td>{esc(env_meaning.get(v, ''))}</td><td>"
        + ", ".join(f'<a href="{REPO_URL}/src/bonsai/{mod}.py#L{line}">{mod}.py:{line}</a>' for mod, line in locs)
        + "</td></tr>" for v, locs in sorted(env.items()))
    consts = "".join(f"<tr><td>{link(targets, 'config.' + n, n)}</td><td><code>{esc(v)}</code></td><td>{esc(c)}</td></tr>"
                     for n, v, _, c in mods["config"].constants)
    body = f"""<h1>Configuration</h1>
<p class="lede">Settings, profiles, environment variables and every file bonsai-mac reads or writes. Tables are
generated from {link(targets, 'config.py')}, so they match the code.</p>

<h2 id="settings">~/.config/bonsai/config.json</h2>
<p>All keys are optional. {link(targets, 'config.Settings.load')} reads the file, then lets environment variables
override <code>port</code>, <code>llama_server</code>, <code>llama_swap</code> and <code>model</code>.
{link(targets, 'config.Settings.save')} (run by <code>bonsai setup</code>) writes the scalar settings back but never
the values that came from the environment, and keeps keys it doesn't know, such as <code>profiles</code>.</p>
<table><thead><tr><th>key</th><th>default</th><th>note</th></tr></thead><tbody>{''.join(rows)}
<tr><td><code>sampling</code></td><td><code>{{}}</code></td><td>sampling values applied to every profile
(<code>{', '.join(cfg.SAMPLING_KEYS)}</code>)</td></tr>
<tr><td><code>profiles</code></td><td><code>{{}}</code></td><td>per-profile overrides; a new name adds a profile based on
<code>lite</code></td></tr></tbody></table>
<pre><code>{{
  "default_profile": "fast",
  "task_profile": "max",
  "idle_unload_minutes": 30,
  "status_minutes": 10,
  "sampling": {{ "temp": 1.0, "top_p": 0.95 }},
  "profiles": {{ "lite": {{ "context": 65536 }}, "fast36": {{ "context": 36864, "kv": "f16", "wired_gb": 12.5 }} }}
}}</code></pre>
<p>Profile names must match <code>[a-z0-9][a-z0-9-]*</code>; others are ignored. Changes reach the server at the next
<code>bonsai start --restart</code> and reach Kilo the next time a command needs the profile
({link(targets, 'preflight.sync_kilo_profiles')}).</p>

<h2 id="profiles">Built-in profiles</h2>
<p>From {link(targets, 'config.PROFILES')}. <em>room</em> is {link(targets, 'harness.Harness.room')}: where a
task session ends ({link(targets, 'harness.Harness.context_limit')}) minus the harness's own prompt, ~{harness.PI_PROMPT_TOKENS:,}
tokens for Pi and ~{cfg.KILO_PROMPT_TOKENS:,} for Kilo.</p>
<table><thead><tr><th>name</th><th>context</th><th>KV</th><th>output</th><th>reasoning cap</th><th>wired</th>
<th>decode</th><th>room (Pi)</th><th>room (Kilo)</th><th>use</th></tr></thead><tbody>{''.join(profile_rows)}</tbody></table>
<h3>Profile fields</h3>
<table><thead><tr><th>field</th><th>type</th><th>default</th><th>note</th></tr></thead><tbody>{pfield_rows}</tbody></table>

<h2 id="env">Environment variables</h2>
<p>Every variable the code reads, found by scanning for <code>os.environ</code> lookups.</p>
<table><thead><tr><th>variable</th><th>effect</th><th>read in</th></tr></thead><tbody>{env_rows}</tbody></table>

<h2 id="files">Files and folders</h2>
<table><thead><tr><th>path (default)</th><th>what</th><th>written by</th></tr></thead><tbody>
<tr><td><code>~/.config/bonsai/config.json</code></td><td>your settings</td><td>you; <code>bonsai setup</code></td></tr>
<tr><td><code>~/.local/state/bonsai/server.json</code></td><td>pid, port and mode of the running llama-swap</td><td>{link(targets, 'server.start_detached')}</td></tr>
<tr><td><code>~/.local/state/bonsai/llama-swap.yaml</code></td><td>generated proxy config (overwritten on every start; holds the API key, so only you can read it)</td><td>{link(targets, 'server.prepare')}</td></tr>
<tr><td><code>~/.local/state/bonsai/server-key</code></td><td>the model server's API key</td><td>{link(targets, 'server.api_key')}</td></tr>
<tr><td><code>~/.local/state/bonsai/runners/</code></td><td>one file per run going on now (for <code>bonsai watch</code>, <code>status</code>, and so nothing cuts it off)</td><td>{link(targets, 'runners.register')}</td></tr>
<tr><td><code>~/.local/state/bonsai/git-trust.json</code></td><td>program-running git settings accepted per project</td><td>{link(targets, 'task.trust_git_config')}</td></tr>
<tr><td><code>~/.local/state/bonsai/model-verified.json</code></td><td>model files already checked against the pinned SHA-256</td><td>{link(targets, 'install.remember_verified')}</td></tr>
<tr><td><code>~/.local/state/bonsai/bench/</code></td><td><code>bonsai bench</code> results</td><td>{link(targets, 'bench.run')}</td></tr>
<tr><td><code>~/Library/Logs/bonsai/</code> (macOS) or <code>~/.local/state/bonsai/logs/</code></td><td><code>server.log</code>, <code>setup.log</code></td><td>{link(targets, 'config.log_dir')}</td></tr>
<tr><td><code>~/.local/share/bonsai/models/</code></td><td>the downloaded GGUF</td><td><code>bonsai setup</code></td></tr>
<tr><td><code>~/Library/LaunchAgents/{esc('dev.bonsai.server')}.plist</code></td><td>login item (before 0.6.0)</td><td>{link(targets, 'server.autostart_off')}</td></tr>
<tr><td><code>~/.config/kilo/config.json</code></td><td><code>provider.bonsai</code> and <code>sandbox</code> keys (the rest is yours)</td><td>{link(targets, 'kilo.write_provider')}, {link(targets, 'kilo.enable_sandbox')}</td></tr>
<tr><td><code>~/.config/kilo/agent/bonsai-task.md</code>, <code>command/bonsai-next.md</code></td><td>the agent and slash command</td><td>{link(targets, 'kilo.install_agent_files')}</td></tr>
<tr><td><code>&lt;project&gt;/.bonsai/</code></td><td>a task plan, its logs and lock</td><td>see <a href="plan-files.html">The plan in .bonsai/</a></td></tr>
</tbody></table>

<h2 id="constants">Constants in config.py</h2>
<table><thead><tr><th>name</th><th>value</th><th>note</th></tr></thead><tbody>{consts}</tbody></table>
"""
    return Page("configuration.html", "Configuration", "Reference", 20, body)


# --------------------------------------------------------------------------
# Reference: API

def _doc_html(doc: str, targets) -> str:
    if not doc:
        return ""
    text = esc(doc)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    return f'<div class="doc">{text}</div>'


def _func_html(mod: Module, f: Func, targets) -> str:
    internal = f.name.startswith("_") and not f.name.startswith("__")
    badges = ""
    if f.kind not in ("function", "method"):
        badges += f'<span class="badge">{f.kind}</span>'
    if internal:
        badges += '<span class="badge internal">internal</span>'
    sig = "" if f.kind == "property" else f.signature
    meta = [f'<a href="{REPO_URL}/src/bonsai/{mod.file}#L{f.line}">{mod.file}:{f.line}</a>']
    if f.calls:
        meta.append("uses " + ", ".join(link(targets, c) for c in sorted(f.calls) if c in targets))
    if f.called_by:
        meta.append("used by " + ", ".join(link(targets, c) for c in sorted(f.called_by) if c in targets))
    return (f'<div class="api-item" id="{anchor(f.qual)}"><h3>{esc(f.qual)}<span class="sig">{esc(sig)}</span>'
            f"{badges}</h3>{_doc_html(f.doc, targets)}<div class=\"meta\">{' · '.join(meta)}</div></div>")


def api_pages(mods: dict[str, Module], targets) -> list[Page]:
    pages = []
    imported_by: dict[str, set] = {}
    for m in mods.values():
        for i in m.imports:
            imported_by.setdefault(i, set()).add(m.name)
    for m in mods.values():
        parts = [f"<h1>{m.file}</h1>",
                 f'<p class="lede"><a href="{REPO_URL}/src/bonsai/{m.file}">src/bonsai/{m.file}</a> · '
                 f"{m.lines} lines</p>", _doc_html(m.doc, targets)]
        deps = sorted(i for i in m.imports if i in mods)
        users = sorted(imported_by.get(m.name, ()))
        parts.append("<p>" + ("imports " + ", ".join(link(targets, d) for d in deps) if deps else "imports no other bonsai module")
                     + (" · imported by " + ", ".join(link(targets, u) for u in users) if users else "") + "</p>")
        toc = []
        if m.constants:
            toc.append('<a href="#constants">constants</a>')
        toc += [f'<a href="#{anchor(c.name)}">{esc(c.name)}</a>' for c in m.classes]
        toc += [f'<a href="#{anchor(f.qual)}">{esc(f.name)}</a>' for f in m.funcs if not f.name.startswith("_")]
        if toc:
            parts.append("<p><strong>On this page:</strong> " + " · ".join(toc) + "</p>")
        if m.constants:
            parts.append('<h2 id="constants">Constants</h2><table><thead><tr><th>name</th><th>value</th><th>note</th>'
                         "</tr></thead><tbody>")
            for n, v, line, c in m.constants:
                parts.append(f'<tr id="{anchor(n)}"><td><code>{n}</code></td><td><code>{esc(v)}</code></td>'
                             f"<td>{esc(c)}</td></tr>")
            parts.append("</tbody></table>")
        if m.classes:
            parts.append("<h2>Classes</h2>")
        for c in m.classes:
            bases = f"({', '.join(c.bases)})" if c.bases else ""
            parts.append(f'<div class="api-item" id="{anchor(c.name)}"><h3>class {esc(c.name)}'
                         f'<span class="sig">{esc(bases)}</span>'
                         + ('<span class="badge">dataclass</span>' if c.dataclass else "")
                         + f"</h3>{_doc_html(c.doc, targets)}"
                         f'<div class="meta"><a href="{REPO_URL}/src/bonsai/{m.file}#L{c.line}">'
                         f"{m.file}:{c.line}</a></div>")
            if c.fields:
                parts.append("<table><thead><tr><th>field</th><th>type</th><th>default</th><th>note</th></tr></thead><tbody>")
                for n, a, d, note in c.fields:
                    parts.append(f"<tr><td><code>{n}</code></td><td><code>{esc(a)}</code></td>"
                                 f"<td>{'<code>' + esc(d) + '</code>' if d else ''}</td><td>{esc(note)}</td></tr>")
                parts.append("</tbody></table>")
            parts.append("</div>")
            for f in c.methods:
                parts.append(_func_html(m, f, targets))
        public = [f for f in m.funcs if not f.name.startswith("_")]
        private = [f for f in m.funcs if f.name.startswith("_")]
        if public:
            parts.append("<h2>Functions</h2>")
            parts += [_func_html(m, f, targets) for f in public]
        if private:
            parts.append("<h2>Internal helpers</h2>")
            parts += [_func_html(m, f, targets) for f in private]
        if m.env:
            parts.append("<h2>Environment variables read here</h2><p>"
                         + ", ".join(f"<code>{v}</code> (line {line})" for v, line in m.env) + "</p>")
        pages.append(Page(f"api-{m.name}.html", m.file, "API", 0, "\n".join(parts)))
    return pages


def api_index(mods: dict[str, Module], targets) -> Page:
    rows = []
    for m in mods.values():
        first = (m.doc.strip().splitlines() or [""])[0]
        n_funcs = len(m.funcs) + sum(len(c.methods) for c in m.classes)
        rows.append(f"<tr><td>{link(targets, m.name)}</td><td>{m.lines}</td><td>{n_funcs}</td>"
                    f"<td>{esc(first)}</td></tr>")
    edges = sorted((m.name, i) for m in mods.values() for i in m.imports if i in mods)
    dep_rows = "".join(f"<tr><td>{link(targets, m.name)}</td><td>"
                       + (", ".join(link(targets, i) for i in sorted(m.imports) if i in mods) or "—")
                       + "</td></tr>" for m in mods.values())
    body = f"""<h1>API reference</h1>
<p class="lede">Every module in <code>src/bonsai/</code>, generated from the source: signatures, docstrings,
constants, and for each function which other functions it uses and is used by. Start with
<a href="architecture.html">Architecture</a> if you haven't yet.</p>
<table><thead><tr><th>module</th><th>lines</th><th>functions</th><th>purpose</th></tr></thead><tbody>
{''.join(rows)}</tbody></table>
<h2>Who imports whom</h2>
<p>The "uses / used by" lines on the module pages come from static analysis: direct calls and
module-qualified names are found; calls through an object (<code>plan.normalize()</code> on a <code>Plan</code>
instance) are not.</p>
<p>{len(edges)} import edges. Lower modules (<code>ui</code>, <code>config</code>) import nothing of bonsai-mac's; the
command modules sit on top.</p>
<table><thead><tr><th>module</th><th>imports</th></tr></thead><tbody>{dep_rows}</tbody></table>
"""
    return Page("api.html", "API overview", "Reference", 30, body)


# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# Search: a static index loaded as a script (works from file:// too, unlike fetch)

def _text(fragment: str) -> str:
    fragment = re.sub(r"<svg.*?</svg>|<pre>.*?</pre>", " ", fragment, flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def search_index(pages: list[Page]) -> list[list]:
    """[[title, page title, url, text, kind], …]; kind 0 = page or section, 1 = API item."""
    entries = []
    for p in sorted(pages, key=lambda q: q.file):
        body = p.body
        if p.nav == "API":
            module = p.title[:-3]
            for m in re.finditer(r'<div class="api-item" id="([^"]+)"><h3>(.*?)<span class="sig">(.*?)</span>'
                                 r'.*?</h3>(.*?)<div class="meta">', body, re.S):
                name = _text(m.group(2)).replace("class ", "")
                doc = _text(m.group(4))
                entries.append([f"{module}.{name}", p.title, f"{p.file}#{m.group(1)}",
                                (_text(m.group(3)) + " " + doc).strip()[:1200], 1])
            for m in re.finditer(r'<tr id="([^"]+)"><td><code>([^<]+)</code></td><td><code>(.*?)</code>', body, re.S):
                entries.append([f"{module}.{m.group(2)}", p.title, f"{p.file}#{m.group(1)}",
                                _text(m.group(3))[:300], 1])
            first = re.search(r'<div class="doc">(.*?)</div>', body, re.S)
            entries.append([p.title, "API", p.file, _text(first.group(1))[:1200] if first else "", 0])
            continue
        heads = list(re.finditer(r'<h([23])[^>]*\bid="([^"]+)"[^>]*>(.*?)</h\1>', body, re.S))
        top = body[:heads[0].start()] if heads else body
        entries.append([p.title, p.nav, p.file, _text(top)[:2000], 0])
        for i, h in enumerate(heads):
            end = heads[i + 1].start() if i + 1 < len(heads) else len(body)
            entries.append([_text(h.group(3)), p.title, f"{p.file}#{h.group(2)}",
                            _text(body[h.end():end])[:2000], 0])
    return entries


SEARCH_JS = r"""// Search for the bonsai-mac docs: plain JS over window.SEARCH_INDEX (search-index.js).
(function () {
  var input = document.getElementById("search"), box = document.getElementById("search-results");
  var index = window.SEARCH_INDEX || [], active = -1, links = [];
  if (!input || !box) return;
  function esc(s) { return s.replace(/[&<>"]/g, function (c) {
    return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]; }); }
  function mark(s, terms) {
    var out = esc(s);
    terms.forEach(function (t) {
      if (!t) return;
      var re = new RegExp("(" + t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")", "ig");
      out = out.replace(re, "<mark>$1</mark>");
    });
    return out;
  }
  function snippet(text, terms) {
    var low = text.toLowerCase(), at = -1;
    for (var i = 0; i < terms.length && at < 0; i++) at = low.indexOf(terms[i]);
    if (at < 0) return text.slice(0, 140);
    var start = Math.max(0, at - 60);
    return (start ? "…" : "") + text.slice(start, start + 160) + (start + 160 < text.length ? "…" : "");
  }
  function score(e, terms, q) {
    var title = e[0].toLowerCase(), text = e[3].toLowerCase(), s = 0;
    for (var i = 0; i < terms.length; i++) {
      var t = terms[i];
      if (title.indexOf(t) >= 0) s += (title.split(/[.\s_()]+/).indexOf(t) >= 0 ? 12 : 8);
      else if (text.indexOf(t) >= 0) s += 1 + Math.min(3, text.split(t).length - 1) * 0.5;
      else return 0;
    }
    if (title === q || title.endsWith("." + q)) s += 30;
    if (e[4] === 0 && s) s += 2;              // learning pages a little ahead of API entries
    return s;
  }
  function render() {
    var q = input.value.trim().toLowerCase();
    if (q.length < 2) { box.hidden = true; return; }
    var terms = q.split(/\s+/).filter(Boolean), hits = [];
    index.forEach(function (e) { var s = score(e, terms, q); if (s) hits.push([s, e]); });
    hits.sort(function (a, b) { return b[0] - a[0] || a[1][0].length - b[1][0].length; });
    hits = hits.slice(0, 25);
    box.innerHTML = hits.length ? hits.map(function (h) {
      var e = h[1];
      return '<a href="' + esc(e[2]) + '"><span class="r-title">' + mark(e[0], terms) +
        '</span><span class="r-page">' + esc(e[1]) + '</span><div class="r-text">' +
        mark(snippet(e[3], terms), terms) + "</div></a>";
    }).join("") : '<div class="r-none">No results for “' + esc(q) + '”</div>';
    box.hidden = false;
    links = box.querySelectorAll("a"); active = -1;
  }
  function move(d) {
    if (!links.length) return;
    if (active >= 0) links[active].classList.remove("active");
    active = (active + d + links.length) % links.length;
    links[active].classList.add("active");
    links[active].scrollIntoView({block: "nearest"});
  }
  input.addEventListener("input", render);
  input.addEventListener("focus", render);
  input.addEventListener("keydown", function (ev) {
    if (ev.key === "ArrowDown") { move(1); ev.preventDefault(); }
    else if (ev.key === "ArrowUp") { move(-1); ev.preventDefault(); }
    else if (ev.key === "Enter" && links.length) { window.location.href = links[Math.max(active, 0)].href; }
    else if (ev.key === "Escape") { input.value = ""; box.hidden = true; input.blur(); }
  });
  document.addEventListener("keydown", function (ev) {
    var tag = (document.activeElement || {}).tagName;
    if (ev.key === "/" && tag !== "INPUT" && tag !== "TEXTAREA") { input.focus(); ev.preventDefault(); }
  });
  document.addEventListener("click", function (ev) {
    if (!box.contains(ev.target) && ev.target !== input) box.hidden = true;
  });
})();
"""


def build(out: Path) -> None:
    from bonsai import __version__
    mods = read_package()
    targets = ref_targets(mods)
    pages = load_fragments(targets)
    pages += [cli_page(targets), config_page(mods, targets), api_index(mods, targets)]
    pages += api_pages(mods, targets)
    files = {p.file for p in pages}
    for p in pages:   # internal links must point at a page that exists
        for href in re.findall(r'href="([^"#:]+\.html)(?:#[^"]*)?"', p.body):
            if href not in files:
                raise SystemExit(f"{p.file}: link to missing page {href}")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / "style.css").write_text(CSS.lstrip())
    (out / "search.js").write_text(SEARCH_JS.lstrip())
    shutil.copytree(ROOT / "docs" / "images", out / "images")   # the guide shows bonsai's own output
    index = json.dumps(search_index(pages), ensure_ascii=False, separators=(",", ":"))
    (out / "search-index.js").write_text(f"window.SEARCH_INDEX = {index};\n")
    for p in pages:
        (out / p.file).write_text(render(p, pages, __version__))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="build in a temporary folder and only report problems (used by the tests)")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    if a.check:
        with tempfile.TemporaryDirectory() as tmp:
            build(Path(tmp) / "html")
        print("the docs build: every reference and link resolves")
        return 0
    out = a.out.resolve()
    build(out)
    shown = out.relative_to(ROOT) if out.is_relative_to(ROOT) else out
    print(f"wrote {shown}; open {shown}/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())

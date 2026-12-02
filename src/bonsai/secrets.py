"""A small, high-signal secret scanner for artifacts that may be published.

The agent can read files outside its project (Kilo's sandbox restricts writes and
network, not reads), so keys can end up in logs, patches or plan files. This is
a safety net, not a guarantee: it only knows common token formats.
"""
from __future__ import annotations

import re
from pathlib import Path

PATTERNS = [
    ("private key", re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----")),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})\b")),
    ("API key (sk-…)", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{32,}")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Hugging Face token", re.compile(r"\bhf_[A-Za-z0-9]{30,}\b")),
    ("npm token", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("PGP private key", re.compile(r"-----BEGIN PGP PRIVATE KEY BLOCK-----")),
    ("AWS secret key", re.compile(r"(?i)aws_secret_access_key\s*[=:]\s*[\"']?[A-Za-z0-9/+=]{40}\b")),
    ("GitLab token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}")),
    ("Stripe live key", re.compile(r"\b[rs]k_live_[A-Za-z0-9]{20,}")),
    ("Slack webhook", re.compile(r"https://hooks\.slack\.com/services/[A-Za-z0-9_/]{20,}")),
]


def scan_text(text: str) -> list[tuple[int, str]]:
    """[(line number, kind), …]; the secret itself is never returned."""
    found = []
    for n, line in enumerate(text.splitlines(), 1):
        for kind, rx in PATTERNS:
            if rx.search(line):
                found.append((n, kind))
    return found


def scan_tree(root: Path, skip_dirs: tuple[str, ...] = ("repo", ".git")) -> list[dict]:
    findings = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if not path.is_file() or (rel.parts and rel.parts[0] in skip_dirs):
            continue
        try:
            text = path.read_text(errors="replace")
        except OSError:
            continue
        for line, kind in scan_text(text):
            findings.append({"file": str(rel), "line": line, "kind": kind})
    return findings

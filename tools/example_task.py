#!/usr/bin/env python3
"""Print a short example of `bonsai task` output for the README animation.

The session is made up (it mirrors a typical one from the parson-json-pointer
eval), but every line is rendered by bonsai's own code, so it looks exactly like
the real thing.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("FORCE_COLOR", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bonsai import events, ui  # noqa: E402
from bonsai.plan import Task  # noqa: E402
from bonsai.task import outcome_line, session_summary, task_header  # noqa: E402

ROOT = "/project"


def tool(name, **inp):
    meta = {"exit": 0} if name == "bash" else {}
    return {"type": "tool_use", "part": {"tool": name, "state": {"status": "completed", "input": inp,
                                                                  "metadata": meta}}}


def think(*lines):
    return {"type": "reasoning", "part": {"text": "\n".join(lines)}}


def say(text):
    return {"type": "text", "part": {"text": text}}


SESSION = [
    think("T2 is the decoder for ~0 and ~1.",
          "The checkpoint says to add it next to the other static helpers.",
          "Find them with grep first, then read only that range.",
          "~0 becomes ~ and ~1 becomes /.",
          "Any other character after ~ is an invalid escape.",
          "So the function returns -1 for those.",
          "Then build with make test and mark T2 done."),
    tool("grep", pattern="^static .*parse_", path=f"{ROOT}/parson.c"),
    tool("read", filePath=f"{ROOT}/parson.c", offset=1590, limit=70),
    tool("edit", filePath=f"{ROOT}/parson.c"),
    tool("bash", command="make test >/dev/null && ./test | tail -1"),
    tool("bash", command="bonsai checkpoint --task T2 --status done --command 'make test' --result ok"),
    say("T2 done: decode_pointer_token() added at parson.c:1612; make test passes.\nNext: T3, the array index parser."),
]


def main() -> None:
    task = Task("T2", "write the token decoder helper (~0, ~1, invalid escapes)", "in_progress", "small", 8, [], {})
    print(task_header(task, 3))
    for ev in SESSION:
        for line in events.render(ev, ROOT):
            print(line)
    summary = session_summary(372, 5, 31_200, 98_304, 5.9, 0, False)
    print(outcome_line("T2", "done", summary, "T3", 3, 11))
    print()
    print(task_header(Task("T3", "write the array index parser (digits, no leading zeros, \"-\")", "pending",
                           "small", 7, [], {}), 4))
    print("    " + ui.faint("∴") + " " + ui.muted('T3: array indices. Digits only, no leading zeros, and "-" means past the end.'))


if __name__ == "__main__":
    main()

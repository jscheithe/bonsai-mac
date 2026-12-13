#!/usr/bin/env python3
"""Print a short example of `bonsai task` output for the README animation.

The session is made up (it mirrors a typical one from the parson-json-pointer
eval), but every line is rendered by bonsai's own code, so it looks exactly like
the real thing.
"""
import os
import sys
from datetime import datetime
from pathlib import Path

os.environ.setdefault("FORCE_COLOR", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bonsai import events, server, ui  # noqa: E402
from bonsai.plan import Task  # noqa: E402
from bonsai.session import status_line  # noqa: E402
from bonsai.summary import session_details, session_summary  # noqa: E402
from bonsai.task import outcome_line, task_header  # noqa: E402

GB = 2**30
WINDOW = 98_304   # the `long` profile; memory and speed below are its measured values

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


def stats(steps, tools, context, peak, speeds, tokens_in=0, tokens_out=0, startup=0.0) -> events.Stats:
    st = events.Stats(steps=steps, tools=tools, context=context, peak_context=peak, tok_per_s=speeds[-1],
                      input_tokens=tokens_in, output_tokens=tokens_out, first_step_s=startup)
    st.speed_sum, st.speed_n = sum(speeds), len(speeds)
    return st


def main() -> None:
    task = Task("T2", "write the token decoder helper (~0, ~1, invalid escapes)", "in_progress", "small", 8, [], {})
    print(task_header(task, 3))
    view = events.View(ROOT)
    for i, ev in enumerate(SESSION):
        if i == 3:   # the periodic status line (every 10 minutes by default)
            mem = server.Memory(wired=int(11.6 * GB), free=int(2.4 * GB), swap_used=0, pressure="normal")
            print(status_line(600, stats(4, 2, 29_800, 29_800, [6.1, 6.0, 5.9, 5.8]), WINDOW, mem))
        for line in view.lines(ev):
            print(line)
    end = stats(6, 5, 31_200, 31_200, [6.1, 6.0, 5.9, 5.8, 5.9, 5.9], 31_400, 2_900, 44)
    end.add_memory(int(11.7 * GB), int(2.2 * GB), 0, "normal", 0)
    end.cache_read_tokens = 141_000
    ended = datetime.now().replace(hour=14, minute=20, second=31)
    print(outcome_line("T2", "done", session_summary(742, ended=ended), "T3", 3, 11))
    ui.kv(session_details(end, WINDOW))
    print()
    print(task_header(Task("T3", "write the array index parser (digits, no leading zeros, \"-\")", "pending",
                           "small", 7, [], {}), 4))
    print("    " + ui.faint("∴") + " " + ui.muted('T3: array indices. Digits only, no leading zeros, and "-" means past the end.'))


if __name__ == "__main__":
    main()

"""Every line bonsai prints fits the terminal: ui.wrap, and the main views at 60 columns
(the narrowest bonsai lays out for) and 80. The other tests run at 120, where most long
lines still fit."""
import argparse
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from helpers import IsolatedTest, terminal, too_wide

from bonsai import cli, ui
from bonsai.config import Settings

NARROW = (60, 80)
WARNING = ("  ! T0 produced only 5 tasks; big tasks tend to overflow the context. If the goal is more "
           "than a small change, consider `bonsai task --new` with a more detailed goal.")
MEMORY = ("    memory  wired peak 12.7 GB · available ≥ 0.6 GB · swap +0.2 GB · model server 4.1 GB "
          "· pressure warn")


class WrapTests(unittest.TestCase):
    def test_a_line_that_fits_is_left_alone(self):
        line = "    resume it:        bonsai task"
        self.assertEqual(ui.wrap(line, 60), [line])
        self.assertEqual(ui.wrap("a\nb", 60), ["a", "b"])

    def test_continuation_lines_start_under_the_text(self):
        for cols in NARROW:
            lines = ui.wrap(WARNING, cols)
            self.assertGreater(len(lines), 1)
            self.assertTrue(all(len(l) <= cols for l in lines), lines)
            self.assertTrue(all(l.startswith("    ") and l[4] != " " for l in lines[1:]), lines)
            self.assertEqual(" ".join(l.strip() for l in lines), WARNING.strip())
        item = "    │ - " + "word " * 30
        self.assertTrue(all(l.startswith("        w") for l in ui.wrap(item, 60)[1:]))

    def test_an_indent_can_be_given(self):
        lines = ui.wrap(MEMORY, 60, indent=12)
        self.assertTrue(all(l.startswith(" " * 12) and l[12] != " " for l in lines[1:]), lines)
        bar = "    │ "
        lines = ui.wrap(bar + "x " * 60, 60, indent=bar)
        self.assertTrue(all(l.startswith(bar) for l in lines), lines)

    def test_items_stay_whole(self):
        lines = ui.wrap(MEMORY, 80, indent=12)
        self.assertEqual(lines, ["    memory  wired peak 12.7 GB · available ≥ 0.6 GB · swap +0.2 GB ·",
                                 "            model server 4.1 GB · pressure warn"])
        two = "    the plan and its progress:  bonsai status        resume it:  bonsai task"
        self.assertEqual(ui.wrap(two, 60), ["    the plan and its progress:  bonsai status",
                                            "    resume it:  bonsai task"])   # a wide gap ends an item too

    def test_a_list_that_does_not_fit_gets_a_line_per_item(self):
        few = ["parson.c", "tests.c"]
        many = [f"src/ledger/module_{i}.py" for i in range(8)]
        with terminal(80):
            self.assertEqual(ui.kv_items("changed", few, pad=7), [("changed", "parson.c, tests.c")])
            self.assertEqual(ui.kv_items("changed", [], pad=7), [("changed", "nothing")])
            rows = ui.kv_items("changed", many, pad=7)
            self.assertEqual(rows, [("changed", many[0])] + [("", f) for f in many[1:]])
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(out):
                ui.kv(rows)
            self.assertEqual(out.getvalue().splitlines()[1].strip(), many[1])

    def test_a_long_word_stays_whole(self):
        path = "~/s/bonsai/evals/runs/" + "x" * 80 + "/repo/.bonsai/logs/iter-03.jsonl"
        lines = ui.wrap(f"    log: {path}", 60)
        self.assertEqual(lines, ["    log:", f"    {path}"])
        tag = "x\u00a0←\u00a0code"                   # a no-break space joins like a letter
        self.assertEqual(ui.wrap(f"{tag} {tag}", 12), [tag, tag])

    def test_exact_keeps_every_character(self):
        line = "    $ bash " + "gcc  -Wall " * 20
        lines = ui.wrap(line, 60, indent=11, exact=True)
        self.assertTrue(all(len(l) == 60 for l in lines[:-1]), lines)
        self.assertEqual(lines[0] + "".join(l[11:] for l in lines[1:]), line)

    def test_colours_carry_over_and_are_never_cut(self):
        ui.COLOR = True
        try:
            text = f"  {ui.warn_text('!')} failed: {ui.muted('a muted note ' * 12)}end"
            lines = ui.wrap(text, 60)
            exact = ui.wrap(f"    {ui.faint('│')} {ui.muted('x' * 130)}", 60, indent=f"    {ui.faint('│')} ",
                            exact=True)
        finally:
            ui.COLOR = False
        for wrapped in (lines, exact):
            for line in wrapped:
                self.assertLessEqual(ui.visible_len(line), 60, wrapped)
                self.assertNotIn("\x1b", ui.strip_ansi(line))          # no escape code cut in half
            for line in wrapped[1:-1]:
                self.assertTrue(line.endswith("\x1b[0m"), wrapped)     # each line closes its colour
        self.assertIn(ui.PALETTE["muted"], lines[1].split("a muted")[0])  # and the next one reopens it
        self.assertEqual(" ".join(ui.strip_ansi(l).strip() for l in lines), ui.strip_ansi(text).strip())

    def test_everything_printed_is_wrapped(self):
        out = io.StringIO()
        with terminal(60), redirect_stdout(out), redirect_stderr(out):
            ui.warn(WARNING[4:])
            ui.fail(WARNING[4:])
            ui.ok(WARNING[4:])
            ui.info(WARNING[4:])
            ui.hint(WARNING[4:])
            ui.say(WARNING)
            ui.kv([("memory", MEMORY[12:]), ("tokens", "context peak 20.2K of 48K (41%)")])
        self.assertEqual(too_wide(out.getvalue(), 60), [])
        self.assertIn("            swap +0.2 GB", out.getvalue())   # kv values wrap under the value


class NarrowCliTests(IsolatedTest):
    """The command line's own views at 60 and 80 columns."""
    EVALS = Path(__file__).resolve().parents[1] / "evals"

    def printed(self, argv) -> str:
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            try:
                cli.main(argv)
            except SystemExit:
                pass
        return out.getvalue()

    def check(self, argv):
        for cols in NARROW:
            with terminal(cols):
                out = self.printed(argv)
            self.assertTrue(out.strip(), argv)
            self.assertEqual(too_wide(out, cols), [], f"{argv} at {cols} columns:\n{out}")

    def test_help_of_every_command(self):
        def walk(parser, words):
            yield words
            for a in parser._actions:
                if isinstance(a, argparse._SubParsersAction):
                    for name, sub in a.choices.items():
                        yield from walk(sub, words + [name])
        self.check([])
        for words in walk(cli.build_parser(), []):
            self.check(words + ["--help"])

    def test_profiles(self):
        self.check(["profile"])

    def test_eval_lists(self):
        ev = ["eval", "--evals", str(self.EVALS)]
        self.check(ev)
        self.check([*ev, "list"])
        for name in ("16g-defaults", "parson-json-pointer", "ledger-import-vague"):
            self.check([*ev, "list", name])

    def test_status_and_watch_without_a_task(self):
        self.check(["status"])
        self.check(["watch", "--dir", str(self.tmp)])

    def test_a_session_log_replayed_by_watch(self):
        from bonsai import watch
        from bonsai.plan import Plan
        project = self.tmp / "proj"
        Plan(project).create("g")
        logs = project / ".bonsai" / "logs"
        logs.mkdir(parents=True)
        long = "a sentence the model wrote that goes on for longer than any terminal is wide " * 2
        events = [
            {"type": "reasoning", "part": {"text": "\n".join([long] * 6)}},
            {"type": "text", "part": {"text": f"{long}\n- {long}\n1. {long}"}},
            {"type": "tool_use", "part": {"tool": "bash", "state": {
                "status": "completed", "input": {"command": "gcc " + "-Wall " * 30 + "\nmake test"},
                "output": "x" * 150 + "\nTests passed: 427", "metadata": {"exit": 1, "diff": "+" + "y" * 150},
                "time": {"start": 0, "end": 1000}}}},
            {"type": "tool_use", "part": {"tool": "read", "state": {
                "status": "completed", "input": {"filePath": f"{project}/{'deep/' * 20}parson.c"}}}},
            {"type": "status", "text": "    ⏱ 10m00s  step 3 · ctx 25.2K/96K (26%) · 6.0 t/s · wired 12.1 GB · "
                                       "available 0.8 GB · swap 1.0 GB · pressure warn"},
            {"type": "steer", "part": {"text": long}},
            {"type": "error", "part": {}, "error": {"message": long}},
            {"type": "session_end", "outcome": "✓ T0 done  19m56s · 18:09–18:29 · next T1 · 1/6 done",
             "rows": [["memory", MEMORY[12:]], ["work", "11 steps · 16 tool calls · start-up 1m18s"]],
             "lines": [WARNING.strip()]},
        ]
        (logs / "iter-01.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
        (logs / "iterations.jsonl").write_text(json.dumps({"n": 1, "task": "T0", "title": "Plan " * 30}) + "\n")
        for cols in NARROW:
            for verbose in (False, True):
                with terminal(cols):
                    rc, out = self.capture(watch.watch, project, Settings.load(), verbose=verbose, replay=500)
                self.assertEqual(rc, 0, out)
                self.assertIn("Tests passed: 427" if verbose else "more line", out)
                self.assertEqual(too_wide(out, cols), [], f"{cols} columns, verbose={verbose}:\n{out}")


if __name__ == "__main__":
    unittest.main()

import unittest

from helpers import FIXTURES

from bonsai import events, ui


class EventTests(unittest.TestCase):
    def test_parse_ignores_noise(self):
        self.assertIsNone(events.parse("INFO starting"))
        self.assertIsNone(events.parse("{not json"))
        self.assertEqual(events.parse('{"type":"text"}')["type"], "text")

    def test_stats_from_a_real_run(self):
        evs, st = events.read_log(FIXTURES / "kilo-run.jsonl")
        self.assertEqual(len(evs), 6)
        self.assertTrue(st.session_id.startswith("ses_"))
        self.assertEqual(st.steps, 2)
        self.assertEqual(st.tools, 1)
        self.assertEqual(st.tool_errors, 0)
        self.assertEqual(st.context, 15242)
        self.assertEqual(st.output_tokens, 84)
        self.assertGreater(st.tok_per_s, 0)

    def test_cost_as_kilo_reports_it(self):
        st = events.Stats()
        for cost in (0.0125, None, 0, 0.0075, "x"):
            st.add({"type": "step_finish", "part": {"cost": cost, "tokens": {
                "total": 1000, "input": 100, "output": 10, "cache": {"read": 900}}}})
        self.assertAlmostEqual(st.cost, 0.02)
        self.assertEqual(st.as_dict()["cost"], 0.02)
        self.assertEqual((st.input_tokens, st.cache_read_tokens), (500, 4500))

    def test_compaction_is_detected(self):
        evs, st = events.read_log(FIXTURES / "kilo-compaction.jsonl")
        self.assertEqual(st.compactions, 1)
        lines = [l for ev in evs for l in events.render(ev, "/work/proj")]
        self.assertTrue(any("context compacted" in l for l in lines))
        self.assertFalse(any("Continue if you have next steps" in l for l in lines))

    def test_first_compaction_is_recorded(self):
        _, st = events.read_log(FIXTURES / "kilo-compaction.jsonl")
        fc = st.first_compaction
        # Kilo writes the summary in a step of its own, then emits the compaction event.
        self.assertEqual((fc["step"], fc["tools"]), (4, 3))
        self.assertEqual(fc["context"], 16142)
        self.assertIsNotNone(fc["minutes"])
        self.assertEqual(st.as_dict()["first_compaction"], fc)

    def test_error_event(self):
        evs, st = events.read_log(FIXTURES / "kilo-error.jsonl")
        self.assertEqual(st.errors, ["upstream command exited prematurely"])
        self.assertIn("upstream command exited prematurely", events.render(evs[0])[0])

    def test_render_tools(self):
        def tool(name, inp, meta=None, status="completed"):
            return {"type": "tool_use", "part": {"tool": name, "state": {
                "status": status, "input": inp, "metadata": meta or {}, "error": "boom"}}}
        root = "/work/proj"
        read = events.render(tool("read", {"filePath": "/work/proj/src/a.c", "offset": 100, "limit": 50}), root)[0]
        self.assertIn("src/a.c:100-149", read)
        bash = events.render(tool("bash", {"command": "make test\necho hi"}, {"exit": 2}), root)[0]
        self.assertIn("make test", bash)
        self.assertIn("exit 2", bash)
        grep = events.render(tool("grep", {"pattern": "foo", "path": root}, {"matches": 1}), root)[0]
        self.assertIn('"foo" in .', grep)
        self.assertIn("1 match", grep)
        err = events.render(tool("edit", {"filePath": "/work/proj/a.c"}, status="error"), root)[0]
        self.assertIn("boom", err)

    def test_stats_counts_failed_commands_and_edits(self):
        st = events.Stats()
        st.add({"type": "tool_use", "part": {"tool": "bash", "state": {"status": "completed",
                                                                        "metadata": {"exit": 1}}}})
        st.add({"type": "tool_use", "part": {"tool": "edit", "state": {"status": "completed",
                                                                        "input": {"filePath": "x.c"}}}})
        self.assertEqual(st.tool_errors, 1)
        self.assertEqual(st.files_edited, {"x.c"})

    def test_agent_text_is_shown_in_full(self):
        ev = {"type": "text", "part": {"type": "text", "text": "\n".join(f"line {i}" for i in range(10))}}
        out = events.render(ev)
        self.assertEqual(len(out), 10)              # nothing elided, verbose or not
        self.assertNotIn("more line", "\n".join(out))
        long = "word " * 60 + "END"
        out = events.render({"type": "text", "part": {"text": "- " + long}})
        self.assertGreater(len(out), 1)             # wrapped, not cut
        self.assertNotIn("…", "\n".join(out))
        self.assertIn("END", out[-1])
        self.assertTrue(all(len(l) <= 120 for l in out), out)
        self.assertTrue(out[1].startswith("    │   word"), out[1])  # under the list item's text

    def test_shortened_lines_end_in_the_same_column(self):
        long = "x" * 300
        thought = events.render({"type": "reasoning", "part": {"text": long}})[0]
        bash = events.render({"type": "tool_use", "part": {"tool": "bash", "state": {
            "status": "completed", "input": {"command": long}, "metadata": {}}}})[0]
        other = events.render({"type": "tool_use", "part": {"tool": "skill", "state": {
            "status": "completed", "title": long, "input": {}}}})[0]
        self.assertEqual({len(ui.strip_ansi(l)) for l in (thought, bash, other)}, {120})

    def test_thinking_shows_first_and_last_two_lines(self):
        evs, _ = events.read_log(FIXTURES / "kilo-thinking.jsonl")
        lines = [l for ev in evs if ev["type"] == "reasoning" for l in events.render(ev)]
        self.assertIn("First I look at the plan.", lines[0])
        self.assertIn("2 more lines", lines[2])
        self.assertIn("Decision: run make test.", lines[4])
        self.assertTrue(lines[5].endswith("Tests pass."))  # short thoughts are shown whole

    def test_verbose_thinking_keeps_every_line(self):
        text = "\n".join(f"thought {i}" for i in range(10))
        ev = {"type": "reasoning", "part": {"text": text}}
        normal = events.render(ev)
        verbose = events.render(ev, verbose=True)
        self.assertTrue(any("more lines" in l for l in normal))
        self.assertNotIn("thought 5", "\n".join(normal))
        self.assertEqual(len(verbose), 10)
        self.assertIn("thought 5", "\n".join(verbose))

    def test_verbose_tool_keeps_the_whole_command_output_and_duration(self):
        ev = {"type": "tool_use", "part": {"tool": "bash", "state": {
            "status": "completed", "input": {"command": "echo one\necho two"},
            "output": "one\ntwo", "metadata": {"exit": 0},
            "time": {"start": 1000, "end": 2000}}}}
        normal = "\n".join(events.render(ev))
        verbose = "\n".join(events.render(ev, verbose=True))
        self.assertNotIn("echo two", normal)
        self.assertNotIn("one\ntwo", normal)
        self.assertIn("echo two", verbose)
        self.assertIn("one", verbose)
        self.assertIn("two", verbose)
        self.assertIn("1.0s", verbose)

    def test_verbose_wraps_a_long_tool_command_instead_of_shortening_it(self):
        command = "gcc " + "-Wall " * 40
        ev = {"type": "tool_use", "part": {"tool": "bash", "state": {
            "status": "completed", "input": {"command": command},
            "output": "", "metadata": {"exit": 0}}}}
        normal = "\n".join(events.render(ev))
        verbose = "\n".join(events.render(ev, verbose=True))
        self.assertIn("…", normal)
        self.assertNotIn("…", verbose)
        self.assertGreater(len(events.render(ev, verbose=True)), 1)
        self.assertGreater(verbose.count("-Wall"), normal.count("-Wall"))
        self.assertTrue(all(len(line) <= 120 for line in events.render(ev, verbose=True)))

    def test_verbose_tool_shows_the_diff(self):
        ev = {"type": "tool_use", "part": {"tool": "edit", "state": {
            "status": "completed", "input": {"filePath": "/p/a.c"},
            "output": "Edit applied successfully.",
            "metadata": {"diff": "@@ -1 +1 @@\n-old\n+new"}}}}
        normal = "\n".join(events.render(ev))
        verbose = "\n".join(events.render(ev, verbose=True))
        self.assertNotIn("-old", normal)
        self.assertIn("-old", verbose)
        self.assertIn("+new", verbose)

    def test_verbose_write_shows_its_content(self):
        ev = {"type": "tool_use", "part": {"tool": "write", "state": {
            "status": "completed", "input": {"filePath": "/p/a.c", "content": "int x;\nint y;"},
            "output": "Successfully wrote to /p/a.c", "metadata": {}}}}
        normal = "\n".join(events.render(ev))
        verbose = "\n".join(events.render(ev, verbose=True))
        self.assertNotIn("int x;", normal)
        self.assertIn("+int x;", verbose)
        self.assertIn("+int y;", verbose)

    def test_verbose_log_keeps_raw_diagnostics(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "iter-01.jsonl"
            path.write_text(json.dumps({"type": "text", "part": {"text": "hello"}}) + "\n"
                            + "warning: a raw harness line\n")
            normal, _ = events.render_log(path)
            verbose, _ = events.render_log(path, verbose=True)
        self.assertNotIn("raw harness line", "\n".join(normal))
        self.assertIn("raw harness line", "\n".join(verbose))

    def test_both_views_show_an_element_the_same_way(self):
        long = "the request exceeds the available context size, try increasing it " * 3
        for ev in ({"type": "error", "error": {"data": {"message": long}}},
                   {"type": "text", "part": {"type": "compaction"}},
                   {"type": "tool_use", "part": {"tool": "edit", "state": {
                       "status": "error", "input": {"filePath": "/p/a.c"}, "error": "no match",
                       "output": "no match", "time": {"start": 0, "end": 2500}}}}):
            normal, verbose = events.render(ev), events.render(ev, verbose=True)
            self.assertEqual(normal, verbose[:len(normal)], ev["type"])     # verbose only adds
        bash = {"type": "tool_use", "part": {"tool": "bash", "state": {
            "status": "completed", "input": {"command": "make"}, "output": "x\nlast words",
            "metadata": {"exit": 2}, "time": {"start": 0, "end": 300}}}}
        self.assertEqual(events.render(bash)[0], events.render(bash, verbose=True)[0])
        self.assertIn("last words", events.render(bash)[0])
        self.assertNotIn("0.3s", events.render(bash, verbose=True)[0])     # quick tools: no time

    def test_a_faint_rule_starts_each_step(self):
        def tool(name="read"):
            return {"type": "tool_use", "part": {"tool": name, "state": {
                "status": "completed", "input": {"filePath": "/p/a.c", "command": "make"}}}}
        think = {"type": "reasoning", "part": {"text": "next"}}
        fin, start = {"type": "step_finish", "part": {}}, {"type": "step_start", "part": {}}
        rule = events.STEP_RULE

        def shown(evs):
            view = events.View()
            return ["RULE" if rule in l else l.split()[0] for ev in evs for l in view.lines(ev)]
        # Pi: thinking, step_finish, then the step's tool calls; a step may only call tools
        self.assertEqual(shown([think, fin, tool(), tool(), think, fin, tool(), fin, tool()]),
                         ["∴", "→", "→", "RULE", "∴", "→", "RULE", "→"])
        # Kilo: step_start, thinking, tool calls, step_finish
        self.assertEqual(shown([start, think, tool(), fin, start, think, tool(), fin, start, tool(), fin]),
                         ["∴", "→", "RULE", "∴", "→", "RULE", "→"])
        # heartbeat lines and session summaries don't start a step
        status = {"type": "status", "text": "⏱ 10m"}
        view = events.View(verbose=True)
        lines = [l for ev in (think, tool(), status, think) for l in view.lines(ev)]
        self.assertEqual(sum(rule in l for l in lines), 1)
        self.assertIn(rule, lines[3])

    def test_verbose_replays_logged_status_and_session_summary(self):
        status = {"type": "status", "text": "    ⏱ 10m00s  step 3 · ctx 25.2K/96K (26%)"}
        end = {"type": "session_end",
               "outcome": "✓ T11 done  12m55s · no tasks left · 12/12 done",
               "rows": [["work", "8 steps · 10 tool calls"], ["speed", "5.7 t/s average"]],
               "lines": ["committed"]}
        self.assertEqual(events.render(status), [])
        self.assertEqual(events.render(end), events.render(end, verbose=True))   # in both views
        status_out = "\n".join(events.render(status, verbose=True))
        end_out = "\n".join(events.render(end, verbose=True))
        self.assertIn("10m00s", status_out)
        self.assertIn("T11 done", end_out)
        self.assertIn("8 steps", end_out)
        self.assertIn("5.7 t/s", end_out)
        self.assertIn("committed", end_out)

    def test_session_meta_gives_the_spinner_the_task_label_and_window(self):
        st = events.Stats()
        st.add({"type": "session_meta", "label": "T2 · Parse the pointer", "context_limit": 49_152})
        st.add({"type": "step_finish", "part": {"tokens": {"total": 14_336, "input": 14_000, "output": 336}}})
        self.assertEqual(st.label, "T2 · Parse the pointer")
        self.assertEqual(st.context_limit, 49_152)
        detail = events.live_detail(st)
        self.assertIn("48K", detail)
        self.assertIn("29%", detail)

    def test_failed_command_shows_last_output_line(self):
        ev = {"type": "tool_use", "part": {"tool": "bash", "state": {
            "status": "completed", "input": {"command": "make test"},
            "output": "cc -o test\nmake: *** [test] Error 1\n", "metadata": {"exit": 2}}}}
        self.assertIn("make: *** [test] Error 1", events.render(ev)[0])

    def test_live_detail(self):
        st = events.Stats(steps=3, context=24576, tok_per_s=5.8)
        self.assertEqual(events.live_detail(st, 98304), "step 4 · ctx 24.6K/96K (25%) · 5.8 t/s")


if __name__ == "__main__":
    unittest.main()


class UntrustedTextTests(unittest.TestCase):
    """Model output, tool output and file names reach the terminal: no escape sequences."""

    EVIL = "a\x1b]52;c;cm0gLXJmIH4=\x07b\x1b[2J\x9b31m\u202ec\rd"

    def assertClean(self, lines):
        text = "\n".join(lines)
        for bad in ("\x1b", "\x07", "\x9b", "\u202e", "\r"):
            self.assertNotIn(bad, text)

    def test_every_rendered_field_is_cleaned(self):
        evil = self.EVIL
        evs = [
            {"type": "text", "part": {"text": evil}},
            {"type": "reasoning", "part": {"text": evil}},
            {"type": "error", "error": {"data": {"message": evil}}},
            {"type": "error", "error": evil},
            {"type": "tool_use", "part": {"tool": "bash", "state": {
                "input": {"command": evil}, "metadata": {"exit": 1}, "output": evil}}},
            {"type": "tool_use", "part": {"tool": "read", "state": {"input": {"filePath": evil}}}},
            {"type": "tool_use", "part": {"tool": "grep", "state": {"input": {"pattern": evil, "path": evil}}}},
            {"type": "tool_use", "part": {"tool": "webfetch", "state": {"input": {"url": evil}}}},
            {"type": "tool_use", "part": {"tool": evil, "state": {"title": evil, "status": "error",
                                                                 "error": evil}}},
            {"type": "session_end", "outcome": evil, "failed": True, "rows": [[evil, evil]], "lines": [evil]},
        ]
        for ev in evs:
            out = events.render(ev, "/p", verbose=True)
            self.assertTrue(out, ev)
            self.assertClean(out)

    def test_plain_text_is_kept(self):
        out = events.render({"type": "text", "part": {"text": "Ünïcode → fine\ttabbed"}})
        self.assertIn("Ünïcode → fine tabbed", out[0])

    def test_task_titles_from_state_json_are_cleaned(self):
        from bonsai.plan import Plan
        t = Plan.tasks({"tasks": [{"id": "T1\x1b[8m", "title": self.EVIL}]})[0]
        self.assertClean([t.id, t.title])


class SparklineTests(unittest.TestCase):
    def test_scaling_and_width(self):
        from bonsai import ui
        self.assertEqual(ui.sparkline([0, 1, 2, 3, 4, 5, 6, 7]), "▁▂▃▄▅▆▇█")
        self.assertEqual(ui.sparkline([5, 5, 5]), "▄▄▄")                 # no range: flat middle
        self.assertEqual(ui.sparkline([2, 4], lo=0, hi=8), "▃▅")
        self.assertEqual(len(ui.sparkline(list(range(200)), width=50)), 50)
        self.assertEqual(ui.sparkline([]), "")


class MemoryStatsTests(unittest.TestCase):
    def test_peaks_and_model_server(self):
        from bonsai import events, summary
        gb = 2**30
        s = events.Stats()
        s.add_memory(12 * gb, 1 * gb, 2 * gb, "normal", 2 * gb, stored=5 * gb, server=1 * gb)
        s.add_memory(int(12.5 * gb), gb // 2, 6 * gb, "warn", 2 * gb, stored=11 * gb, server=7 * gb)
        d = s.as_dict()
        self.assertEqual(d["peak_swap_gb"], 6.0)
        self.assertEqual(d["peak_compressed_gb"], 11.0)
        self.assertEqual(d["peak_server_footprint_gb"], 7.0)
        self.assertTrue(any("model server 7.0 GB" in b for b in summary.memory_bits(s)))
        quiet = events.Stats()
        quiet.add_memory(12 * gb, gb, 0, "normal", 0)
        self.assertIsNone(quiet.as_dict()["peak_server_footprint_gb"])
        self.assertFalse(any("model server" in b for b in summary.memory_bits(quiet)))


class PowerStatsTests(unittest.TestCase):
    def test_peak_average_and_energy_from_the_running_sums(self):
        # As the power manager reports: the latest reading, and the sum and count of all
        # readings, published once a minute. Read every 15 s, as the runner does.
        from bonsai import events, summary
        s = events.Stats()
        self.assertIsNone(s.as_dict()["energy_wh"])                     # off macOS: nothing measured
        a = 1000 + 60 * 9000                     # the minute before the session ended at 30 s
        reads = [(0, 9.5, 1000, 10), (15, 9.5, 1000, 10), (30, 35.6, a, 70), (45, 35.6, a, 70),
                 (90, 16.2, a + 60 * 21100, 130),                                  # minute: 21.1 W
                 (150, 30.8, a + 60 * 21100 + 60 * 31500, 190), (165, 30.8, a + 60 * 52600, 190)]  # 31.5 W
        for t, w, acc, n in reads:
            s.add_power(t, w, acc, n)
        d = s.as_dict()
        self.assertEqual((d["peak_power_w"], d["avg_power_w"]), (31.5, 26.3))   # not the readings 35.6, 16.2
        self.assertEqual(s.minute_power, 31.5)
        self.assertEqual(d["energy_wh"], round(26.3 * 165 / 3600, 3))
        self.assertIn(("power", "peak 32 W · average 26 W · 1.21 Wh"),
                      [(k, ui.strip_ansi(v)) for k, v in summary.session_details(s, 0)])

    def test_without_running_sums_each_reading_holds_until_the_next(self):
        from bonsai import events, summary
        s = events.Stats()
        s.add_power(0, 30.0)
        s.add_power(60, 40.0)
        s.add_power(180, 20.0)
        d = s.as_dict()
        self.assertEqual((d["peak_power_w"], d["avg_power_w"]), (40.0, round(110 / 3, 1)))
        self.assertEqual(d["energy_wh"], round((30 * 60 + 40 * 120) / 3600, 3))
        one = events.Stats()
        one.add_power(0, 25.0, 1000, 10)                                # one reading: a peak, no energy yet
        self.assertEqual(summary.power_text(*[one.as_dict()[k] for k in
                                              ("peak_power_w", "avg_power_w", "energy_wh")]), "peak 25 W")

    def test_totals_over_sessions(self):
        from bonsai import summary
        recs = [{"peak_power_w": 40.0, "avg_power_w": 30.0, "energy_wh": 15.0},    # half an hour
                {"peak_power_w": 35.0, "avg_power_w": 20.0, "energy_wh": 10.0},    # half an hour
                {"peak_wired_gb": 12.0}]                                           # an older record
        self.assertEqual(summary.power_totals(recs), (40.0, 25.0, 25.0))
        self.assertEqual(summary.power_totals([{"peak_wired_gb": 12.0}]), (None, None, None))
        self.assertEqual(summary.power_text(40.0, 25.0, 25.0), "peak 40 W · average 25 W · 25 Wh")


class FitTests(unittest.TestCase):
    """Output fits the terminal (COLUMNS is 120 in the tests)."""

    def test_helpers(self):
        name = "2026-12-03-1014-parson-json-pointer-single-max"
        short = ui.middle(name, 30, 15)
        self.assertEqual(len(short), 30)
        self.assertTrue(short.startswith("2026-12-03-1014"))
        self.assertTrue(short.endswith("single-max"))
        self.assertEqual(ui.middle("short", 30), "short")
        self.assertEqual(ui.clip("x" * 200), "x" * 119 + "…")
        coloured = "\033[1mbold\033[0m and more text"
        cut = ui.clip(coloured, 8)
        self.assertEqual(ui.strip_ansi(cut), "bold an…")
        self.assertEqual(ui.fit_list(["aaaa", "bbbb", "cccc", "dddd"], 20), "aaaa, bbbb, +2 more")
        self.assertEqual(ui.fit_list(["aa", "bb"], 20), "aa, bb")

    def test_table_shrinks_the_named_column(self):
        import io
        from contextlib import redirect_stdout
        out = io.StringIO()
        long = "2026-12-03-1014-" + "very-long-problem-name-" * 4 + "single-max"
        with redirect_stdout(out):
            ui.table(["run", "status"], [[long, "complete"]], indent=4, shrink=[0], keep_start=15)
        lines = out.getvalue().splitlines()
        self.assertTrue(all(len(line) <= 120 for line in lines), lines)
        self.assertIn("2026-12-03-1014", lines[1])
        self.assertIn("complete", lines[1])

    def test_log_lines_fit(self):
        from types import SimpleNamespace as N
        from bonsai import events, session
        from bonsai.config import REASONING_BUDGET_MESSAGE
        st = N(steps=8, context=33000, peak_context=50000, tok_per_s=5.1, avg_tok_per_s=5.6, compactions=1)
        mem = N(wired=int(11.9 * 2**30), free=int(0.8 * 2**30), swap_used=2**30, pressure="warn")
        line = session.status_line(1200, st, 98304, mem, 0)
        self.assertLessEqual(len(line), 120)
        self.assertIn("compacted ×1", line)        # before the memory figures, so it survives
        line = session.status_line(1200, st, 98304, mem, 0, running="bash `sqlite3 velo.db < "
                                   "reports/03_revenue_by_month.sql`", running_s=360)
        self.assertLessEqual(ui.visible_len(line), 120)
        self.assertIn("running 6m00s", line)       # a command that may hang comes before the figures
        ev = {"type": "tool_use", "part": {"tool": "bash", "state": {
            "status": "completed", "input": {"command": "gcc " + "-Wall " * 40},
            "metadata": {"exit": 1}, "output": "1 error generated."}}}
        [line] = events.render(ev)
        self.assertLessEqual(len(line), 120)
        self.assertIn("exit 1  1 error generated.", line)
        ev = {"type": "reasoning", "part": {"text": "next = json_get" + REASONING_BUDGET_MESSAGE}}
        self.assertEqual([l.strip() for l in events.render(ev)],
                         ["∴ next = json_get", "∴ " + events.BUDGET_NOTE])

    def test_a_quiet_full_context_explains_itself(self):
        from types import SimpleNamespace as N
        from bonsai import session
        full = N(context=123_000)
        note = session.compaction_note(full, 131_072, 600, 600)
        self.assertIn("10m", note)
        self.assertIn("93%", note)
        self.assertIn("compaction summary", note)
        self.assertEqual(session.compaction_note(full, 131_072, 300, 600), "")   # not quiet yet
        self.assertEqual(session.compaction_note(full, 0, 600, 600), "")         # unknown window
        self.assertEqual(session.compaction_note(full, 131_072, 600, 0), "")     # status lines off
        self.assertEqual(session.compaction_note(full, 131_072, 600, 600, "tool_use"), "")   # a long tool
        self.assertEqual(session.compaction_note(N(context=100_000), 131_072, 600, 600), "")

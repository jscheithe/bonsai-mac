import unittest

from helpers import FIXTURES

from bonsai import events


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

    def test_text_is_truncated_unless_verbose(self):
        ev = {"type": "text", "part": {"type": "text", "text": "\n".join(f"line {i}" for i in range(10))}}
        short = events.render(ev)
        self.assertEqual(len(short), 5)  # first two, "… 6 more lines", last two
        self.assertIn("line 0", short[0])
        self.assertIn("6 more lines", short[2])
        self.assertIn("line 9", short[4])
        self.assertEqual(len(events.render(ev, verbose=True)), 10)

    def test_thinking_shows_first_and_last_two_lines(self):
        evs, _ = events.read_log(FIXTURES / "kilo-thinking.jsonl")
        lines = [l for ev in evs if ev["type"] == "reasoning" for l in events.render(ev)]
        self.assertIn("First I look at the plan.", lines[0])
        self.assertIn("2 more lines", lines[2])
        self.assertIn("Decision: run make test.", lines[4])
        self.assertTrue(lines[5].endswith("Tests pass."))  # short thoughts are shown whole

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

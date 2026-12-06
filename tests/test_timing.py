import json
import tempfile
import unittest
from pathlib import Path

from bonsai import config as cfg
from bonsai.evals import timing

SERVER_LOG = """\
1.2.3 I slot launch_slot_: id  0 | task 10 | processing task
1.2.4 I slot print_timing: id  0 | task 10 | prompt eval time =   20000.00 ms /  1000 tokens (   20.00 ms per token,    50.00 tokens per second)
1.2.4 I slot print_timing: id  0 | task 10 |        eval time =   50000.00 ms /   300 tokens (  166.67 ms per token,     6.00 tokens per second)
1.2.5 I slot      release: id  0 | task 10 | stop processing: n_tokens = 18000, truncated = 0
1.2.6 I slot print_timing: id  0 | task 11 | prompt eval time =    1000.00 ms /    50 tokens
1.2.6 I slot print_timing: id  0 | task 11 |        eval time =  100000.00 ms /   400 tokens
1.2.7 I slot      release: id  0 | task 11 | stop processing: n_tokens = 41000, truncated = 0
"""


def finish(ctx, reason="tool-calls", output=100):
    return {"type": "step_finish", "part": {"reason": reason, "tokens": {
        "input": 100, "output": output, "cache": {"read": ctx - 100}}}}


def tool(status="completed", start=1000, end=3000):
    return {"type": "tool_use", "part": {"tool": "bash", "state": {
        "status": status, "time": {"start": start, "end": end}}}}


class TimingTests(unittest.TestCase):
    def setUp(self):
        self.rdir = Path(tempfile.mkdtemp())
        (self.rdir / "logs").mkdir()

    def log(self, name, events):
        (self.rdir / "logs" / name).write_text("\n".join(json.dumps(e) for e in events) + "\n")

    def test_server_log(self):
        (self.rdir / "logs" / "server.log").write_text(SERVER_LOG)
        reqs = timing.server_requests(self.rdir / "logs" / "server.log")
        self.assertEqual([(r.prompt_tokens, r.gen_tokens, r.context) for r in reqs],
                         [(1000, 300, 18000), (50, 400, 41000)])
        st = timing.run_stats(self.rdir)
        self.assertEqual((st["prefill_seconds"], st["decode_seconds"], st["decode_tokens"]), (21, 150, 700))
        self.assertEqual([b[0] for b in st["decode_by_context"]], [16_000, 40_000])
        self.assertIn("generation speed by context (t/s): 16–24K 6.0, 40–48K 4.0",
                      "\n".join(timing.time_lines(st)))

    def test_kilo_steps(self):
        self.log("iter-01.jsonl", [
            {"type": "step_start"},
            {"type": "reasoning", "part": {"text": "think " + cfg.REASONING_BUDGET_MESSAGE}},
            tool(), finish(20_000),
            {"type": "step_start"},
            {"type": "reasoning", "part": {"text": "abc"}},
            {"type": "text", "part": {"text": "x"}},
            finish(50_000, reason="length"),
            {"type": "step_start"},
            {"type": "reasoning", "part": {"text": "cut off by the end of the session"}},
        ])
        st = timing.steps(self.rdir)
        self.assertEqual([(s["context"], s["budget"], s["finish"], s["tools"]) for s in st],
                         [(20_000, True, "tool-calls", 1), (50_000, False, "length", 0)])
        stats = timing.run_stats(self.rdir)
        self.assertEqual((stats["steps"], stats["budget_hits"], stats["length_stops"], stats["tool_seconds"]),
                         (2, 1, 1, 2))

    def test_pi_steps_have_no_step_start_and_tools_after_finish(self):
        self.log("iter-01.jsonl", [
            {"type": "session"},
            {"type": "reasoning", "part": {"text": "plan"}},
            finish(10_000),
            tool(status="error"), tool(),
            {"type": "reasoning", "part": {"text": "next"}},
            {"type": "text", "part": {"text": "done"}},
            finish(12_000, reason="stop"),
        ])
        st = timing.steps(self.rdir)
        self.assertEqual([(s["context"], s["reasoning"], s["tools"], s["tool_errors"]) for s in st],
                         [(10_000, 4, 2, 1), (12_000, 4, 0, 0)])

    def test_no_logs(self):
        self.assertEqual(timing.run_stats(self.rdir), {})
        self.assertEqual(timing.time_lines({}), [])


if __name__ == "__main__":
    unittest.main()

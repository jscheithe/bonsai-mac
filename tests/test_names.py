"""Model and profile of run and bench records, old (before 0.7) and new."""
import importlib.util
import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import helpers  # the path to src, plain output

from bonsai import config as cfg
from bonsai.evals import names


class NamesTests(unittest.TestCase):
    def test_new_records(self):
        info = {"model": "qwen4", "model_name": "Qwen4 35B-A3B", "quant": "UD-IQ2_XXS", "profile": "fast",
                "local": True}
        self.assertEqual((names.model_of(info), names.profile_of(info), names.model_name_of(info)),
                         ("qwen4", "fast", "Qwen4 35B-A3B"))
        self.assertEqual(names.setup(info), "qwen4 UD-IQ2_XXS · fast")
        self.assertEqual(names.model_text(info), "Qwen4 35B-A3B · UD-IQ2_XXS")

    def test_the_quant_of_old_runs(self):
        old = {"model": "bonsai/bonsai-fast", "profile": "fast", "local": True}
        self.assertEqual(names.quant_of(old), "Q2_0")                       # Homebrew's llama.cpp
        self.assertEqual(names.quant_of(dict(old, llama_server="prismml 12368 (cefef7c9d)")), "PTQ1_0")
        self.assertEqual(names.quant_of(dict(old, weights="bonsai-pq2")), "PQ2_0")
        self.assertEqual(names.quant_of({"model": "bonsai/bonsai-qwen4-fast", "profile": "qwen4-fast",
                                         "local": True}), "UD-IQ2_XXS")
        self.assertEqual(names.quant_of({"model": "x/y", "local": False}), "")

    def test_old_runs(self):
        cases = [
            # Bonsai's built-in profile, before models: no weights recorded
            ({"model": "bonsai/bonsai-fast", "profile": "fast", "local": True}, "bonsai", "fast"),
            # Qwen4's built-in profile: the name carries the model
            ({"model": "bonsai/bonsai-qwen4-fast", "profile": "qwen4-fast", "local": True}, "qwen4", "fast"),
            # a suite's own profile on another file: weights says which model
            ({"model": "bonsai/bonsai-fast-pq2", "profile": "fast-pq2", "weights": "bonsai-pq2",
              "local": True}, "bonsai", "fast-pq2"),
            # a suite's own Qwen4 profile on Qwen4's own file (no weights): its name says so
            ({"model": "bonsai/bonsai-fast-qwen4", "profile": "fast-qwen4", "local": True}, "qwen4", "fast-qwen4"),
            # runs from before `local` was recorded
            ({"model": "bonsai/bonsai-long", "profile": "long"}, "bonsai", "long"),
        ]
        for info, model, profile in cases:
            with self.subTest(info=info):
                self.assertEqual((names.model_of(info), names.profile_of(info)), (model, profile))
        self.assertEqual(names.model_name_of(cases[1][0]), "Qwen4 35B-A3B")

    def test_old_benches_and_dropped_models(self):
        bench = {"kind": "bench", "profile": "qwen4-lite", "weights": "qwen4"}
        self.assertEqual(names.setup(bench), "qwen4 UD-IQ2_XXS · lite")
        gone = {"kind": "bench", "profile": "aitherzeal-fast", "weights": "aitherzeal"}
        self.assertEqual((names.model_of(gone), names.profile_of(gone)), ("aitherzeal", "fast"))

    def test_cloud_runs(self):
        info = {"model": "anthropic/claude-x", "profile": None, "local": False}
        self.assertEqual((names.model_of(info), names.profile_of(info), names.setup(info)),
                         ("anthropic/claude-x", "", "anthropic/claude-x"))
        self.assertEqual(names.new_form(info), info)

    def test_new_form_keeps_the_rest_and_the_order(self):
        old = {"id": "x", "problem": "p", "profile": "qwen4-fast", "model": "bonsai/bonsai-qwen4-fast",
               "local": True, "context": 49152}
        new = names.new_form(old)
        self.assertEqual(list(new), ["id", "problem", "model", "model_name", "quant", "profile", "local", "context"])
        self.assertEqual((new["model"], new["profile"], new["model_name"]), ("qwen4", "fast", "Qwen4 35B-A3B"))
        self.assertEqual(names.new_form(new), new)          # once is enough

    def test_profile_names(self):
        p = cfg.PROFILES["qwen4-fast"]
        self.assertEqual((p.family, p.short, p.slug, p.tag, p.family_name),
                         ("qwen4", "fast", "qwen4-fast", "qwen4 · fast", "Qwen4 35B-A3B"))
        b = cfg.PROFILES["fast"]
        self.assertEqual((b.family, b.short, b.slug), ("bonsai", "fast", "bonsai-fast"))
        own = cfg.profile_override(cfg.PROFILES, "fast-qwen4", {"model": "qwen4", "cpu_moe": 8})
        self.assertEqual((own.family, own.short, own.slug), ("qwen4", "fast-qwen4", "fast-qwen4"))
        self.assertEqual(names.slug({"kind": "bench", "profile": "norot-qwen4-long", "weights": "qwen4"}),
                         "norot-qwen4-long")


def _migrate_tool():
    path = Path(__file__).resolve().parents[1] / "tools" / "migrate_names.py"
    spec = importlib.util.spec_from_file_location("migrate_names", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class MigrateTests(helpers.IsolatedTest):
    """tools/migrate_names.py on a small evals folder: a Bonsai pass and a Qwen4 pass of a
    suite whose lines follow the model, their runs and benchmarks."""

    def setUp(self):
        super().setUp()
        self.ev = self.tmp / "evals"
        (self.ev / "suites").mkdir(parents=True)
        (self.ev / "suites" / "s.txt").write_text("bench -p lite --sizes 4000\nhello --mode single -p fast --harness pi\n")
        self.pass_b, self.pass_q = "2026-12-17-0100-m1pro-16g", "2026-12-17-0200-m1pro-16g-qwen4"
        for pid, model in ((self.pass_b, "bonsai"), (self.pass_q, "qwen4")):
            self._json(self.ev / "passes" / "s" / f"{pid}.json",
                       {"id": pid, "suite": "s", "status": "complete", "entries": 2, "model": model})
        (self.ev / "passes" / "s" / self.pass_b).mkdir()
        self.run_b = f"{self.pass_b[:15]}-m1pro-16g-hello-single-pi-fast"
        (self.ev / "passes" / "s" / self.pass_b / "report.md").write_text(
            f"# s, pass `{self.pass_b}`\n\n| 1 | `{self.run_b}` |\n")
        for rid, profile, pid in ((self.run_b, "fast", self.pass_b),
                                  ("2026-12-17-0200-m1pro-16g-hello-single-pi-qwen4-fast", "qwen4-fast", self.pass_q)):
            rdir = self.ev / "runs" / rid
            self._json(rdir / "run.json", {"id": rid, "problem": "hello", "mode": "single", "harness": "pi",
                                           "profile": profile, "model": f"bonsai/bonsai-{profile}", "local": True,
                                           "context": 49152, "kv": "f16", "status": "complete",
                                           "suite": "s", "suite_run": pid, "machine": "Apple M1 Pro · 16 GB",
                                           "llama_server": "prismml 12368 (cefef7c9d)"})
            (rdir / "report.md").write_text(f"# {rid}\n\n- problem: `hello` (single-session), model "
                                            f"`bonsai/bonsai-{profile}` (48K, f16 KV, variant high)\n- harness: pi\n")
        self._json(self.ev / "benches" / "s" / "2026-12-17-0100-m1pro-16g-lite.json",
                   {"kind": "bench", "suite": "s", "suite_run": self.pass_b, "profile": "lite", "weights": "bonsai-ptq1"})

    def _json(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2) + "\n")

    def _run(self, *args):
        with redirect_stdout(StringIO()) as out:
            _migrate_tool().main(["--evals", str(self.ev), *args])
        return out.getvalue()

    def test_dry_run_writes_nothing(self):
        out = self._run()
        self.assertIn("nothing written", out)
        self.assertTrue((self.ev / "runs" / self.run_b).is_dir())

    def test_apply_renames_and_fixes_every_reference(self):
        self._run("--apply")
        pass_b = self.pass_b + "-bonsai"
        p = json.loads((self.ev / "passes" / "s" / f"{pass_b}.json").read_text())
        self.assertEqual((p["id"], p["model"]), (pass_b, "bonsai"))
        self.assertTrue((self.ev / "passes" / "s" / f"{self.pass_q}.json").exists())     # had its model
        run_b = self.run_b.replace("-pi-fast", "-pi-bonsai-fast")
        info = json.loads((self.ev / "runs" / run_b / "run.json").read_text())
        self.assertEqual((info["id"], info["model"], info["model_name"], info["quant"], info["profile"],
                          info["suite_run"]), (run_b, "bonsai", "Ternary Bonsai 2.5 27B", "PTQ1_0", "fast", pass_b))
        self.assertIn("Apple M1 Pro · 16 GB", (self.ev / "runs" / run_b / "run.json").read_text())
        report = (self.ev / "runs" / run_b / "report.md").read_text()
        self.assertTrue(report.startswith(f"# {run_b}\n"))
        self.assertIn("- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)", report)
        q = json.loads((self.ev / "runs" / "2026-12-17-0200-m1pro-16g-hello-single-pi-qwen4-fast" / "run.json").read_text())
        self.assertEqual((q["model"], q["quant"], q["profile"]), ("qwen4", "UD-IQ2_XXS", "fast"))           # same id, new fields
        bench = json.loads((self.ev / "benches" / "s" / "2026-12-17-0100-m1pro-16g-bonsai-lite.json").read_text())
        self.assertEqual((bench["model"], bench["quant"], bench["profile"], bench["suite_run"]),
                         ("bonsai", "PTQ1_0", "lite", pass_b))
        text = (self.ev / "passes" / "s" / pass_b / "report.md").read_text()
        self.assertIn(f"pass `{pass_b}`", text)
        self.assertIn(f"`{run_b}`", text)
        self.assertIn("nothing written", self._run())       # twice: nothing left to do
        self.assertIn("0 renames, 0 records", self._run())


if __name__ == "__main__":
    unittest.main()

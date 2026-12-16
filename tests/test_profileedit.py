import io
import json
import unittest
from dataclasses import replace
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from helpers import IsolatedTest

from bonsai import config as cfg
from bonsai import profileedit as pe
from bonsai.cli import main


def answers(*lines):
    """An `ask` that gives these answers in turn, then Enter for every other question."""
    it = iter(lines)
    return lambda prompt: next(it, "")


# The 48K f16 profile these checks were written for, whatever the built-in fast is now.
FAST48 = replace(cfg.PROFILES["fast"], context=49152, ubatch=0)


class ParseTests(unittest.TestCase):
    def test_tokens(self):
        self.assertEqual(pe.parse_tokens("48K"), 49152)
        self.assertEqual(pe.parse_tokens(" 48 k "), 49152)
        self.assertEqual(pe.parse_tokens("1.5K"), 1536)
        self.assertEqual(pe.parse_tokens("49152"), 49152)
        self.assertEqual(pe.tokens_text(49152), "48K")
        self.assertEqual(pe.tokens_text(1500), "1500")
        for bad in ("", "lots", "48M", "-1", "1.3"):
            with self.assertRaises(pe.Invalid, msg=bad):
                pe.parse_tokens(bad)

    def test_each_value_is_checked(self):
        p = FAST48
        with self.assertRaises(pe.Invalid):
            pe._context("40000", p)          # not a multiple of 1K
        with self.assertRaises(pe.Invalid):
            pe._context("4K", p)
        with self.assertRaises(pe.Invalid):
            pe._kv("q3", p)
        self.assertEqual(pe._kv("Q8_0", p), "q8_0")
        with self.assertRaises(pe.Invalid):
            pe._output("32K", p)             # more than half of 48K
        with self.assertRaises(pe.Invalid):
            pe._budget("8K", p)              # not less than the output limit
        self.assertEqual(pe._budget("0", p), 0)
        self.assertEqual(pe._wired("12.5 GB", p), 12.5)
        with self.assertRaises(pe.Invalid):
            pe._wired("a lot", p)
        self.assertEqual(pe._ubatch("default", p), 0)
        self.assertEqual(pe._ubatch("256", p), 256)
        with self.assertRaises(pe.Invalid):
            pe._ubatch("300", p)
        self.assertTrue(pe._yes_no("y", p))
        with self.assertRaises(pe.Invalid):
            pe._use("", p)

    def test_a_bad_answer_is_asked_again(self):
        prompts = []
        ask = answers("huge", "36K")
        with redirect_stdout(io.StringIO()) as out:
            p = pe.ask_values(FAST48, lambda q: (prompts.append(q), ask(q))[1])
        self.assertEqual(p.context, 36864)
        self.assertIn("[48K]", prompts[0])            # the default in brackets
        self.assertIn("like 48K", out.getvalue())
        self.assertEqual(len(prompts), len([f for f in pe.FIELDS if f.asked(FAST48)]) + 1)

    def test_a_kept_value_must_fit_the_new_window(self):
        # fast's 8K output limit is more than half of a 12K window: Enter is not enough
        with redirect_stdout(io.StringIO()) as out:
            p = pe.ask_values(FAST48, answers("12K", "", "", "4K", "1K"))
        self.assertEqual((p.context, p.output, p.reasoning_budget), (12288, 4096, 1024))
        self.assertIn("needs a new value", out.getvalue())

    def test_warnings(self):
        p = FAST48
        self.assertEqual(pe.check(p), [])
        self.assertTrue(pe.check(cfg.profile_override(cfg.PROFILES, "x", {"context": 16384})))
        self.assertTrue(pe.check(cfg.profile_override(cfg.PROFILES, "x", {"wired_gb": 14.0})))


class CommandTests(IsolatedTest):
    def setUp(self):
        super().setUp()
        for target in ("is_up",):
            patcher = mock.patch(f"bonsai.server.{target}", return_value=False)
            patcher.start()
            self.addCleanup(patcher.stop)

    def config(self):
        path = cfg.Settings.path()
        return json.loads(path.read_text()) if path.exists() else {}

    def run_cli(self, argv, ask=None):
        out = io.StringIO()
        with mock.patch("builtins.input", ask or answers()), redirect_stdout(out), redirect_stderr(out):
            rc = main(argv)
        return rc, out.getvalue()

    def test_add_keeps_every_value_and_other_settings(self):
        path = cfg.Settings.path()
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"port": 2000, "profiles": {"lite": {"temp": 0.7}}}))
        rc, out = self.run_cli(["profile", "add", "fast36", "--from", "fast"],
                               answers("36K", "", "", "", "12.5", "", "", "fast at 36K"))
        self.assertEqual(rc, 0, out)
        raw = self.config()
        self.assertEqual(raw["port"], 2000)
        self.assertEqual(raw["profiles"]["lite"], {"temp": 0.7})
        self.assertEqual(raw["profiles"]["fast36"], {
            "context": 36864, "kv": "f16", "output": 8192, "reasoning_budget": 2048, "wired_gb": 12.5,
            "ubatch": cfg.PROFILES["fast"].ubatch, "experimental": False, "use": "fast at 36K"})
        p = cfg.Settings.load().profile("fast36")
        self.assertEqual((p.context, p.kv, p.wired_gb), (36864, "f16", 12.5))

    def test_add_refuses_an_existing_or_bad_name(self):
        rc, out = self.run_cli(["profile", "add", "fast"])
        self.assertEqual(rc, 2)
        self.assertIn("bonsai profile edit fast", out)
        rc, out = self.run_cli(["profile", "add", "My_Profile"])
        self.assertEqual(rc, 2)
        self.assertEqual(self.config(), {})

    def test_edit_a_builtin_keeps_only_the_changes_and_reset_undoes_them(self):
        rc, out = self.run_cli(["profile", "edit", "lite"], answers("64K"))
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.config()["profiles"], {"lite": {"context": 65536}})
        self.assertEqual(cfg.Settings.load().profile("lite").context, 65536)
        rc, out = self.run_cli(["profile", "edit", "lite"], answers("48K"))   # back to the built-in value
        self.assertNotIn("profiles", self.config())
        self.run_cli(["profile", "edit", "lite"], answers("64K"))
        rc, out = self.run_cli(["profile", "reset", "lite"])
        self.assertEqual(rc, 0)
        self.assertNotIn("profiles", self.config())

    def test_edit_without_changes_writes_nothing(self):
        rc, out = self.run_cli(["profile", "edit", "long"])
        self.assertEqual(rc, 0)
        self.assertIn("nothing changed", out)
        self.assertFalse(cfg.Settings.path().exists())

    def test_builtins_cant_be_removed(self):
        rc, out = self.run_cli(["profile", "remove", "fast"])
        self.assertEqual(rc, 2)
        self.assertIn("built in", out)

    def test_remove_one_of_yours_unless_it_is_a_default(self):
        self.run_cli(["profile", "add", "mine"])
        self.assertIn("mine", self.config()["profiles"])
        raw = self.config()
        raw["task_profile"] = "mine"
        cfg.Settings.path().write_text(json.dumps(raw))
        rc, out = self.run_cli(["profile", "remove", "mine"])
        self.assertEqual(rc, 2)
        self.assertIn("task_profile", out)
        raw["task_profile"] = ""
        cfg.Settings.path().write_text(json.dumps(raw))
        rc, out = self.run_cli(["profile", "remove", "mine"])
        self.assertEqual(rc, 0, out)
        self.assertNotIn("profiles", self.config())
        rc, out = self.run_cli(["profile", "remove", "mine"])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()

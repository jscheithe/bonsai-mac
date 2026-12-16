import os
import unittest
from unittest import mock

from helpers import IsolatedTest, flat

from bonsai import install
from bonsai.install import parse_llama_version, source_label
from pathlib import Path


class VersionTests(IsolatedTest):
    def test_release_build(self):
        self.assertEqual(parse_llama_version("version: 12720 (33aeb17)\nbuilt with clang"), (12720, "33aeb17"))

    def test_build_named_after_a_semantic_version(self):
        # Homebrew's llama.cpp 1.1.1: the first number is not the build
        self.assertEqual(parse_llama_version("version: 1.1.1 (build 12977, commit 1579b0254)\n"
                                             "built with AppleClang 21.0.0.21000401 for Darwin arm64"),
                         (12977, "1579b0254"))

    def test_vendor_builds_report_placeholder_numbers(self):
        # some bundled llama-server builds print "version: 1 (…)"
        self.assertEqual(parse_llama_version("version: 1 (33aeb17)"), (None, "33aeb17"))
        self.assertEqual(parse_llama_version("version: 0 (unknown)"), (None, ""))

    def test_unparsable(self):
        self.assertEqual(parse_llama_version("llama-server: unknown flag"), (None, ""))

    def test_source_label(self):
        self.assertEqual(source_label(Path("/opt/homebrew/bin/llama-server")), "Homebrew")


class ModelDirHintTests(IsolatedTest):
    def test_names_other_apps_folders_that_exist(self):
        from bonsai import install
        (self.home / ".lmstudio/models").mkdir(parents=True)
        _, out = self.capture(install.model_dir_hint, self.home / "m")
        out = flat(out)
        self.assertIn("bonsai setup --model-dir", out)
        self.assertIn("LM Studio keeps its models in ~/.lmstudio/models", out)
        self.assertNotIn("Hugging Face", out)


class PiInstallTests(IsolatedTest):
    def test_old_node_without_homebrew_only_says_what_to_do(self):
        with mock.patch.object(install.harnesses, "node_version", return_value=(20, 1)), \
                mock.patch.object(install.shutil, "which", return_value=None), \
                mock.patch.object(install, "run_logged") as run:
            ok, out = self.capture(install.install_pi, True)
        self.assertFalse(ok)
        run.assert_not_called()
        self.assertIn("Node.js 22.19", out)

    def test_pi_is_installed_with_npm_without_install_scripts(self):
        with mock.patch.object(install.harnesses, "node_version", return_value=(24, 1)), \
                mock.patch.object(install, "run_logged", return_value=True) as run, \
                mock.patch.object(install.harnesses.Pi, "installed", return_value=True):
            ok, out = self.capture(install.install_pi, True)
        self.assertTrue(ok)
        argv = run.call_args.args[0]
        self.assertEqual(argv[:3], ["npm", "install", "-g"])
        self.assertIn("--ignore-scripts", argv)
        self.assertEqual(argv[-1], "@earendil-works/pi-coding-agent")


class HarnessChoiceTests(IsolatedTest):
    def setUp(self):
        super().setUp()
        os.environ.pop("BONSAI_HARNESS", None)
        from bonsai.config import Settings
        self.settings = Settings.load()

    def installed(self, *names):
        self.present = set(names)
        return (mock.patch.object(install.harnesses.Pi, "executable",
                                  lambda h: Path("/bin/pi") if "pi" in self.present else None),
                mock.patch.object(install.harnesses.Kilo, "executable",
                                  lambda h: Path("/bin/kilo") if "kilo" in self.present else None),
                mock.patch.object(install.harnesses.Harness, "version", lambda h: "1.0"))

    def test_pi_is_recommended_even_when_only_kilo_is_installed(self):
        a, b, c = self.installed("kilo")
        with a, b, c, mock.patch.object(install, "install_harness",
                                        side_effect=lambda h, y: self.present.add(h.name) or True) as inst:
            rc, out = self.capture(install.choose_harness, self.settings, True)
        self.assertEqual(rc, 0)
        self.assertEqual(inst.call_args.args[0].name, "pi")
        self.assertEqual(self.settings.harness, "pi")
        self.assertIn("(recommended)", out)
        self.assertIn("bonsai steer", out)
        self.assertIn("watch --tui", out)              # Kilo's strengths are named too

    def test_a_saved_choice_that_still_holds_is_not_asked_again(self):
        self.settings.harness = "kilo"
        a, b, c = self.installed("kilo", "pi")
        with a, b, c, mock.patch.object(install.ui, "choose") as ask:
            rc, out = self.capture(install.choose_harness, self.settings, False)
        ask.assert_not_called()
        self.assertEqual(self.settings.harness, "kilo")
        self.assertIn("also installed: --harness pi", out)

    def test_if_the_choice_cannot_be_installed_the_other_one_runs(self):
        a, b, c = self.installed("kilo")
        with a, b, c, mock.patch.object(install, "install_harness", return_value=False):
            rc, out = self.capture(install.choose_harness, self.settings, True)
        self.assertEqual(rc, 0)
        self.assertEqual(self.settings.harness, "auto")
        self.assertIn("bonsai uses Kilo until it is", out)

    def test_none_at_all_is_a_problem(self):
        a, b, c = self.installed()
        with a, b, c, mock.patch.object(install, "install_harness", return_value=False):
            rc, out = self.capture(install.choose_harness, self.settings, True, "kilo")
        self.assertEqual(rc, 1)
        self.assertIn("no agent harness", out)


if __name__ == "__main__":
    unittest.main()


class UninstallTests(IsolatedTest):
    def setUp(self):
        super().setUp()
        import json as _json
        from bonsai import config as cfg, kilo
        from bonsai.config import Settings
        os.environ["BONSAI_PORT"] = "1"  # nothing listens there
        # A real Kilo on PATH would be restarted against the test home, and rewrites kilo.jsonc
        hide = mock.patch.object(cfg, "find_kilo", return_value=None)
        hide.start()
        self.addCleanup(hide.stop)
        self.cfg, self.kilo, self.json = cfg, kilo, _json
        s = Settings.load()
        s.save()
        kilo.write_provider(s)
        kilo.install_agent_files(s)
        cfgjson = kilo.config_file()
        data = _json.loads(cfgjson.read_text())
        data["sandbox"] = {"enabled": True}          # the user's other settings stay
        cfgjson.write_text(_json.dumps(data))
        (cfg.kilo_config_dir() / "kilo.jsonc").write_text("// mine\n{}\n")
        (cfg.state_dir() / "bench").mkdir(parents=True)
        self.model = cfg.model_path()
        self.model.parent.mkdir(parents=True)
        self.model.write_bytes(b"x" * 100)

    def tearDown(self):
        os.environ.pop("BONSAI_PORT", None)
        super().tearDown()

    def test_removes_bonsai_and_keeps_everything_else(self):
        from bonsai.install import uninstall
        rc, out = self.capture(uninstall, assume_yes=True, keep_model=True)
        self.assertEqual(rc, 0, out)
        self.assertFalse(self.cfg.config_dir().exists())
        self.assertFalse(self.cfg.state_dir().exists())
        self.assertFalse((self.cfg.kilo_config_dir() / "agent/bonsai-task.md").exists())
        data = self.json.loads(self.kilo.config_file().read_text())
        self.assertNotIn("provider", data)
        self.assertEqual(data["sandbox"], {"enabled": True})
        self.assertEqual((self.cfg.kilo_config_dir() / "kilo.jsonc").read_text(), "// mine\n{}\n")
        self.assertTrue(self.model.exists())                      # --keep-model
        self.assertIn("uv tool uninstall bonsai-mac", out)
        rc, out = self.capture(uninstall, assume_yes=True)
        self.assertFalse(self.model.exists())                     # second run removes the model
        rc, out = self.capture(uninstall, assume_yes=True)
        self.assertIn("nothing of bonsai is left", out)

    def test_nothing_happens_without_confirmation(self):
        from bonsai.install import uninstall
        rc, out = self.capture(uninstall)  # stdin is not a TTY: the answer defaults to no
        self.assertEqual(rc, 1)
        self.assertTrue(self.cfg.config_dir().exists())
        self.assertTrue(self.model.exists())

    def test_keeps_a_model_dir_of_the_users_own(self):
        from bonsai.install import uninstall
        mine = self.tmp / "my-models"
        mine.mkdir()
        (mine / "m.gguf").write_bytes(b"x")
        os.environ["BONSAI_MODEL_DIR"] = str(mine)
        try:
            rc, out = self.capture(uninstall, assume_yes=True)
        finally:
            del os.environ["BONSAI_MODEL_DIR"]
        self.assertEqual(rc, 0, out)
        self.assertTrue((mine / "m.gguf").exists())
        self.assertIn("(your model_dir) were left alone", flat(out))

    def test_never_deletes_home_or_foreign_folders(self):
        from bonsai.install import safe_to_delete
        from pathlib import Path
        self.assertFalse(safe_to_delete(self.home))
        self.assertFalse(safe_to_delete(self.home.parent))
        self.assertFalse(safe_to_delete(Path("/")))
        self.assertFalse(safe_to_delete(self.home / ".config"))
        self.assertTrue(safe_to_delete(self.home / ".config" / "bonsai"))
        self.assertTrue(safe_to_delete(self.home / ".local/state/bonsai/logs"))
        os.environ["BONSAI_CONFIG_DIR"] = str(self.home)
        try:
            from bonsai.install import uninstall
            rc, out = self.capture(uninstall, assume_yes=True, keep_model=True)
        finally:
            del os.environ["BONSAI_CONFIG_DIR"]
        self.assertTrue(self.home.exists())
        self.assertIn("doesn't look like a bonsai folder", flat(out))


class PinnedModelTests(IsolatedTest):
    """The model must be the pinned build: downloads and files found elsewhere are hashed."""

    def setUp(self):
        super().setUp()
        import hashlib
        from bonsai import config as cfg
        self.payload = b"gguf" * 1000
        self.sha = hashlib.sha256(self.payload).hexdigest()
        self.src = self.tmp / "remote.gguf"
        self.src.write_bytes(self.payload)
        self.model = cfg.Model(cfg.DEFAULT_MODEL, "m.gguf", self.sha, len(self.payload), "Q2_0")
        p = mock.patch.dict(cfg.MODELS, {cfg.DEFAULT_MODEL: self.model})
        p.start()
        self.addCleanup(p.stop)

    def test_download_must_match_the_pin(self):
        import shutil as sh
        if not sh.which("curl"):
            self.skipTest("needs curl")
        dest = self.tmp / "models" / "m.gguf"
        ok, out = self.capture(install.download, self.src.as_uri(), dest, self.sha, len(self.payload))
        self.assertTrue(ok, out)
        self.assertEqual(dest.read_bytes(), self.payload)
        self.assertIn("matches the pinned build", out)
        self.assertIs(install.verify_model(dest), True)       # remembered, no rehash needed

        other = self.tmp / "models" / "other.gguf"
        ok, out = self.capture(install.download, self.src.as_uri(), other, "0" * 64, len(self.payload))
        self.assertFalse(ok)
        self.assertIn("checksum mismatch", out)
        self.assertFalse(other.exists())
        self.assertFalse(other.with_name(other.name + ".part").exists())

    def test_server_announcing_another_file_is_refused(self):
        with mock.patch.object(install, "remote_info", return_value=(len(self.payload), "f" * 64)), \
                mock.patch.object(install.subprocess, "Popen") as popen:
            ok, out = self.capture(install.download, "https://example.invalid/m.gguf", self.tmp / "m.gguf",
                                   self.sha, len(self.payload))
        self.assertFalse(ok)
        self.assertIn("serves a different file", out)
        popen.assert_not_called()

    def test_found_model_is_checked_once(self):
        good = self.tmp / "good.gguf"
        good.write_bytes(self.payload)
        bad = self.tmp / "bad.gguf"
        bad.write_bytes(b"x" * len(self.payload))
        self.assertIs(self.capture(install.verify_model, good)[0], True)
        with mock.patch.object(install, "sha256_file", side_effect=AssertionError("rehashed")):
            self.assertIs(install.verify_model(good), True)
        self.assertIs(self.capture(install.verify_model, bad)[0], False)
        good.write_bytes(self.payload[:-1] + b"!")              # changed after the check
        self.assertIs(self.capture(install.verify_model, good)[0], False)

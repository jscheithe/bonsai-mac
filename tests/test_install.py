import os
import unittest

from helpers import IsolatedTest

from bonsai.install import parse_llama_version, source_label
from pathlib import Path


class VersionTests(IsolatedTest):
    def test_release_build(self):
        self.assertEqual(parse_llama_version("version: 12720 (33aeb17)\nbuilt with clang"), (12720, "33aeb17"))

    def test_vendor_builds_report_placeholder_numbers(self):
        # LM Studio's bundled llama-server prints "version: 1 (…)"
        self.assertEqual(parse_llama_version("version: 1 (33aeb17)"), (None, "33aeb17"))
        self.assertEqual(parse_llama_version("version: 0 (unknown)"), (None, ""))

    def test_unparsable(self):
        self.assertEqual(parse_llama_version("llama-server: unknown flag"), (None, ""))

    def test_source_label(self):
        self.assertEqual(source_label(Path("/opt/homebrew/bin/llama-server")), "Homebrew")
        self.assertEqual(source_label(Path("/Users/x/.lmstudio/extensions/backends/a/llama-server")), "LM Studio")


if __name__ == "__main__":
    unittest.main()


class UninstallTests(IsolatedTest):
    def setUp(self):
        super().setUp()
        import json as _json
        from bonsai import config as cfg, kilo
        from bonsai.config import Settings
        os.environ["BONSAI_PORT"] = "1"  # nothing listens there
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
        self.model = cfg.default_model_path()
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
        self.assertIn("doesn't look like a bonsai folder", out)

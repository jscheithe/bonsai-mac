import json
import unittest

from helpers import IsolatedTest

from bonsai import kilo
from bonsai import config as cfg
from bonsai.config import Settings, kilo_config_dir


class KiloConfigTests(IsolatedTest):
    def test_provider_is_added_and_idempotent(self):
        s = Settings.load()
        path, changed = kilo.write_provider(s)
        self.assertTrue(changed)
        data = json.loads(path.read_text())
        models = data["provider"]["bonsai"]["models"]
        self.assertEqual(set(models), {p.model_id for p in s.model_profiles()})   # Qwen4's isn't downloaded
        self.assertEqual(models["bonsai-long"]["limit"], {"context": cfg.PROFILES["long"].context, "output": 8192})
        self.assertEqual(data["provider"]["bonsai"]["options"]["baseURL"], "http://127.0.0.1:1235/v1")
        from bonsai import server
        self.assertEqual(data["provider"]["bonsai"]["options"]["apiKey"], server.api_key())
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)        # it holds the server's key
        _, changed = kilo.write_provider(s)
        self.assertFalse(changed)
        self.assertTrue(kilo.provider_installed())

    def test_existing_config_json_is_preserved(self):
        path = kilo.config_file()
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"model": "anthropic/x", "provider": {"other": {"name": "o"}}}))
        kilo.write_provider(Settings.load())
        data = json.loads(path.read_text())
        self.assertEqual(data["model"], "anthropic/x")
        self.assertIn("other", data["provider"])
        self.assertIn("bonsai", data["provider"])

    def test_users_kilo_jsonc_is_never_touched(self):
        user = kilo_config_dir() / "kilo.jsonc"
        user.parent.mkdir(parents=True)
        user.write_text("// mine\n{}\n")
        kilo.write_provider(Settings.load())
        self.assertEqual(user.read_text(), "// mine\n{}\n")

    def test_invalid_config_json_is_an_error(self):
        path = kilo.config_file()
        path.parent.mkdir(parents=True)
        path.write_text("{ // comments are not JSON")
        with self.assertRaises(kilo.KiloError):
            kilo.write_provider(Settings.load())

    def test_agent_files_are_templated(self):
        results = kilo.install_agent_files(Settings.load())
        self.assertTrue(all(changed for _, changed in results))
        agent = (kilo_config_dir() / "agent/bonsai-task.md").read_text()
        # No model in the agent: one there made Kilo alternate between it and --model, and
        # llama-swap reloaded the model and processed the prompt again at every switch.
        self.assertNotIn("model:", agent.split("\n---", 1)[0])
        command = (kilo_config_dir() / "command/bonsai-next.md").read_text()
        self.assertIn("model: bonsai/bonsai-long", command)
        self.assertIn("estimate_pct` at most 10", agent)
        self.assertNotIn("{{", agent)
        self.assertTrue(kilo.agent_installed())
        self.assertFalse(any(changed for _, changed in kilo.install_agent_files(Settings.load())))


if __name__ == "__main__":
    unittest.main()

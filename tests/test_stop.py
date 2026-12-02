import os
import unittest
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401  (puts src/ on the path)

from bonsai import server
from bonsai.config import Settings


class StopTests(unittest.TestCase):
    def test_stop_signals_only_llama_processes(self):
        names = {101: "llama-swap", 102: "/opt/homebrew/bin/llama-server", 103: "node", 104: "postgres"}
        killed = []
        with mock.patch.object(server, "is_up", return_value=False), \
                mock.patch.object(server, "listening_pids",
                                  side_effect=lambda r: [101, 103] if r == "1235" else [102, 104]), \
                mock.patch.object(server, "_read_pidinfo", return_value={"pid": 105}), \
                mock.patch.object(server, "_alive", side_effect=lambda p: p == 105 and not killed), \
                mock.patch.object(server, "process_name",
                                  side_effect=lambda p: os.path.basename(names.get(p, "bash"))), \
                mock.patch.object(server.os, "kill", side_effect=lambda p, sig: killed.append(p)), \
                mock.patch.object(server, "pid_file", return_value=Path("/nonexistent/server.json")):
            self.assertTrue(server.stop(Settings(), timeout=0))
        self.assertEqual(sorted(set(killed)), [101, 102])   # not node, postgres or the stale pid 105

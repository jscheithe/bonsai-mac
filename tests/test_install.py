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

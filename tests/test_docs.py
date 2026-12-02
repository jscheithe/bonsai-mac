import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DocsTests(unittest.TestCase):
    def test_docs_are_up_to_date(self):
        """docs/html must be what tools/gendocs.py makes from the current code and docs/src.

        Fails on a [[reference]] to something that no longer exists, a link to a missing
        page, or a code change without `python3 tools/gendocs.py` afterwards."""
        res = subprocess.run([sys.executable, str(ROOT / "tools" / "gendocs.py"), "--check"],
                             capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_search_index_covers_pages_and_code(self):
        import json
        text = (ROOT / "docs" / "html" / "search-index.js").read_text()
        index = json.loads(text[text.index("=") + 1:].strip().rstrip(";"))
        urls = {e[2] for e in index}
        self.assertIn("api-task.html#run_task", urls)                  # functions
        self.assertIn("api-config.html#MODEL_SHA256", urls)            # constants
        self.assertIn("security.html#guards", urls)                    # learning-page sections
        leftovers = [e[2] for e in index if len(e) != 5 or not e[0]
                     or any(tag in e[3] for tag in ('class="', "<div", "<span", "<code>"))]
        self.assertEqual(leftovers, [])                                  # plain text, no HTML
        js = (ROOT / "docs" / "html" / "search.js").read_text()
        self.assertIn('t.replace(/[.*+?^${}()|[\\]\\\\]/g, "\\\\$&")', js)   # regex escaping survived

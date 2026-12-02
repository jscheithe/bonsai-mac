"""tools/termshot.py: colored terminal output → SVG screenshot."""
import importlib.util
from pathlib import Path

from helpers import IsolatedTest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TermshotTests(IsolatedTest):
    def setUp(self):
        super().setUp()
        self.ts = load("termshot")

    def test_parse_colours_and_bold(self):
        runs = self.ts.parse_line("a\x1b[38;5;114;1mOK\x1b[0m b\x1b[K")
        self.assertEqual(runs, [("a", None, False), ("OK", "#87d787", True), (" b", None, False)])

    def test_static_svg_draws_blocks_as_rects(self):
        svg = self.ts.static_svg(["\x1b[38;5;114m▄█▀\x1b[0m x < y", ""], "title", 40)
        self.assertEqual(svg.count("<rect x="), 3)       # three block cells, plus the background rect
        self.assertIn("x &lt; y", svg)
        self.assertIn(">title</text>", svg)

    def test_animation_types_the_command_then_shows_lines(self):
        svg = self.ts.animated_svg(["one", "two", ""], "", 40, typed="bonsai", delay=0.5, hold=2)
        self.assertIn("@keyframes typing", svg)
        self.assertIn("steps(6,end)", svg)                      # one step per character
        self.assertEqual(svg.count('class="l"'), 2)             # the output lines fade in
        self.assertIn("animation-duration:4.02s", svg)          # 0.42 typing + 0.6 + 2 × 0.5 + 2 hold

    def test_example_task_renders(self):
        import subprocess
        import sys
        out = subprocess.run([sys.executable, str(ROOT / "tools" / "example_task.py")], capture_output=True,
                             text=True, env={"NO_COLOR": "1", "COLUMNS": "100", "PATH": "/usr/bin:/bin"})
        self.assertEqual(out.returncode, 0, out.stderr)
        out = out.stdout
        self.assertIn("#03  T2", out)
        self.assertIn("✓ T2 done", out)
        self.assertIn("… 3 more lines", out)

    def test_command_capture(self):
        out = self.tmp / "o.svg"
        self.ts.main([str(out), "--", "printf", "\\033[38;5;167mred\\033[0m\\n"])
        self.assertIn('fill="#d75f5f">red</text>', out.read_text())

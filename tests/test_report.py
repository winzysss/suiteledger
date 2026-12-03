import re
import subprocess
import sys
import unittest
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from suiteledger.model import Case, compare
from suiteledger.report import Comparison, render_html

ROOT = Path(__file__).resolve().parents[1]


class ReportTests(unittest.TestCase):
    def test_html_escapes_junit_content_and_signs_only_the_static_script(self):
        name = '</td><img src=x onerror="alert(1)">'
        changed = Case("suite", (), name)
        still_ran = Case("suite", (), "a control")
        baseline = {"linux": {changed: False}, "windows": {changed: False, still_ran: False}}
        current = {"linux": {changed: False}, "windows": {still_ran: False}}
        report = render_html(Comparison(baseline, current, compare(baseline, current), set()))
        self.assertIn("1 blocking change", report)
        self.assertIn('data-environment="windows"', report)
        self.assertIn("&lt;img src=x onerror=&quot;alert(1)&quot;&gt;", report)
        self.assertNotIn("<img", report)
        self.assertIn("<td><code>linux</code></td>", report)
        script = re.search(r"<script>(.*?)</script>", report, re.DOTALL).group(1)
        digest = b64encode(sha256(script.encode("ascii")).digest()).decode("ascii")
        self.assertIn(f"script-src 'sha256-{digest}'", report)
        self.assertNotIn(name, script)

    def test_html_file_is_written_on_test_scope_drift(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "report.html"
            result = self.check(path)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertIn("test_lock_release", path.read_text(encoding="utf-8"))

    def test_output_cannot_overwrite_baseline(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "baseline.json"
            data = (ROOT / "examples/expected.json").read_bytes()
            path.write_bytes(data)
            result = self.check(path, baseline=path)
            self.assertEqual(result.returncode, 2)
            self.assertIn("overwrite an input file", result.stderr)
            self.assertEqual(path.read_bytes(), data)

    def check(self, output: Path, baseline: Path = ROOT / "examples/expected.json"):
        return subprocess.run(
            [sys.executable, "-m", "suiteledger", "check",
             "--config", str(ROOT / "examples/current/suiteledger.toml"),
             "--baseline", str(baseline), "--format", "html", "--out", str(output)],
            capture_output=True, text=True, check=False,
        )

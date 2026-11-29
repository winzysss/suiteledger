import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


class GitHubTests(unittest.TestCase):
    def run_action(self, example: str, report_root: Path):
        with TemporaryDirectory() as directory:
            summary = Path(directory) / "summary"
            output = Path(directory) / "output"
            result = subprocess.run(
                [sys.executable, "-m", "suiteledger.github"],
                env={
                    **os.environ,
                    "SUITELEDGER_CONFIG": str(ROOT / "examples" / example / "suiteledger.toml"),
                    "SUITELEDGER_BASELINE": str(ROOT / "examples" / "expected.json"),
                    "SUITELEDGER_REPORT_ROOT": str(report_root),
                    "GITHUB_STEP_SUMMARY": str(summary),
                    "GITHUB_OUTPUT": str(output),
                },
                capture_output=True,
                text=True,
                check=False,
            )
            return result, summary.read_text(encoding="utf-8"), output.read_text(encoding="utf-8")

    def test_action_reports_clean_and_filtered_runs(self):
        for example, code, detail in (
            ("baseline", 0, "0 blocking changes"),
            ("current", 1, "test_lock_release"),
        ):
            with self.subTest(example=example):
                result, summary, output = self.run_action(example, ROOT / "examples" / example)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertIn(detail, summary)
                self.assertEqual(output, f"exit-code={code}\n")

    def test_action_preserves_input_error(self):
        result, summary, output = self.run_action("current", ROOT)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("no XML report files matched", summary)
        self.assertIn("linux/one", summary)
        self.assertIn("windows/one", summary)
        self.assertEqual(output, "exit-code=2\n")

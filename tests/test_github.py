import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from suiteledger.cli import render
from suiteledger.model import Case, Change

ROOT = Path(__file__).resolve().parents[1]


class GitHubTests(unittest.TestCase):
    def test_markdown_summary_limit_preserves_counts_and_full_cli_report(self):
        changes = [
            Change("missing", "linux", Case("storage", (), f"réad_{i}"), ())
            for i in range(12)
        ]
        full = render(changes, "markdown")
        size = len(full.encode("utf-8"))
        self.assertEqual(render(changes, "markdown", markdown_byte_limit=size), full)
        summary = render(changes, "markdown", markdown_byte_limit=size - 1)
        self.assertIn("12 blocking changes, 12 total changes", summary)
        self.assertIn("Details exceeded", summary)
        self.assertNotIn("| Change |", summary)

    def run_action(self, example: str, report_root: Path, **action_env):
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
                    **action_env,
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

    def test_report_only_writes_html_and_preserves_finding_output(self):
        with TemporaryDirectory() as directory:
            html = Path(directory) / "report.html"
            result, summary, output = self.run_action(
                "current", ROOT / "examples/current",
                SUITELEDGER_REPORT_ONLY="true", SUITELEDGER_HTML_REPORT=str(html),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Report-only mode", summary)
            self.assertIn("::warning", result.stdout)
            self.assertEqual(output, "exit-code=1\n")
            self.assertIn("test_lock_release", html.read_text(encoding="utf-8"))

    def test_report_only_preserves_input_error(self):
        result, summary, output = self.run_action(
            "current", ROOT, SUITELEDGER_REPORT_ONLY="true"
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("Unable to compare reports", summary)
        self.assertEqual(output, "exit-code=2\n")

    def test_action_preserves_input_error(self):
        result, summary, output = self.run_action("current", ROOT)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("no XML report files matched", summary)
        self.assertIn("linux/one", summary)
        self.assertIn("windows/one", summary)
        self.assertEqual(output, "exit-code=2\n")

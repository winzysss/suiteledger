import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from suiteledger.inputs import read_inventory, read_snapshot
from suiteledger.model import Case


class InitTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.reports = self.folder / "junit"
        self.reports.mkdir()
        self.output = self.folder / ".suiteledger"

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "suiteledger", *map(str, args)],
            cwd=self.folder,
            capture_output=True,
            text=True,
            check=False,
        )

    def report(self, artifact, *names):
        folder = self.reports / artifact
        folder.mkdir(exist_ok=True)
        rows = "".join(f'<testcase classname="tests" name="{name}"/>' for name in names)
        (folder / "junit.xml").write_text(f"<testsuite>{rows}</testsuite>", encoding="utf-8")

    def init(self):
        return self.run_cli("init", "--report-root", self.reports, "--out-dir", self.output)

    def test_generated_files_work_with_the_existing_comparison(self):
        self.report("junit-linux-py312-1", "one")
        self.report("junit-linux-py312-2", "two")
        self.report("junit-windows-1", "one", "two")
        result = self.init()
        self.assertEqual(result.returncode, 0, result.stderr)
        config = self.output / "suiteledger.toml"
        baseline = self.output / "suite-baseline.json"
        inventory, _ = read_inventory(config, self.reports)
        self.assertEqual(read_snapshot(baseline), inventory)
        self.assertEqual(set(inventory), {"linux-py312", "windows"})
        self.assertIn(Case("tests", (), "two"), inventory["linux-py312"])

        self.report("junit-windows-1", "one")
        result = self.run_cli(
            "check", "--config", config, "--baseline", baseline,
            "--report-root", self.reports, "--format", "json",
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        finding = json.loads(result.stdout)["changes"][0]
        self.assertEqual(finding["environment"], "windows")
        self.assertEqual(finding["executed_elsewhere"], ["linux-py312"])

    def test_incomplete_artifact_does_not_create_a_baseline(self):
        self.report("junit-linux-1", "test")
        self.report("junit-windows-1")
        result = self.init()
        self.assertEqual(result.returncode, 2)
        self.assertIn("windows/1: reports contain no test cases", result.stderr)
        self.assertFalse(self.output.exists())

    def test_existing_setup_is_never_replaced(self):
        self.report("junit-linux-1", "test")
        self.output.mkdir()
        config = self.output / "suiteledger.toml"
        config.write_text("existing", encoding="utf-8")
        result = self.init()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(config.read_text(encoding="utf-8"), "existing")
        self.assertFalse((self.output / "suite-baseline.json").exists())

    def test_invalid_artifact_name_is_reported(self):
        self.report("junit-linux", "test")
        result = self.init()
        self.assertEqual(result.returncode, 2)
        self.assertIn("use junit-ENVIRONMENT-SHARD", result.stderr)
        self.assertFalse(self.output.exists())

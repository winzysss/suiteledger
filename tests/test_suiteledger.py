import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from suiteledger.cli import markdown_code, render
from suiteledger.inputs import read_inventory, read_snapshot, snapshot_json
from suiteledger.junit import read_junit
from suiteledger.model import Case, Change, InputError, compare

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
ALPHA = Case("app", (), "test_alpha")
BETA = Case("app", (), "test_beta")


def xml(*cases: str) -> str:
    return '<testsuite name="suite">' + "".join(cases) + "</testsuite>"


def testcase(name: str, body: str = "") -> str:
    return f'<testcase classname="app" name="{name}">{body}</testcase>'


class TemporaryFiles(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, relative: str, contents: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")
        return path

    def config(self, contents: str) -> Path:
        return self.write("matrix.toml", "schema = 1\n" + contents)


class JUnitTests(TemporaryFiles):
    def test_namespace_nested_suites_and_parameterized_names(self):
        report = self.write("x.xml", """<testsuites xmlns="urn:junit">
          <testsuite name="outer"><testsuite name="inner">
            <testcase name="test_read[東京|a]"/>
            <testcase classname="app" name="test_alpha"><skipped/></testcase>
            <testcase classname="app" name="test_beta"><error>ignored</error></testcase>
          </testsuite></testsuite>
        </testsuites>""")
        self.assertEqual(
            read_junit(report),
            {Case("", ("outer", "inner"), "test_read[東京|a]"): False, ALPHA: True, BETA: False},
        )

    def test_invalid_reports_are_rejected(self):
        inputs = {
            "<other/>": "root element",
            "<testsuite>": "no element found",
            "<testsuites><testcase name='orphan'/></testsuites>": "direct child",
            xml('<testcase classname="app"/>'): "has no name",
            xml(testcase("test_alpha"), testcase("test_alpha")): "duplicate test",
            xml(testcase("test_alpha", "<error/><skipped/>")): "conflicting outcomes",
            "<!DOCTYPE testsuite><testsuite/>": "DOCTYPE",
            '<?xml version="1.0" encoding="no-such-codec"?><testsuite/>': "encoding",
            "<testsuite>" * 129 + "</testsuite>" * 129: "XML nesting",
        }
        for body, expected in inputs.items():
            with self.subTest(expected=expected):
                with self.assertRaisesRegex(InputError, expected):
                    read_junit(self.write("x.xml", body))

    def test_utf16_xml(self):
        report = self.root / "utf16.xml"
        report.write_bytes(xml(testcase("test_alpha")).encode("utf-16"))
        self.assertEqual(read_junit(report), {ALPHA: False})

    def test_google_test_suppression_and_skip_after_failure(self):
        sample = xml(
            '<testcase classname="app" name="test_alpha" status="notrun" result="suppressed"/>',
            '<testcase classname="app" name="test_beta" status="run" result="completed">'
            '<failure/><skipped/></testcase>',
        )
        inventory = read_junit(self.write("gtest.xml", sample))
        self.assertEqual(inventory, {ALPHA: True, BETA: False})
        self.assertEqual(compare({"ci": {ALPHA: False, BETA: False}}, {"ci": inventory}),
                         [Change("newly_skipped", "ci", ALPHA, ())])

    def test_nested_suite_cannot_replace_the_active_testcase(self):
        report = xml(testcase("outer", "<testsuites>" + xml(testcase("inner")) + "</testsuites>"))
        with self.assertRaisesRegex(InputError, "nested suite or case"):
            read_junit(self.write("nested.xml", report))


class InventoryTests(TemporaryFiles):
    def test_overlapping_globs_deduplicate_within_shard(self):
        self.write("logs/shard/junit.xml", xml(testcase("test_alpha")))
        path = self.config(
            '[environments.win.shards]\nshard = ["logs/**/*.xml", "logs/shard/junit.xml"]'
        )
        cases, sources = read_inventory(path)
        self.assertEqual(cases, {"win": {ALPHA: False}})
        self.assertEqual(len(sources), 2)

    def test_missing_shard_is_invalid_even_with_other_reports(self):
        self.write("one.xml", xml(testcase("test_alpha")))
        path = self.config('[environments.win.shards]\none = ["one.xml"]\ntwo = ["two.xml"]')
        with self.assertRaisesRegex(InputError, "win/two: no XML"):
            read_inventory(path)

    def test_reports_all_missing_and_empty_shards_together(self):
        self.write("empty.xml", xml())
        config = self.config(
            '[environments.linux.shards]\none = ["missing.xml"]\n'
            '[environments.win.shards]\none = ["empty.xml"]'
        )
        with self.assertRaises(InputError) as error:
            read_inventory(config)
        self.assertIn("linux/one: no XML report files matched", str(error.exception))
        self.assertIn("win/one: reports contain no test cases", str(error.exception))

    def test_empty_shard_is_invalid(self):
        self.write("one.xml", xml())
        path = self.config('[environments.win.shards]\none = ["one.xml"]')
        with self.assertRaisesRegex(InputError, "no test cases"):
            read_inventory(path)

    def test_duplicate_report_path_across_environments_is_invalid(self):
        self.write("x.xml", xml(testcase("test_alpha")))
        path = self.config(
            '[environments.win.shards]\none = ["x.xml"]\n[environments.linux.shards]\none = ["x.xml"]'
        )
        with self.assertRaisesRegex(InputError, "also assigned to linux/one"):
            read_inventory(path)

    def test_duplicate_test_identity_across_shards_is_invalid(self):
        for shard in ("one", "two"):
            self.write(f"{shard}.xml", xml(testcase("test_alpha")))
        path = self.config('[environments.win.shards]\none = ["one.xml"]\ntwo = ["two.xml"]')
        with self.assertRaisesRegex(InputError, "duplicate test identity"):
            read_inventory(path)

    def test_parent_traversal_and_malformed_configuration_are_rejected(self):
        for config, expected in (
            ('[environments.win.shards]\none = ["../x.xml"]', "relative"),
            ('[environments.win.shards]\none = ["C:/junit/report.xml"]', "relative"),
            ('[environments.win.shards]\none = "x.xml"', "nonempty array"),
            ('[environments."win/ci".shards]\none = ["x.xml"]', "invalid name"),
            ('[environments.win]\nunexpected = true', "expected a shards table"),
        ):
            with self.subTest(config=config):
                with self.assertRaisesRegex(InputError, expected):
                    read_inventory(self.config(config))

    def test_snapshot_is_order_independent_and_roundtrips(self):
        first = {"win": {BETA: True, ALPHA: False}, "linux": {BETA: False}}
        second = {"linux": {BETA: False}, "win": {ALPHA: False, BETA: True}}
        contents = snapshot_json(first)
        self.assertEqual(contents, snapshot_json(second))
        self.assertEqual(read_snapshot(self.write("expected.json", contents)), first)

    def test_invalid_snapshot_is_rejected(self):
        for data in (
            '{"schema": true, "environments": {}}',
            '{"schema": 1, "schema": 1, "environments": {}}',
            '{"schema": 1, "environments": {"win": [{"classname":"x","suite":["x"],"name":"y","skipped":false}]}}',
        ):
            with self.subTest(data=data):
                with self.assertRaises(InputError):
                    read_snapshot(self.write("expected.json", data))


class CompareTests(unittest.TestCase):
    def test_findings_show_where_the_test_still_executed(self):
        before = {"win": {ALPHA: False, BETA: False}, "linux": {ALPHA: False, BETA: False}}
        after = {"win": {BETA: True}, "linux": {ALPHA: False, BETA: False}}
        self.assertEqual(
            compare(before, after),
            [Change("missing", "win", ALPHA, ("linux",)),
             Change("newly_skipped", "win", BETA, ("linux",))],
        )

    def test_added_and_resumed_tests_are_informational(self):
        changes = compare({"win": {ALPHA: True}}, {"win": {ALPHA: False, BETA: False}})
        self.assertEqual([change.kind for change in changes], ["resumed", "added"])
        self.assertTrue(json.loads(render(changes, "json"))["ok"])

    def test_skipped_elsewhere_is_not_reported_as_executed(self):
        before = {"win": {ALPHA: False}, "linux": {ALPHA: True}}
        after = {"win": {BETA: False}, "linux": {ALPHA: True}}
        self.assertEqual(compare(before, after)[0].executed_elsewhere, ())

    def test_changed_environment_set_needs_review(self):
        with self.assertRaisesRegex(InputError, "environment names changed"):
            compare({"win": {ALPHA: False}}, {"linux": {ALPHA: False}})

    def test_markdown_escapes_table_and_code_span_delimiters(self):
        self.assertEqual(markdown_code(r"test|`"), r"`` test\|` ``")


class CliTests(TemporaryFiles):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-m", "suiteledger", *map(str, args)],
            cwd=self.root,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def test_clean_and_regressing_runs_hit_documented_exit_codes(self):
        baseline = EXAMPLES / "baseline/suiteledger.toml"
        expected = self.root / "expected.json"
        result = self.run_cli("snapshot", "--config", baseline, "--out", expected)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(expected.read_bytes(), (EXAMPLES / "expected.json").read_bytes())
        clean = self.run_cli("check", "--config", baseline, "--baseline", expected)
        self.assertEqual(clean.returncode, 0, clean.stderr)
        drift = self.run_cli(
            "check", "--config", EXAMPLES / "current/suiteledger.toml",
            "--baseline", expected, "--format", "json"
        )
        self.assertEqual(drift.returncode, 1, drift.stderr)
        report = json.loads(drift.stdout)
        self.assertEqual(report["blocking"], 2)
        self.assertEqual({change["environment"] for change in report["changes"]}, {"windows"})
        self.assertEqual(report["changes"][1]["executed_elsewhere"], ["linux"])

    def test_shards_can_be_repartitioned_without_new_baseline(self):
        self.write("combined.xml", xml(testcase("test_alpha"), testcase("test_beta")))
        current = self.config('[environments.linux.shards]\none = ["combined.xml"]')
        expected = self.write(
            "baseline.json", snapshot_json({"linux": {ALPHA: False, BETA: False}})
        )
        result = self.run_cli("check", "--config", current, "--baseline", expected)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0 total changes", result.stdout)

    def test_snapshot_cannot_overwrite_an_input(self):
        report = self.write("one.xml", xml(testcase("test_alpha")))
        config = self.config('[environments.win.shards]\none = ["one.xml"]')
        result = self.run_cli("snapshot", "--config", config, "--out", report)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("overwrite an input", result.stderr)
        self.assertTrue(report.read_text(encoding="utf-8").startswith("<testsuite"))

    def test_incomplete_reports_do_not_replace_an_existing_baseline(self):
        expected = self.write("expected.json", "unchanged")
        config = self.config('[environments.win.shards]\none = ["missing.xml"]')
        result = self.run_cli("snapshot", "--config", config, "--out", expected)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("win/one", result.stderr)
        self.assertEqual(expected.read_text(encoding="utf-8"), "unchanged")


if __name__ == "__main__":
    unittest.main()

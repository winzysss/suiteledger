"""A small, offline example of test scope drift."""

from pathlib import Path
from tempfile import TemporaryDirectory

from .junit import read_junit
from .model import Change, compare


def demo_changes() -> list[Change]:
    writes_file = '<testcase classname="demo.storage" name="test_writes_file"/>'
    empty_file = '<testcase classname="demo.storage" name="test_empty_file"/>'
    with TemporaryDirectory(prefix="suiteledger-demo-") as directory:
        full = Path(directory) / "full.xml"
        filtered = Path(directory) / "filtered.xml"
        full.write_text(f"<testsuite>{writes_file}{empty_file}</testsuite>", encoding="utf-8")
        filtered.write_text(f"<testsuite>{writes_file}</testsuite>", encoding="utf-8")

        expected = read_junit(full)
        windows = read_junit(filtered)
        return compare(
            {"linux": expected, "windows": expected},
            {"linux": expected, "windows": windows},
        )

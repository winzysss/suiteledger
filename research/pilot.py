"""Run predeclared collection changes through actual pytest and the installed CLI."""
import json
import os
import platform
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

SUITE = """import pytest

def test_write():
    assert 1 + 1 == 2

def test_empty():
    assert len('') == 0
"""
SCENARIOS = [
    ("unchanged", SUITE, [], [], False),
    ("filter", SUITE, ["-k", "not test_empty"], ["missing"], True),
    ("skip", SUITE.replace("def test_empty", '@pytest.mark.skip(reason="fixture")\ndef test_empty'),
     [], ["newly_skipped"], True),
    ("unintentional_removal", SUITE.split("def test_empty")[0], [], ["missing"], True),
    ("intentional_retirement", SUITE.split("def test_empty")[0], [], ["missing"], False),
    ("rename", SUITE.replace("test_empty", "test_new_name"), [], ["added", "missing"], False),
    ("assertion_weakened", SUITE.replace("assert len('') == 0", "pass"), [], [], False),
]


def run(folder, args, expected):
    p = subprocess.run([sys.executable, "-m", *args], cwd=folder, capture_output=True,
                       env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    if p.returncode != expected:
        raise RuntimeError(f"{args}: {p.returncode}\n{p.stdout.decode(errors='replace')}\n{p.stderr.decode(errors='replace')}")
    return p.stdout


def pilot():
    rows = []
    with TemporaryDirectory() as folder:
        root = Path(folder)
        config = root / "suiteledger.toml"
        config.write_text('schema=1\n[environments.target.shards]\none=["current.xml"]\n')
        test = root / "test_storage.py"
        test.write_text(SUITE)
        pytest = ["pytest", "-q", "--junitxml=current.xml", "test_storage.py"]
        run(folder, pytest, 0)
        run(folder, ["suiteledger", "snapshot", "--config", str(config), "--out", "expected.json"], 0)
        for label, source, extra, expected, unexpected_loss in SCENARIOS:
            test.write_text(source)
            run(folder, pytest + extra, 0)
            blocks = any(kind in {"missing", "newly_skipped"} for kind in expected)
            report = json.loads(run(folder, ["suiteledger", "check", "--config", str(config),
                                        "--baseline", "expected.json", "--format", "json"], int(blocks)))
            assert sorted(x["kind"] for x in report["changes"]) == expected, label
            rows.append(dict(scenario=label, expected_kinds=expected, unexpected_scope_loss=unexpected_loss,
                             pytest_exit=0, comparison=report))
    return rows


if __name__ == "__main__":
    print(json.dumps(dict(dataset="synthetic", model=None, api_cost_usd=0, model_tokens=0,
                          platform=platform.platform(), python=platform.python_version(),
                          pytest=version("pytest"), results=pilot()), indent=2))

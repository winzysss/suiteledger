"""Benchmark one clean environment with one omitted test. XML generation is outside timing."""
import gc
import json
import platform
import sys
import tracemalloc
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from suiteledger.inputs import read_inventory, read_snapshot, snapshot_json
from suiteledger.model import compare
from suiteledger.report import Comparison, render_html


def measure(n):
    with TemporaryDirectory() as folder:
        root = Path(folder)
        config = root / "matrix.toml"
        config.write_text('schema=1\n[environments.bench.shards]\none=["cases.xml"]\n')
        cases = [f'<testcase classname="bench" name="case_{i}"/>' for i in range(n)]
        xml = root / "cases.xml"
        xml.write_text("<testsuite>" + "".join(cases) + "</testsuite>")
        original, _ = read_inventory(config)
        baseline = root / "baseline.json"
        baseline.write_text(snapshot_json(original), encoding="utf8")
        xml.write_text("<testsuite>" + "".join(cases[:-1]) + "</testsuite>")
        del original, cases
        gc.collect()
        tracemalloc.start()
        start = perf_counter()
        current, sources = read_inventory(config)
        parsed = perf_counter()
        expected = read_snapshot(baseline)
        loaded = perf_counter()
        changes = compare(expected, current)
        compared = perf_counter()
        page = render_html(Comparison(expected, current, changes, sources))
        end = perf_counter()
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        assert len(changes) == 1 and changes[0].kind == "missing"
        return dict(tests=n, xml_seconds=parsed-start, baseline_load_seconds=loaded-parsed,
                    compare_seconds=compared-loaded, html_seconds=end-compared,
                    total_seconds=end-start, peak_python_bytes=peak, html_bytes=len(page.encode()))


if __name__ == "__main__":
    print(json.dumps(dict(platform=platform.platform(), python=sys.version,
                          results=[measure(n) for n in (100, 1000, 10000, 100000)]), indent=2))

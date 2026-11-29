"""Render a comparison in a GitHub Actions job summary."""

import json
import os
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from .cli import main, markdown_code

SUMMARY_LIMIT = 900 * 1024


def run() -> int:
    args = [
        "check",
        "--config", os.environ["SUITELEDGER_CONFIG"],
        "--baseline", os.environ["SUITELEDGER_BASELINE"],
        "--format", "markdown",
    ]
    if report_root := os.environ.get("SUITELEDGER_REPORT_ROOT"):
        args.extend(["--report-root", report_root])

    output, errors = StringIO(), StringIO()
    with redirect_stdout(output), redirect_stderr(errors):
        status = main(args)
    report = output.getvalue()
    if status == 2:
        details = errors.getvalue().strip()[:16000].splitlines()
        items = (
            markdown_code(json.dumps(line.strip(), ensure_ascii=True)[1:-1])
            for line in details
        )
        report = "## SuiteLedger\n\nUnable to compare reports.\n\n"
        report += "".join(f"- {item}\n" for item in items)
    if len(report.encode("utf-8")) > SUMMARY_LIMIT:
        report = (
            "\n".join(report.splitlines()[:3])
            + "\n\nDetails exceeded GitHub's summary size limit. "
            "Run the CLI with `--format json` for the full report.\n"
        )

    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        summary.write(report)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as outputs:
        outputs.write(f"exit-code={status}\n")
    print(f"SuiteLedger exit code {status}. See the job summary for the findings.")
    return status


if __name__ == "__main__":
    raise SystemExit(run())

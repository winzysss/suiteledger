"""Render a comparison in GitHub Actions and optionally save an HTML report."""

import json
import os
from pathlib import Path

from .cli import markdown_code, render, write_output
from .model import BLOCKING, InputError
from .report import load_comparison, render_html

SUMMARY_LIMIT = 900 * 1024


def run() -> int:
    html_path = os.environ.get("SUITELEDGER_HTML_REPORT")
    report_only = os.environ.get("SUITELEDGER_REPORT_ONLY", "false").lower()
    report_root = os.environ.get("SUITELEDGER_REPORT_ROOT")
    try:
        if report_only not in {"true", "false"}:
            raise InputError("report-only must be true or false")
        comparison = load_comparison(
            Path(os.environ["SUITELEDGER_CONFIG"]),
            Path(os.environ["SUITELEDGER_BASELINE"]),
            Path(report_root) if report_root else None,
        )
        if html_path:
            write_output(Path(html_path), render_html(comparison), comparison.sources, "report")
        status = int(any(change.kind in BLOCKING for change in comparison.changes))
        report = render(comparison.changes, "markdown")
    except (InputError, OSError, RuntimeError) as exc:
        status = 2
        items = (
            markdown_code(json.dumps(line.strip(), ensure_ascii=True)[1:-1])
            for line in str(exc)[:16000].splitlines()
        )
        report = "## SuiteLedger\n\nUnable to compare reports.\n\n"
        report += "".join(f"- {item}\n" for item in items)

    if len(report.encode("utf-8")) > SUMMARY_LIMIT:
        report = (
            "\n".join(report.splitlines()[:3])
            + "\n\nDetails exceeded GitHub's summary size limit. "
            "Use the HTML report or run the CLI with --format json for the full report.\n"
        )
    if status == 1 and report_only == "true":
        report += "\nReport-only mode kept this step successful.\n"
        print("::warning title=SuiteLedger::Test scope changed. See the job summary for details.")

    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        summary.write(report)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as outputs:
        outputs.write(f"exit-code={status}\n")
    print(f"SuiteLedger exit code {status}. See the job summary for the findings.")
    return 0 if status == 1 and report_only == "true" else status


if __name__ == "__main__":
    raise SystemExit(run())

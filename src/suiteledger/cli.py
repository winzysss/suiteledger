import argparse
import json
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import __version__
from .demo import demo_changes
from .inputs import SCHEMA, read_inventory, read_snapshot, snapshot_json
from .model import BLOCKING, Case, Change, InputError, compare
from .setup import initialize


def atomic_write(path: Path, contents: str):
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(contents)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def display_case(case: Case) -> str:
    owner = case.classname or " / ".join(case.suite) or "(unnamed suite)"
    return json.dumps(f"{owner}::{case.name}", ensure_ascii=True)[1:-1]


def markdown_code(value: str) -> str:
    longest = max((len(run) for run in re.findall(r"`+", value)), default=0)
    fence = "`" * (longest + 1)
    escaped = value.replace("|", r"\|")
    return f"{fence} {escaped} {fence}"


def render(changes: list[Change], output_format: str) -> str:
    blocked = sum(change.kind in BLOCKING for change in changes)
    if output_format == "json":
        return json.dumps(
            {"schema": SCHEMA, "ok": blocked == 0, "blocking": blocked,
             "changes": [change.fields() for change in changes]},
            indent=2,
        ) + "\n"

    blocking_noun = "change" if blocked == 1 else "changes"
    total_noun = "change" if len(changes) == 1 else "changes"
    summary = f"{blocked} blocking {blocking_noun}, {len(changes)} total {total_noun}"
    if output_format == "markdown":
        lines = ["## SuiteLedger", "", summary]
        if changes:
            lines += ["", "| Change | Environment | Test | Executed elsewhere |",
                      "| --- | --- | --- | --- |"]
        for change in changes:
            fields = [change.kind, change.environment, display_case(change.case)]
            fields = [markdown_code(value) for value in fields]
            fields.append(", ".join(map(markdown_code, change.executed_elsewhere)) or "-")
            lines.append("| " + " | ".join(fields) + " |")
    else:
        lines = [f"SuiteLedger: {summary}"]
        for change in changes:
            other = ", ".join(change.executed_elsewhere)
            detail = f" (executed in: {other})" if other else ""
            lines.append(
                f"  {change.kind} [{change.environment}] {display_case(change.case)}{detail}"
            )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="suiteledger", description="Verify test execution across CI environments."
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    snapshot = commands.add_parser("snapshot", help="record a reviewed test run as a baseline")
    snapshot.add_argument("--config", required=True, type=Path)
    snapshot.add_argument("--out", type=Path, help="write the baseline to this file")

    check = commands.add_parser("check", help="compare current XML reports against a baseline")
    check.add_argument("--config", required=True, type=Path)
    check.add_argument("--baseline", required=True, type=Path)
    check.add_argument("--format", choices=["text", "json", "markdown"], default="text")

    for command in (snapshot, check):
        command.add_argument("--report-root", type=Path, help="resolve report patterns under this directory")

    init = commands.add_parser("init", help="create a configuration and baseline from JUnit artifacts")
    init.add_argument("--report-root", required=True, type=Path)
    init.add_argument("--out-dir", type=Path, default=Path(".suiteledger"), help="new setup directory")

    commands.add_parser("demo", help="run an offline comparison using sample JUnit reports")
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            print("Both sample test jobs passed. SuiteLedger found a missing Windows test.\n")
            sys.stdout.write(render(demo_changes(), "text"))
            return 0

        if args.command == "init":
            initialize(args.report_root, args.out_dir)
            print(f"Created {args.out_dir / 'suiteledger.toml'} and {args.out_dir / 'suite-baseline.json'}")
            return 0

        current, sources = read_inventory(args.config, args.report_root)
        if args.command == "snapshot":
            document = snapshot_json(current)
            if args.out is None:
                sys.stdout.write(document)
            else:
                destination = args.out.resolve()
                if destination in sources:
                    raise InputError("snapshot output would overwrite an input file")
                atomic_write(destination, document)
            return 0

        changes = compare(read_snapshot(args.baseline), current)
        sys.stdout.write(render(changes, args.format))
        return int(any(change.kind in BLOCKING for change in changes))
    except (InputError, OSError, RuntimeError) as exc:
        print(f"suiteledger: {exc}", file=sys.stderr)
        return 2

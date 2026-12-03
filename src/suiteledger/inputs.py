import json
import re
import tomllib
from pathlib import Path, PurePosixPath, PureWindowsPath

from .junit import read_junit
from .model import Case, InputError, Inventory

SCHEMA = 1
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")


def named_entries(value: object, description: str) -> dict:
    if not isinstance(value, dict) or not value:
        raise InputError(f"{description} must be a nonempty table")
    for name in value:
        if not LABEL.fullmatch(name):
            raise InputError(f"{description} contains an invalid name {name!r}")
    return value


def report_files(root: Path, pattern: str) -> set[Path]:
    posix = PurePosixPath(pattern)
    if not pattern.strip() or PureWindowsPath(pattern).anchor or "\\" in pattern or ".." in posix.parts:
        raise InputError(f"expected a relative report pattern with forward slashes, got {pattern!r}")
    matches = set()
    for path in root.glob(pattern):
        if path.suffix.lower() != ".xml" or not path.is_file():
            continue
        resolved = path.resolve()
        if not resolved.is_relative_to(root):
            raise InputError(f"{path}: report resolves outside the report root")
        matches.add(resolved)
    return matches


def read_inventory(config: Path, report_root: Path | None = None) -> tuple[Inventory, set[Path]]:
    try:
        config = config.resolve(strict=True)
        with config.open("rb") as stream:
            settings = tomllib.load(stream)
    except (OSError, RuntimeError, ValueError) as exc:
        raise InputError(f"{config}: {exc}") from exc

    if set(settings) != {"schema", "environments"} or type(settings["schema"]) is not int or settings["schema"] != SCHEMA:
        raise InputError(f"{config}: expected schema = {SCHEMA} and an environments table")
    root = config.parent if report_root is None else report_root.resolve(strict=True)
    if not root.is_dir():
        raise InputError(f"report root is not a directory: {root}")

    inventory, sources = collect_inventory(settings["environments"], root)
    sources.add(config)
    return inventory, sources


def collect_inventory(environments: object, root: Path) -> tuple[Inventory, set[Path]]:
    environments = named_entries(environments, "environments")
    inventory = {}
    sources = set()
    locations = {}
    missing_evidence = []
    for environment, settings in sorted(environments.items()):
        if not isinstance(settings, dict) or set(settings) != {"shards"}:
            raise InputError(f"{environment}: expected a shards table")
        cases = {}
        case_locations = {}
        shards = named_entries(settings["shards"], f"{environment}.shards")
        for shard, patterns in sorted(shards.items()):
            label = f"{environment}/{shard}"
            if not isinstance(patterns, list) or not patterns or any(not isinstance(item, str) for item in patterns):
                raise InputError(f"{label}: expected a nonempty array of report patterns")
            files = set()
            for pattern in patterns:
                try:
                    matched = report_files(root, pattern)
                except (OSError, RuntimeError, ValueError) as exc:
                    raise InputError(f"{label}: {exc}") from exc
                if not matched:
                    missing_evidence.append(f"{label}: no XML report files matched {pattern!r}")
                files.update(matched)

            count = 0
            for path in sorted(files):
                if path in locations:
                    raise InputError(f"{label}: report {path} is also assigned to {locations[path]}")
                locations[path] = label
                sources.add(path)
                for case, skipped in read_junit(path).items():
                    if case in cases:
                        raise InputError(
                            f"{label}: duplicate test identity {case!r} in {path} "
                            f"and {case_locations[case]}"
                        )
                    cases[case] = skipped
                    case_locations[case] = path
                    count += 1
            if files and count == 0:
                missing_evidence.append(f"{label}: reports contain no test cases")
        inventory[environment] = cases
    if missing_evidence:
        details = "\n  ".join(missing_evidence)
        raise InputError(f"incomplete report evidence:\n  {details}")
    return inventory, sources


def snapshot_json(inventory: Inventory) -> str:
    environments = {
        name: [{**case.fields(), "skipped": skipped} for case, skipped in sorted(cases.items())]
        for name, cases in sorted(inventory.items())
    }
    return json.dumps({"schema": SCHEMA, "environments": environments}, indent=2) + "\n"


def unique_keys(pairs: list[tuple]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def read_snapshot(path: Path) -> Inventory:
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
        return validate_snapshot(data)
    except (OSError, ValueError, RecursionError) as exc:
        raise InputError(f"{path}: {exc}") from exc


def validate_snapshot(data: object) -> Inventory:
    if not isinstance(data, dict) or set(data) != {"schema", "environments"} or type(data["schema"]) is not int or data["schema"] != SCHEMA:
        raise InputError(f"expected baseline schema {SCHEMA} and environments")
    inventory = {}
    for environment, items in named_entries(data["environments"], "baseline environments").items():
        if not isinstance(items, list) or not items:
            raise InputError(f"{environment}: expected a nonempty list of baseline tests")
        cases = {}
        for item in items:
            if not isinstance(item, dict) or set(item) != {"classname", "suite", "name", "skipped"}:
                raise InputError(f"{environment}: invalid baseline test fields")
            classname, suite, name, skipped = (item[field] for field in ("classname", "suite", "name", "skipped"))
            if (
                not isinstance(classname, str)
                or not isinstance(suite, list)
                or any(not isinstance(part, str) for part in suite)
                or bool(classname) == bool(suite)
                or not isinstance(name, str)
                or not name.strip()
                or type(skipped) is not bool
            ):
                raise InputError(f"{environment}: invalid baseline test identity or status")
            case = Case(classname, tuple(suite), name)
            if case in cases:
                raise InputError(f"{environment}: duplicate baseline test identity {case!r}")
            cases[case] = skipped
        inventory[environment] = cases
    return inventory

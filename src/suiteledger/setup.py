"""Bootstrap SuiteLedger from the reports of a complete test run."""

import json
from contextlib import suppress
from pathlib import Path

from .inputs import LABEL, SCHEMA, collect_inventory, snapshot_json
from .model import InputError


def initialize(report_root: Path, destination: Path) -> None:
    root = report_root.resolve(strict=True)
    if not root.is_dir():
        raise InputError(f"report root is not a directory: {root}")

    environments = {}
    for artifact in sorted(root.iterdir()):
        if not artifact.is_dir() or not artifact.name.startswith("junit-"):
            continue

        environment, separator, shard = artifact.name.removeprefix("junit-").rpartition("-")
        if not separator or not LABEL.fullmatch(environment) or not LABEL.fullmatch(shard):
            raise InputError(f"invalid artifact name {artifact.name!r}; use junit-ENVIRONMENT-SHARD")

        settings = environments.setdefault(environment, {"shards": {}})
        settings["shards"][shard] = [f"{artifact.name}/**/*.xml"]

    if not environments:
        raise InputError(f"{root}: no junit-ENVIRONMENT-SHARD directories found")

    inventory, _ = collect_inventory(environments, root)
    config = [f"schema = {SCHEMA}"]
    for environment, settings in sorted(environments.items()):
        config += ["", f"[environments.{json.dumps(environment)}.shards]"]
        for shard, patterns in sorted(settings["shards"].items()):
            config.append(f"{json.dumps(shard)} = {json.dumps(patterns)}")

    files = {
        destination / "suiteledger.toml": "\n".join(config) + "\n",
        destination / "suite-baseline.json": snapshot_json(inventory),
    }

    try:
        destination.mkdir()
    except FileExistsError as exc:
        raise InputError(f"setup path already exists: {destination}; choose a new --out-dir") from exc
    created = []
    try:
        for path, contents in files.items():
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                created.append(path)
                stream.write(contents)
    except OSError:
        for path in created:
            with suppress(OSError):
                path.unlink()
        with suppress(OSError):
            destination.rmdir()
        raise

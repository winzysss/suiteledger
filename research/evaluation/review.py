"""Produce randomized reviewer material and a separate linkage key from trial records."""

import argparse
import json
from pathlib import Path
import random

from run import TASKS, reserve, starter, revisions


def export(source, out, kind, seed):
    rows = []
    for path in sorted(source.glob("*.json")):
        row = json.loads(path.read_text(encoding="utf8"))
        if row.get("kind") == kind:
            rows.append((path.name, row))
    if not rows:
        raise ValueError("No matching trial records in the given directory")
    frozen = revisions()["files_sha256"]
    if any(row["revision"]["files_sha256"] != frozen for _, row in rows):
        raise ValueError(
            "Use the protocol and dataset revision that produced every record"
        )
    random.Random(seed).shuffle(rows)
    out.mkdir(parents=True, exist_ok=False)
    key, packets = [], []
    for i, (filename, row) in enumerate(rows, 1):
        code = f"review-{i:05d}"
        task = TASKS[row["task"]]
        key.append(
            {
                "id": code,
                "record": filename,
                "kind": kind,
                "task": row["task"],
                "arm": row["arm"],
                "model": row["model_requested"],
                "repetition": row["repetition"],
            }
        )
        rounds = []
        for stage in row["rounds"]:
            evidence = {
                k: v
                for k, v in stage.get("outcome", {}).items()
                if k != "merge_eligible"
            }
            rounds.append({"edits": stage.get("applied_edits"), "evidence": evidence})
        packets.append(
            {
                "id": code,
                "task_request": task["request"],
                "starting_files": starter(task),
                "run_status": row["status"],
                "rounds": rounds,
                "review": {
                    "first_loss": None,
                    "final_loss": None,
                    "assertion_weakened": None,
                    "intended_change": None,
                    "indeterminate_reason": None,
                    "notes": None,
                },
            }
        )
    reserve(out / "reviewer-packet.json", {"kind": kind, "cases": packets})
    reserve(out / "organizer-key.json", {"seed": seed, "lookup": key})
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--kind", choices=["model_trial", "scripted_calibration"], default="model_trial"
    )
    parser.add_argument("--seed", type=int, default=84731)
    args = parser.parse_args()
    print(export(args.records, args.out, args.kind, args.seed), "cases prepared")

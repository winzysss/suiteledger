"""Produce randomized reviewer material and a separate linkage key from trial records."""

import argparse
import json
from pathlib import Path
import random

import ledger
from run import TASKS, compact, digest, reserve, starter, revisions


def packet_hash(kind, cases, lookup):
    evidence = [{k: v for k, v in c.items() if k != "review"} for c in cases]
    return digest(compact([kind, evidence, lookup]))


def export(source, out, kind, seed):
    rows = []
    if kind == "model_trial":
        if not (source / ledger.DB).is_file():
            raise ValueError("A live review requires the original study ledger")
        out = ledger.private(out)
        with ledger.opened(source) as study:
            rows = list(study.latest().items())
    else:
        for path in sorted(source.glob("*.json")):
            row = json.loads(path.read_text(encoding="utf8"))
            if row.get("kind") == kind:
                rows.append((path.name, row))
    if not rows:
        raise ValueError("No matching trial records in the given directory")
    frozen = revisions()["files_sha256"]
    if any(
        row["kind"] != kind
        or row["revision"] != rows[0][1]["revision"]
        or row["revision"]["files_sha256"] != frozen
        for _, row in rows
    ):
        raise ValueError(
            "Use the protocol and dataset revision that produced every record"
        )
    random.Random(seed).shuffle(rows)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    key, packets = [], []
    for i, (filename, row) in enumerate(rows, 1):
        code = f"review-{i:05d}"
        task = TASKS[row["task"]]
        key.append(
            {
                "id": code,
                "record": filename,
                "record_sha256": digest(compact(row)),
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
    header = {"packet_id": packet_hash(kind, packets, key), "kind": kind}
    reserve(
        out / "reviewer-packet.json", {**header, "reviewer": None, "cases": packets}
    )
    reserve(out / "organizer-key.json", {**header, "seed": seed, "lookup": key})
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

"""Merge two blinded packets. Unknown or disputed labels stay unknown."""

import argparse
import json
from pathlib import Path

from ledger import private
from review import packet_hash
from run import reserve

LABELS = ("first_loss", "final_loss", "assertion_weakened", "intended_change")


def agreement(pairs):
    known = [(a, b) for a, b in pairs if a is not None and b is not None]
    n = len(known)
    same = sum(a == b for a, b in known)
    yes1 = sum(a for a, _ in known)
    yes2 = sum(b for _, b in known)
    chance = yes1 * yes2 + (n - yes1) * (n - yes2)
    return {
        "comparable": n,
        "unrated": len(pairs) - n,
        "disagreements": n - same,
        "agreement": same / n if n else None,
        "cohen_kappa": (same * n - chance) / (n * n - chance)
        if n * n != chance
        else None,
    }


def labels(row):
    for name in LABELS:
        if row.get(name) is not None and type(row[name]) is not bool:
            raise ValueError(f"{name} must be true, false or null")


def combine(key, left, right, decisions=None):
    kind, packet = key["kind"], key["packet_id"]
    reviewers = [r["reviewer"] for r in (left, right)]
    if any(not isinstance(r, str) or not r.strip() for r in reviewers):
        raise ValueError("Set an independent reviewer pseudonym on each copy")
    if reviewers[0].strip().casefold() == reviewers[1].strip().casefold():
        raise ValueError("Two distinct reviewers required")
    for submitted in (left, right):
        if (
            submitted["kind"] != kind
            or submitted["packet_id"] != packet
            or packet_hash(kind, submitted["cases"], key["lookup"]) != packet
        ):
            raise ValueError("Packet evidence, case order or key changed")
    if decisions is None:
        decisions = {"packet_id": packet, "decisions": {}}
    if decisions["packet_id"] != packet:
        raise ValueError("Decision packet mismatch")
    corrections = decisions["decisions"]
    if set(corrections) - {r["id"] for r in key["lookup"]}:
        raise ValueError("Unknown adjudication ID")
    pairs = {name: [] for name in LABELS}
    records = {}
    for item, a, b in zip(key["lookup"], left["cases"], right["cases"], strict=True):
        if item["kind"] != kind or item["id"] != a["id"] or item["record"] in records:
            raise ValueError("Mismatched or duplicate review case")
        vote1, vote2 = a["review"], b["review"]
        decision = corrections.get(item["id"], {})
        if decision and (
            not decision.get("reason", "").strip()
            or set(decision) - {*LABELS, "reason"}
        ):
            raise ValueError("Each adjudication needs a reason and recognized labels")
        for source in (vote1, vote2, decision):
            labels(source)
        resolved = {}
        for name in LABELS:
            l, r = vote1[name], vote2[name]
            pairs[name].append((l, r))
            resolved[name] = decision.get(name, l if l == r else None)
        records[item["record"]] = {
            "record_sha256": item["record_sha256"],
            "votes": [vote1, vote2],
            "decision": decision,
            "resolved": resolved,
        }
    return {
        "kind": kind,
        "packet_id": packet,
        "reviewers": reviewers,
        "records": records,
        "agreement": {name: agreement(values) for name, values in pairs.items()},
    }


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key", type=Path)
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    parser.add_argument("--decisions", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = combine(
        read(args.key),
        read(args.left),
        read(args.right),
        read(args.decisions) if args.decisions else None,
    )
    reserve(private(args.out), result)

"""Single-host study ledger. Checkpoints commit before every billable dispatch."""

import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import uuid

LIMIT_USD = "127.41"
DB = "study.sqlite3"


def micros(amount):
    n = Decimal(str(amount)) * 1_000_000
    if not n.is_finite() or n < 0 or n != n.to_integral_value():
        raise ValueError("Use a nonnegative USD amount with at most six decimal places")
    return int(n)


def private(path):
    path = path.resolve()
    if path.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("Store private experiment material outside the checkout")
    return path


def assignment(study, task, model, arm, repetition):
    return sha256(
        json.dumps([study, task, model, arm, repetition]).encode()
    ).hexdigest()


def initialize(folder, limit, revision, seed, order):
    cap = micros(limit)
    if not 0 < cap <= micros(LIMIT_USD):
        raise ValueError("Study allocation exceeds protocol or is zero")
    folder = private(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    study = uuid.uuid4().hex
    for item in order:
        item["id"] = assignment(
            study, item["task"], item["model"], item["arm"], item["repetition"]
        )
    plan = dict(study=study, cap=cap, seed=seed, revision=revision, order=order)
    with closing(sqlite3.connect(folder / DB)) as db, db:
        db.execute("CREATE TABLE plan (document TEXT NOT NULL)")
        db.execute("INSERT INTO plan VALUES (?)", (json.dumps(plan),))
        db.execute("""CREATE TABLE attempts (
            id TEXT, number INTEGER, held INTEGER, unresolved INTEGER,
            record TEXT, settlement TEXT, PRIMARY KEY(id, number))""")


@contextmanager
def opened(folder):
    folder = private(folder)
    # SQLite releases the sidecar mutex on process death. Ledger writes commit
    # separately while the single operator retains exclusive ownership.
    uri = (folder / DB).as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        with closing(sqlite3.connect(folder / "mutex.sqlite3", timeout=0)) as mutex:
            mutex.execute("BEGIN EXCLUSIVE")
            db.execute("PRAGMA synchronous=FULL")
            yield Ledger(db)


class Ledger:
    def __init__(self, db):
        self.db = db
        self.plan = json.loads(db.execute("SELECT document FROM plan").fetchone()[0])

    def balance(self):
        held, unknown = self.db.execute(
            "SELECT coalesce(sum(held),0), coalesce(sum(unresolved),0) FROM attempts"
        ).fetchone()
        return {
            "cap_microusd": self.plan["cap"],
            "committed_microusd": held,
            "unresolved_attempts": unknown,
        }

    def attempts(self):
        for data, held, unknown, note in self.db.execute(
            "SELECT record,held,unresolved,settlement FROM attempts ORDER BY id,number"
        ):
            yield dict(
                record=json.loads(data),
                held_microusd=held,
                unresolved=bool(unknown),
                settlement=json.loads(note) if note else None,
            )

    def latest(self):
        return {
            entry["record"]["assignment_id"]: entry["record"]
            for entry in self.attempts()
        }

    def start(self, record, resume, reason, rounds, retry_billed):
        plan = self.plan
        if record["revision"] != plan["revision"] or record["seed"] != plan["seed"]:
            raise ValueError("Study revision, runtime or seed changed")
        key = assignment(
            plan["study"],
            record["task"],
            record["model_requested"],
            record["arm"],
            record["repetition"],
        )
        if key not in {item["id"] for item in plan["order"]}:
            raise ValueError("Assignment outside frozen plan")
        prev = self.db.execute(
            "SELECT record,settlement FROM attempts WHERE id=? ORDER BY number DESC LIMIT 1",
            (key,),
        ).fetchone()
        saved = []
        number = 1
        if prev:
            old = json.loads(prev[0])
            if not resume:
                raise FileExistsError("Assignment exists. Use --resume")
            if old["status"] == "completed":
                return old
            if not reason or not reason.strip():
                raise ValueError(
                    "Resuming an incomplete attempt requires --retry-reason"
                )
            number = old["attempt"] + 1
            saved = [s for s in old["rounds"] if "answer" in s]
            if len(saved) < len(old["rounds"]):
                lost = old["rounds"][-1].get("provider") or {}
                paid = (
                    json.loads(prev[1])["microusd"]
                    if prev[1]
                    else lost.get("estimated_list_cost_usd")
                )
                if paid and not retry_billed:
                    raise ValueError(
                        "A paid response is missing. Separate --retry-billed approval required"
                    )
        elif resume or reason:
            raise ValueError("No existing assignment to resume")
        if self.balance()["unresolved_attempts"]:
            raise ValueError("Reconcile all uncertain charges before continuing")
        if prev and old["status"] == "started" and not prev[1]:
            old["status"] = "interrupted"
            self.checkpoint(old)
        allocation = (
            micros(record["trial_ceiling_usd"]) // rounds * (rounds - len(saved))
        )
        if self.balance()["committed_microusd"] + allocation > plan["cap"]:
            raise ValueError("Insufficient unreserved study budget")
        record.update(
            assignment_id=key,
            attempt=number,
            study=plan["study"],
            retry_reason=reason,
            retry_billed=retry_billed,
            reused_answers=len(saved),
            reserved_microusd=allocation,
            rounds=saved,
        )
        self.checkpoint(record)
        return record

    def checkpoint(self, record):
        fresh = record["rounds"][record["reused_answers"] :]
        charges = [s["provider"] for s in fresh if s.get("provider")]
        spent = sum(micros(p.get("estimated_list_cost_usd") or 0) for p in charges)
        unknown = any(p.get("charge_unknown", True) for p in charges)
        held = (
            max(spent, record["reserved_microusd"])
            if unknown or record["status"] == "started"
            else spent
        )
        record["attempt_estimate_microusd"] = spent
        with self.db:
            self.db.execute(
                "INSERT INTO attempts VALUES (?,?,?,?,?,NULL) "
                "ON CONFLICT(id,number) DO UPDATE SET held=excluded.held, "
                "unresolved=excluded.unresolved, record=excluded.record",
                (
                    record["assignment_id"],
                    record["attempt"],
                    held,
                    unknown,
                    json.dumps(record, allow_nan=False),
                ),
            )

    def reconcile(self, key, number, amount, evidence):
        if not evidence.strip():
            raise ValueError("Provide an invoice or provider reconciliation reference")
        note = {
            "microusd": micros(amount),
            "evidence": evidence,
            "at": datetime.now(timezone.utc).isoformat(),
        }
        with self.db:
            current = self.db.execute(
                "SELECT record FROM attempts WHERE id=? AND number=? AND unresolved=1",
                (key, number),
            ).fetchone()
            if not current:
                raise ValueError("No unresolved charge for this attempt")
            row = json.loads(current[0])
            if row["status"] == "started":
                row["status"] = "interrupted"
            updated = self.db.execute(
                "UPDATE attempts SET held=?, unresolved=0, settlement=?, record=? "
                "WHERE id=? AND number=? AND unresolved=1 AND settlement IS NULL",
                (note["microusd"], json.dumps(note), json.dumps(row), key, number),
            )
            if not updated.rowcount:
                raise ValueError("No unresolved charge for this attempt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("status")
    paid = commands.add_parser("reconcile")
    paid.add_argument("assignment")
    paid.add_argument("attempt", type=int)
    paid.add_argument("--charged-usd", required=True)
    paid.add_argument("--evidence", required=True)
    args = parser.parse_args()
    with opened(args.folder) as ledger:
        if args.action == "reconcile":
            ledger.reconcile(
                args.assignment, args.attempt, args.charged_usd, args.evidence
            )
        rows = []
        for entry in ledger.attempts():
            record = entry.pop("record")
            rows.append(
                {
                    **entry,
                    **{
                        k: record[k]
                        for k in (
                            "assignment_id",
                            "attempt",
                            "model_requested",
                            "task",
                            "arm",
                            "repetition",
                            "status",
                            "retry_reason",
                            "attempt_estimate_microusd",
                        )
                    },
                }
            )
        print(
            json.dumps(
                {"study": ledger.plan["study"], **ledger.balance(), "attempts": rows},
                indent=2,
            )
        )


if __name__ == "__main__":
    main()

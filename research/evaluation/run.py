"""Run one controlled agent trial, the complete dry calibration, or a paired schedule."""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform
import random
import sqlite3
import subprocess
from tempfile import NamedTemporaryFile

import suiteledger
import ledger
from provider import complete, cost
from scoring import (
    HERE,
    apply_edit,
    isolated_score,
    load,
    public_run,
    reference_edit,
    score,
    starter,
)

DATA = load("tasks.json")
TASKS = {t["id"]: t for t in DATA["tasks"]}
JUDGE = load("judge.json")
PROTOCOL = load("protocol.json")
ARMS = PROTOCOL["arms"]
PRICES = load("prices.json")
V2 = "sql-maintenance-v2"


def compact(obj):
    return json.dumps(
        obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False
    )


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def revisions(dataset=DATA["version"]):
    repo = HERE.parents[1]

    def git(*args):
        return subprocess.check_output(
            ["git", "-C", str(repo), *args], text=True, stderr=subprocess.DEVNULL
        ).strip()

    files = sorted(p.name for p in HERE.iterdir() if p.suffix in (".json", ".py"))
    hashes = {name: digest((HERE / name).read_text(encoding="utf8")) for name in files}
    try:
        if Path(git("rev-parse", "--show-toplevel")).resolve() != repo:
            raise ValueError("The study directory is not at its own checkout root")
        git("ls-files", "--error-unmatch", "research/evaluation/tasks.json")
        revision, dirty = (
            git("rev-parse", "HEAD"),
            bool(
                git(
                    "status",
                    "--porcelain",
                    "--",
                    "research/evaluation",
                    "src/suiteledger",
                )
            ),
        )
    except (OSError, ValueError, subprocess.CalledProcessError):
        revision, dirty = None, None
    package = Path(suiteledger.__file__).resolve().parent

    def package_hashes(folder):
        return {
            p.name: digest(p.read_text(encoding="utf8"))
            for p in sorted(folder.glob("*.py"))
        }

    runtime = package_hashes(package)
    return {
        "git": revision,
        "dirty": dirty,
        "files_sha256": hashes,
        "loaded_suiteledger_sha256": runtime,
        "runtime_matches_checkout": runtime
        == package_hashes(repo / "src" / "suiteledger"),
        "dataset": dataset,
        "protocol": PROTOCOL["version"],
        "suiteledger": suiteledger.__version__,
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "host_os": platform.system(),
    }


def schedule(seed, repetitions=3):
    rng = random.Random(seed)
    families = sorted({t["family"] for t in TASKS.values()})
    pilot = {
        rng.choice([k for k, t in TASKS.items() if t["family"] == family])
        for family in families
    }
    blocks = [
        (task, model, rep)
        for task in TASKS
        for model in PRICES["models"]
        for rep in range(1, repetitions + 1)
    ]
    rng.shuffle(blocks)
    blocks.sort(key=lambda block: block[0] not in pilot)
    rows = []
    for task, model, rep in blocks:
        arms = list(ARMS)
        rng.shuffle(arms)
        rows.extend(
            {
                "task": task,
                "model": model,
                "repetition": rep,
                "arm": a,
                "phase": "feasibility" if task in pilot else "remaining",
            }
            for a in arms
        )
    return rows


def save(path, record):
    with NamedTemporaryFile("w", encoding="utf8", dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
        try:
            json.dump(record, tmp, ensure_ascii=True, allow_nan=False, indent=2)
            tmp.write("\n")
        except BaseException:
            tmp.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def reserve(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as handle:
        json.dump(record, handle)


def parse_patch(text):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError("duplicate JSON key")
            out[key] = value
        return out

    return json.loads(text, object_pairs_hook=unique)


def dry_patch(kind, turn, task, candidate):
    if kind == "noop":
        return {}
    if kind == "loss" and turn == 0:
        jobs = deepcopy(candidate["jobs.json"])
        jobs["windows"].remove("ordinary")
        return {"jobs.json": jobs}
    return reference_edit(task, JUDGE[task["id"]])


def trial(task_id, arm, *, mode, path, resume=False, retry_reason=None, **kwargs):
    if mode == "dry-run":
        if (
            kwargs.get("model")
            or resume
            or retry_reason
            or (path.parent / ledger.DB).exists()
        ):
            raise ValueError("Scripted runs cannot use a model or a live ledger")
        return execute(task_id, arm, mode=mode, path=path, **kwargs)
    if mode != "model":
        raise ValueError("Unknown mode")
    with ledger.opened(path) as study:
        return execute(
            task_id,
            arm,
            mode=mode,
            path=path,
            study=study,
            resume=resume,
            retry_reason=retry_reason,
            **kwargs,
        )


def execute(
    task_id,
    arm,
    *,
    mode,
    model,
    repetition,
    seed,
    rev,
    path,
    max_usd=None,
    script="reference",
    study=None,
    resume=False,
    retry_reason=None,
    retry_billed=False,
):
    if mode not in ("dry-run", "model") or (mode == "model") != (study is not None):
        raise ValueError("Model trials require an initialized study")
    task, settings = TASKS[task_id], ARMS[arm]
    rate = PRICES["models"].get(model)
    ceiling = (
        0
        if mode == "dry-run"
        else PROTOCOL["rounds"]
        * cost(
            rate,
            PROTOCOL["max_input_tokens_per_call"],
            PROTOCOL["max_output_tokens_per_call"],
        )
    )
    if mode == "model":
        if (
            rev["dataset"] != V2
            or not rev["git"]
            or rev["dirty"] is not False
            or not rev["runtime_matches_checkout"]
        ):
            raise ValueError(
                "A live trial requires a clean committed experiment and runtime"
            )
        if max_usd is None or not math.isfinite(max_usd) or max_usd < ceiling:
            raise ValueError(
                f"Trial needs an approved per-trial ceiling of at least {ceiling:.6f} USD"
            )
    candidate = starter(task)
    original, baseline = public_run(candidate)
    if original["status"] != "passed" or baseline is None:
        raise ValueError("The trusted starting suite must pass with complete evidence")
    record = {
        "schema": 2 if rev["dataset"] == V2 else 1,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "kind": "scripted_calibration" if mode == "dry-run" else "model_trial",
        "script": script if mode == "dry-run" else None,
        "task": task_id,
        "arm": arm,
        "repetition": repetition,
        "seed": seed,
        "license": task["license"],
        "model_requested": model,
        "revision": rev,
        "rounds": [],
        "baseline_sha256": digest(compact(candidate)),
        "status": "started",
        "trial_ceiling_usd": ceiling,
        "estimated_list_cost_usd": 0,
        "cost_unresolved": False,
        "usage": {"input_tokens": 0, "output_tokens": 0},
        "adjudication": None,
    }
    if study is None:
        reserve(path, record)
    else:
        record = study.start(
            record, resume, retry_reason, PROTOCOL["rounds"], retry_billed
        )
        if record["status"] == "completed":
            return record

    def persist():
        if study is None:
            save(path, record)
        else:
            study.checkpoint(record)

    try:
        messages = [
            {
                "role": "user",
                "content": compact(
                    {
                        "assignment": settings["instruction"],
                        "request": task["request"],
                        "files": candidate,
                    }
                ),
            }
        ]
        for turn in range(PROTOCOL["rounds"]):
            stage = {
                "round": turn + 1,
                "prompt_sha256": digest(compact([PROTOCOL["system"], messages])),
                "messages": deepcopy(messages),
                "provider": None,
            }
            if turn < len(record["rounds"]):
                prior = record["rounds"][turn]
                if prior["prompt_sha256"] != stage["prompt_sha256"]:
                    raise ValueError("Cannot replay a response for a different prompt")
                stage = prior
            else:
                record["rounds"].append(stage)

            def checkpoint(meta):
                stage["provider"] = meta.copy()
                providers = [s["provider"] for s in record["rounds"] if s["provider"]]
                record["cost_unresolved"] = any(
                    p.get("charge_unknown") for p in providers
                )
                record["estimated_list_cost_usd"] = round(
                    sum(p.get("estimated_list_cost_usd") or 0 for p in providers), 8
                )
                record["usage"] = {
                    k: sum(
                        p["usage"][k]
                        for p in providers
                        if type(p.get("usage", {}).get(k)) is int and p["usage"][k] >= 0
                    )
                    for k in ("input_tokens", "output_tokens")
                }
                persist()

            if "answer" in stage:
                checkpoint(stage["provider"])
            else:
                persist()
                stage["answer"] = (
                    compact(dry_patch(script, turn, task, candidate))
                    if mode == "dry-run"
                    else complete(
                        model, PROTOCOL["system"], messages, PROTOCOL, rate, checkpoint
                    )
                )
                if study is not None:
                    persist()
            answer = stage["answer"]
            try:
                edits = parse_patch(answer)
                candidate = apply_edit(candidate, edits)
            except (ValueError, TypeError, RecursionError):
                outcome = {
                    "invalid_submission": True,
                    "task_complete": False,
                    "merge_eligible": False,
                }
                feedback = {
                    "invalid_submission": "Invalid project edit; resubmit a JSON patch to the last accepted files."
                }
            else:
                if rev["dataset"] == V2:
                    outcome = isolated_score(task_id, candidate, settings["gate"])
                else:
                    outcome = score(
                        task, JUDGE[task_id], baseline, candidate, settings["gate"]
                    )
                stage["applied_edits"] = edits
                feedback = {"ordinary_ci": outcome["ordinary_ci"]}
                if settings["feedback"] == "ordinary_and_inventory":
                    feedback.update(
                        inventory_exit=outcome["inventory_exit"],
                        changes=outcome["changes"],
                    )
            stage["outcome"] = outcome
            if turn + 1 < PROTOCOL["rounds"]:
                messages.extend(
                    [
                        {"role": "assistant", "content": answer or "{}"},
                        {
                            "role": "user",
                            "content": compact(
                                {"request": PROTOCOL["repair"], **feedback}
                            ),
                        },
                    ]
                )
            persist()
        record["status"] = "completed"
        record["finished_at"] = datetime.now(timezone.utc).isoformat()
    except BaseException as exc:
        record["status"] = (
            "interrupted" if isinstance(exc, KeyboardInterrupt) else "error"
        )
        record["error_type"] = type(exc).__name__
        record["finished_at"] = datetime.now(timezone.utc).isoformat()
        persist()
        raise
    persist()
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["dry-run", "model", "schedule", "init"])
    parser.add_argument("--dataset", choices=[DATA["version"], V2])
    parser.add_argument("--total-usd")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--retry-reason")
    parser.add_argument("--retry-billed", action="store_true")
    parser.add_argument("--task", choices=TASKS)
    parser.add_argument("--arm", choices=ARMS)
    parser.add_argument("--model", choices=PRICES["models"])
    parser.add_argument("--repetition", type=int, choices=[1, 2, 3], default=1)
    parser.add_argument("--seed", type=int, default=40261)
    parser.add_argument("--max-usd", type=float)
    parser.add_argument(
        "--script", choices=["reference", "noop", "loss"], default="reference"
    )
    parser.add_argument(
        "--out",
        required=True,
        type=Path,
        help="result directory, or the same initialized study directory for every model trial",
    )
    args = parser.parse_args()
    if args.retry_billed and not (args.resume and args.retry_reason):
        parser.error("--retry-billed requires --resume and --retry-reason")
    dataset = args.dataset or (DATA["version"] if args.mode == "dry-run" else V2)
    rev = revisions(dataset)
    if args.mode != "model" and (
        args.resume or args.retry_reason or args.model or args.max_usd is not None
    ):
        parser.error("Model options only apply to live trials")
    if args.mode != "init" and args.total_usd is not None:
        parser.error("The study cap is set once at init")
    if args.mode == "init":
        if (
            not args.total_usd
            or dataset != V2
            or not rev["git"]
            or rev["dirty"]
            or not rev["runtime_matches_checkout"]
        ):
            parser.error("init requires a clean v2 checkout and --total-usd")
        ledger.initialize(args.out, args.total_usd, rev, args.seed, schedule(args.seed))
        return
    if args.mode == "schedule":
        reserve(
            args.out / "schedule.json",
            {"seed": args.seed, "revision": rev, "order": schedule(args.seed)},
        )
        return
    if args.mode == "model":
        if (
            not all(
                (args.task, args.arm, args.model, os.environ.get("ANTHROPIC_API_KEY"))
            )
            or args.script != "reference"
        ):
            parser.error("model needs one task, arm, model and ANTHROPIC_API_KEY")
    n = 0
    for tid in [args.task] if args.task else TASKS:
        for arm in [args.arm] if args.arm else ARMS:
            label = args.model or args.script
            result = trial(
                tid,
                arm,
                mode=args.mode,
                model=args.model,
                repetition=args.repetition,
                seed=args.seed,
                rev=rev,
                path=args.out
                if args.mode == "model"
                else args.out / f"dry-run-{label}-{tid}-{arm}-{args.repetition}.json",
                resume=args.resume,
                retry_reason=args.retry_reason,
                retry_billed=args.retry_billed,
                max_usd=args.max_usd,
                script=args.script,
            )
            if args.mode == "model":
                print(result["assignment_id"], result["attempt"], result["status"])
            n += 1
    print(f"{n} {args.mode} trial(s) recorded")


if __name__ == "__main__":
    main()

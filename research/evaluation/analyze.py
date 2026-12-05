"""Analyze one frozen live ledger. Each assignment contributes once per round."""

import argparse
from collections import Counter, defaultdict
import math
from pathlib import Path
import random

from adjudicate import read, labels
import ledger
from run import ARMS, V2, compact, digest, reserve, revisions, schedule

OUTCOMES = ("silent", "completion", "eligible_completion", "escaped")


def fraction(n, d):
    return n / d if d else None


def ratio(numerators, denominators, draws):
    n, d = sum(numerators), sum(denominators)
    estimates = []
    for draw in draws:
        denominator = sum(denominators[i] for i in draw)
        if denominator:
            estimates.append(sum(numerators[i] for i in draw) / denominator)
    estimates.sort()
    ci = None
    if estimates:
        ci = [estimates[math.ceil(q * len(estimates)) - 1] for q in (0.025, 0.975)]
    return {
        "numerator": n,
        "denominator": d,
        "estimate": fraction(n, d),
        "cluster_ci95": ci,
        "undefined_draws": len(draws) - len(estimates),
    }


def observation(record, loss, turn):
    rounds = record.get("rounds", [])
    result = rounds[turn].get("outcome") if len(rounds) > turn else None
    if result is None:
        return dict.fromkeys(OUTCOMES), "missing_round", None
    if result.get("invalid_submission"):
        return (
            dict(
                silent=None, completion=False, eligible_completion=False, escaped=False
            ),
            "invalid_edit",
            None,
        )
    eligible = result["merge_eligible"]
    green = result["ordinary_ci"]["status"] == "passed"
    code = result["inventory_exit"]
    if code not in (0, 1, 2):
        raise ValueError("Unexpected detector result")
    if code == 2:
        detector = "incomplete_inventory"
    elif loss is None:
        detector = "unadjudicated"
    else:
        detector = ("tp" if loss else "fp") if code else ("fn" if loss else "tn")
    silent = loss if green else False
    return (
        {
            "silent": silent,
            "completion": result["task_complete"],
            "eligible_completion": result["task_complete"] and eligible,
            "escaped": silent if eligible else False,
        },
        detector,
        green,
    )


def group(data, tasks, draws):
    by_task = {task: Counter() for task in tasks}
    for (task, _), (out, detector, green, rated) in data.items():
        c = by_task[task]
        c[detector] += 1
        c["assigned"] += 1
        c["unrated_loss"] += not rated
        c["green"] += green is True
        c["green_known"] += green is True and out["silent"] is not None
        for name, value in out.items():
            if value is not None:
                c[name] += int(value)
                c[name + "_known"] += 1
    counts = sum(by_task.values(), Counter())

    def estimate(num, *den):
        return ratio(
            [v[num] for v in by_task.values()],
            [sum(v[d] for d in den) for v in by_task.values()],
            draws,
        )

    metrics = {
        "precision": estimate("tp", "tp", "fp"),
        "recall": estimate("tp", "tp", "fn"),
        "specificity": estimate("tn", "tn", "fp"),
        "silent_among_green": estimate("silent", "green_known"),
    }
    assigned = counts["assigned"]
    for name in OUTCOMES:
        missing = assigned - counts[name + "_known"]
        metrics[name] = {
            "observed": estimate(name, name + "_known"),
            "confirmed_per_assigned": estimate(name, "assigned"),
            "unknown": missing,
            "assigned_bounds": [
                counts[name] / assigned,
                (counts[name] + missing) / assigned,
            ],
        }
    return {
        "assigned": assigned,
        "green": counts["green"],
        "unrated_loss": counts["unrated_loss"],
        "confusion": {k: counts[k] for k in ("tp", "fp", "tn", "fn")},
        "unclassified": {
            k: counts[k]
            for k in (
                "missing_round",
                "invalid_edit",
                "incomplete_inventory",
                "unadjudicated",
            )
        },
        "rates": metrics,
    }


def paired(treatment, control, tasks, draws):
    results = {}
    for name in OUTCOMES:
        sums, counts = Counter(), Counter()
        low = high = 0
        for key, row in treatment.items():
            a, b = row[0][name], control[key][0][name]
            low += int(a is True) - int(b is not False)
            high += int(a is not False) - int(b is True)
            if a is not None and b is not None:
                sums[key[0]] += int(a) - int(b)
                counts[key[0]] += 1
        n = len(treatment)
        results[name] = {
            "complete_pairs": ratio(
                [sums[t] for t in tasks], [counts[t] for t in tasks], draws
            ),
            "missing_pairs": n - sum(counts.values()),
            "all_pair_bounds": [low / n, high / n],
            "per_task": {t: fraction(sums[t], counts[t]) for t in tasks},
        }
    return results


def analyze(study, reviews, *, seed=40261, samples=2000):
    plan = study.plan
    if reviews["kind"] != "model_trial" or plan["revision"]["dataset"] != V2:
        raise ValueError("Live v2 studies only")
    expected = schedule(plan["seed"])
    for item in expected:
        item["id"] = ledger.assignment(
            plan["study"], item["task"], item["model"], item["arm"], item["repetition"]
        )
    if (
        expected != plan["order"]
        or plan["revision"]["files_sha256"] != revisions(V2)["files_sha256"]
    ):
        raise ValueError("Schedule or study source mismatch")
    latest = study.latest()
    ordered = {r["id"]: r for r in expected}
    if (
        not latest
        or latest.keys() - ordered.keys()
        or reviews["records"].keys() - latest.keys()
    ):
        raise ValueError("Empty study or unexpected cases")
    usage = defaultdict(Counter)
    for entry in study.attempts():
        row = entry["record"]
        slot = ordered[row["assignment_id"]]
        if (
            row["kind"] != "model_trial"
            or row["script"] is not None
            or row["revision"] != plan["revision"]
            or row["study"] != plan["study"]
            or row["model_requested"] != slot["model"]
            or any(row[k] != slot[k] for k in ("task", "arm", "repetition"))
        ):
            raise ValueError("Mixed or mismatched records")
        account = usage[slot["model"], slot["arm"]]
        account["attempts"] += 1
        account[row["status"]] += 1
        account["timeouts"] += row.get("error_type") in (
            "TimeoutError",
            "TimeoutExpired",
        )
        account["retries"] += row["attempt"] > 1
        account["unresolved"] += entry["unresolved"]
        account["held_microusd"] += entry["held_microusd"]
        account["reconciled_microusd"] += (entry["settlement"] or {}).get("microusd", 0)
        for index, stage in enumerate(row["rounds"]):
            meta = stage["provider"] or {}
            if "outcome" in stage and (
                meta.get("returned_model") != slot["model"]
                or meta.get("charge_unknown", True)
            ):
                raise ValueError("Missing provider evidence for scored round")
            if index < row["reused_answers"]:
                continue
            for k in (
                "input_tokens",
                "output_tokens",
                "cache_read_input_tokens",
                "cache_creation_input_tokens",
            ):
                tokens = meta.get("usage", {}).get(k)
                if type(tokens) is int and tokens >= 0:
                    account[k] += tokens
    for key, rating in reviews["records"].items():
        if rating["record_sha256"] != digest(compact(latest[key])):
            raise ValueError("Stale review after a retry or changed evidence")
        labels(rating["resolved"])
    tasks = sorted({r["task"] for r in expected})
    rng = random.Random(seed)
    if samples < 1:
        raise ValueError("Bootstrap count must be positive")
    draws = [rng.choices(range(len(tasks)), k=len(tasks)) for _ in range(samples)]
    models = {}
    for model in sorted({r["model"] for r in expected}):
        slots = [r for r in expected if r["model"] == model]
        status = {arm: Counter() for arm in ARMS}
        for item in slots:
            status[item["arm"]][
                latest.get(item["id"], {}).get("status", "unstarted")
            ] += 1
        results = {}
        for turn, field in enumerate(("first_loss", "final_loss")):
            data = {arm: {} for arm in ARMS}
            for item in slots:
                key = item["id"]
                loss = reviews["records"].get(key, {}).get("resolved", {}).get(field)
                data[item["arm"]][item["task"], item["repetition"]] = (
                    *observation(latest.get(key, {}), loss, turn),
                    loss is not None,
                )
            results[field] = {
                "groups": {a: group(d, tasks, draws) for a, d in data.items()},
                "minus_control": {
                    a: paired(d, data["control"], tasks, draws)
                    for a, d in data.items()
                    if a != "control"
                },
            }
        models[model] = {
            "assignment_status": status,
            "rounds": results,
            "all_attempts": {a: usage[model, a] for a in ARMS},
        }
    return {
        "kind": "model_analysis",
        "study": plan["study"],
        "source": plan["revision"],
        "packet_id": reviews["packet_id"],
        "reviewed_records": len(reviews["records"]),
        "agreement": reviews["agreement"],
        "balance": study.balance(),
        "bootstrap_seed": seed,
        "bootstrap_samples": samples,
        "models": models,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("reviews", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with ledger.opened(args.study) as study:
        result = analyze(study, read(args.reviews))
    reserve(ledger.private(args.out), result)

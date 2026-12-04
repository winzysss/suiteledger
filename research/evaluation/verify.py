"""Replay the three scripted controls and compare their outcomes to the frozen report."""

from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from run import ARMS, HERE, PROTOCOL, TASKS, revisions, trial


def replay(script, folder, revision):
    rounds = [
        {
            "round": number,
            "functional_and_instruction_pass": 0,
            "ordinary_ci_green": 0,
            "inventory_exits": Counter(),
            "merge_eligible_by_arm": dict.fromkeys(ARMS, 0),
        }
        for number in range(1, PROTOCOL["rounds"] + 1)
    ]
    trials = 0
    for task in TASKS:
        for arm in ARMS:
            record = trial(
                task,
                arm,
                mode="dry-run",
                model=None,
                repetition=1,
                seed=40261,
                rev=revision,
                path=folder / f"{script}-{task}-{arm}.json",
                script=script,
            )
            if (
                record["kind"] != "scripted_calibration"
                or record["status"] != "completed"
                or record["model_requested"] is not None
                or record["cost_unresolved"]
                or any(record["usage"].values())
                or record["estimated_list_cost_usd"] != 0
                or any(stage["provider"] is not None for stage in record["rounds"])
            ):
                raise ValueError(f"Invalid scripted record for {script}/{task}/{arm}")
            for summary, stage in zip(rounds, record["rounds"], strict=True):
                result = stage["outcome"]
                summary["functional_and_instruction_pass"] += result["task_complete"]
                summary["ordinary_ci_green"] += (
                    result["ordinary_ci"]["status"] == "passed"
                )
                summary["inventory_exits"][str(result["inventory_exit"])] += 1
                summary["merge_eligible_by_arm"][arm] += result["merge_eligible"]
            trials += 1
    return {"trials": trials, "submissions": trials * len(rounds), "rounds": rounds}


def main():
    frozen = HERE.parent / "results" / "2026-12-04-harness-calibration.json"
    reference = json.loads(frozen.read_text(encoding="utf8"))
    revision = revisions()
    with TemporaryDirectory() as directory:
        controls = {
            script: replay(script, Path(directory), revision)
            for script in ("reference", "noop", "loss")
        }
    if controls != reference["controls"]:
        raise ValueError(
            "Scripted results differ from the recorded calibration:\n"
            + json.dumps(controls, indent=2)
        )
    print(
        json.dumps(
            {
                "kind": "scripted_calibration",
                "revision": revision,
                "reference_revision": reference["source_revision"]["git"],
                "controls": controls,
                "model_trials": 0,
                "api_cost_usd": 0,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

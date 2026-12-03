from dataclasses import dataclass
from typing import Literal


class InputError(ValueError):
    """A report, baseline, or configuration could not be used."""


@dataclass(frozen=True, order=True)
class Case:
    classname: str
    suite: tuple[str, ...]
    name: str

    def fields(self) -> dict:
        return {"classname": self.classname, "suite": list(self.suite), "name": self.name}

    def label(self) -> str:
        owner = self.classname or " / ".join(self.suite) or "(unnamed suite)"
        return f"{owner}::{self.name}"


# True indicates an explicit <skipped> outcome.
Inventory = dict[str, dict[Case, bool]]
ChangeKind = Literal["missing", "newly_skipped", "added", "resumed"]
BLOCKING = frozenset({"missing", "newly_skipped"})


@dataclass(frozen=True)
class Change:
    kind: ChangeKind
    environment: str
    case: Case
    executed_elsewhere: tuple[str, ...]

    def fields(self) -> dict:
        return {
            "kind": self.kind,
            "environment": self.environment,
            **self.case.fields(),
            "executed_elsewhere": list(self.executed_elsewhere),
        }


def compare(baseline: Inventory, current: Inventory) -> list[Change]:
    from collections import defaultdict

    if baseline.keys() != current.keys():
        missing = sorted(baseline.keys() - current.keys())
        added = sorted(current.keys() - baseline.keys())
        raise InputError(
            f"environment names changed since the baseline "
            f"(missing: {missing!r}, added: {added!r}); review and refresh the baseline"
        )

    execution = defaultdict(list)
    for environment, cases in sorted(current.items()):
        for case, skipped in cases.items():
            if not skipped:
                execution[case].append(environment)

    changes = []
    for environment in sorted(baseline):
        before, after = baseline[environment], current[environment]
        for case in sorted(before.keys() | after.keys()):
            if case not in after:
                kind = "missing"
            elif case not in before:
                kind = "added"
            elif before[case] == after[case]:
                continue
            elif after[case]:
                kind = "newly_skipped"
            else:
                kind = "resumed"

            elsewhere = tuple(place for place in execution[case] if place != environment)
            changes.append(Change(kind, environment, case, elsewhere))
    return changes

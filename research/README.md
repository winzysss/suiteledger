# Evaluating Silent Test Execution Regressions in AI Coding Agents

Does a coding agent completing a maintenance task unintentionally reduce the set of tests that run while ordinary CI stays green? Can feedback or a reviewed merge gate reduce that risk? This directory contains a detector calibration, a performance benchmark and a proposed model experiment.

The [agent evaluation harness](evaluation/README.md) adds 40 synthetic SQLite maintenance tasks and four frozen arms. Its scripted trials exercise the measurement and review pipeline. The [proposal](proposal.md) and [budget](budget.md) describe the pending model experiment.

The [December 4 calibration](results/2026-12-04-harness-calibration.json) records 480 scripted trials, three control behaviors, the exact source revision and independent functional outcomes. Its model-trial count is zero.

## Start here

- [Try an offline edit and a repair](evaluation/README.md#an-offline-experiment)
- [Compare the original checks with the v2 holdout](evaluation/README.md#versioned-judge)
- [Run an approved study and resume after interruption](evaluation/README.md#approved-model-collection)
- [Merge blinded ratings and calculate paired risk differences](evaluation/README.md#independent-review-and-analysis)
- [Read the separate Python expansion plan](methodology.md#separate-python-extension)

The current editing tasks are synthetic SQLite projects. The two profiles use the same engine. The v2 results have a twelve-check definition of completion. The archived v1 calibration uses four checks. No real agent reliability estimate or independent reviewer data is available.

## Reproduce the calibration

From a checkout with Python 3.11 or later:

```sh
python -m pip install . pytest==9.2.0
python research/pilot.py > pilot.json
python research/benchmark.py > benchmark.json
```

The pilot creates isolated temporary projects, runs pytest for each, then runs the installed SuiteLedger CLI. Each scenario specifies its expected findings independently of the comparison. See the [pinned three-runner execution](https://github.com/winzysss/suiteledger/actions/runs/47096261482) and [archived JSON](results). Dataset, runner versions, model, tokens and dollar cost are recorded. No model participated.

| Predeclared edit | Runner | What the comparison returned | How to interpret it |
| --- | --- | --- | --- |
| No change | Pass | Clean | Expected behavior |
| Filter one test | Pass | Missing | Unintended execution loss |
| Add a skip | Pass | Newly skipped | Unintended execution loss |
| Delete a required case | Pass | Missing | Unintended execution loss |
| Retire an obsolete case intentionally | Pass | Missing | Maintainer review needed |
| Rename one case | Pass | Missing and added | Identity changed, semantics need review |
| Weaken an assertion | Pass | Clean | Execution evidence cannot measure assertion strength |

Against *unintended execution loss*, treating any blocking comparison as a positive gives TP=3, FP=2, TN=2 and FN=0 on each runner. These are the same seven constructed examples repeated on three operating systems. They establish behavior on the selected inputs. Agent error rates, population frequencies and treatment effects remain unmeasured.

## Performance

One environment, one omitted test, and one measured pass per size with Python allocation tracing enabled. Timings include reading XML, loading a baseline, computing differences and rendering offline HTML. Input creation and interpreter startup are excluded. The JSON separates all stages; `peak_python_bytes` measures traced Python allocations. An HTML report with one change is cheap even when its baseline is large. Outputs with many changes require a separate test.

| Runner | 100,000 baseline identities, seconds | Peak traced memory |
| --- | ---: | ---: |
| GitHub-hosted Ubuntu | 4.70 | 70.4 MiB |
| GitHub-hosted Windows | 4.53 | 70.4 MiB |
| GitHub-hosted macOS | 8.45 | 70.4 MiB |

The same Windows workstation (Core i5-12500H, 15.75 GiB RAM, CPython 3.12.10) took 7.76 s on the original checkout and 8.32 s with the parser correction at 100,000 identities. One run per revision cannot establish a speed difference. Per-size measurements for 100, 1,000, 10,000 and 100,000 identities are archived alongside the pilot results. [Experimental design and metric definitions](methodology.md)

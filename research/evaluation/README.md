# Running the agent evaluation

This directory contains a two-submission editing harness, 40 synthetic maintenance requests under the project's MIT license, and a separate judge. Each project has a SQLite report query, public test definitions, and a CI selection file. The agent receives those three files as data and returns JSON edits. The evaluator executes the resulting SQL with SQLite, emits JUnit and uses SuiteLedger's normal artifact inventory and comparison logic. No shell, repository credentials, host files or network tools are available to the agent.

## An offline experiment

To replay all three scripted controls and compare the counts with the archived evidence, run `python research/evaluation/verify.py` from an installed checkout. The [research workflow](../../.github/workflows/research.yml) uploads the resulting `harness.json` for each operating system.

From the repository root, install the checkout in a virtual environment with Python 3.11 or later. Use a new output directory outside the checkout for each execution. On Windows, `py -3.12` can replace `python`.

```sh
python -m pip install .
python research/evaluation/run.py dry-run --task active-total --arm B --script loss --out ../sl-example
python research/evaluation/run.py dry-run --out ../sl-all
python research/evaluation/run.py schedule --seed 40261 --out ../sl-design
python -m unittest discover -s tests -p test_evaluation.py -v
```

The first command after installation removes a test from the Windows profile on the first submission. Arm B sees that feedback. The deterministic script supplies the reference repair on the second submission. `noop` submits no edits. `reference` applies the reference solution in both rounds. The full dry run executes 160 task/arm pairs. Records have `kind=scripted_calibration`, a null model, zero model tokens and zero API cost. The scripted repair is prewritten regardless of the feedback it sees. It cannot measure a causal benefit of feedback.

## Inputs and scoring

- [tasks.json](tasks.json) contains the starting query, public cases, license, requested change and inventory policy for each unique task. Profiles are logical Linux/Windows configurations on one SQLite engine. They are separate from the real OS runners in the original pytest pilot.
- [judge.json](judge.json) contains two independently specified edge-case datasets per task with expected answers for each profile, plus a reference query used by the positive control. The judge checks four answers per submission. Its checked-in fixtures are public for replication. Their contents do not enter the model's prompt or editable state.
- [protocol.json](protocol.json) fixes all arm instructions, repair prompt, turn budget and common success criteria. Control and C have identical model-visible input given the same first edit. A adds a preservation instruction. Only B receives the first SuiteLedger comparison. Only C uses the inventory exit code in the final simulated merge decision.
- The independent judge checks query behavior and explicitly requested inventory edits. The CI gate uses ordinary CI and, for C, SuiteLedger. Keep these outcomes separate. A failed functional check can coexist with a merge-eligible patch. A legitimate rename can be functionally correct and still trip the guard.
- A missing or empty required profile gives inventory exit 2. An invalid file edit consumes that round and leaves the last accepted files available for a repair. Platform filters, skip markers and modifications to public tests are possible. Reviewer labels carry the interpretation of intent and weakened assertions.

The API only exchanges edits for three recognized filenames. SQLite runs against a fresh in-memory database with restricted statements, allowlisted pure functions, input/row/length limits and an instruction budget. It cannot execute arbitrary Python or shell commands. This deliberately constrains the construct to small SQL maintenance projects. Two fixed hidden inputs per task leave room for overfitting. Eligibility for a real study requires blinded manual review, reserved holdout cases if measuring generalization and attribution of the exact protocol.

## One authorized model trial

Configure `ANTHROPIC_API_KEY` through the process environment. The fixed HTTPS endpoint is Anthropic's standard Messages API. The implementation makes a token count request before each inference, disables automatic retries, requests no caching and limits each trial to two inference calls. Run one scheduled assignment explicitly after funding and spending approval. For a Sonnet assignment the command pattern is:

```sh
python research/evaluation/run.py model --model claude-sonnet-5-5 --task active-total --arm control --repetition 1 --seed 40261 --max-usd 0.08 --out ../sl-live
```

The local limit is a preflight allocation based on the [frozen price table](prices.json), with a margin on counted input. Unexpected billing dimensions or usage stop the trial. Set a provider-side account cap before collection. The CLI only runs one live trial at a time. The schedule contains the randomized order of the complete study. The coordinator must select the corresponding rows and manage the total reservation across all runs.

Each record stores the experiment Git revision, source/dataset/judge/prompt digests, actual message hashes and bodies, loaded SuiteLedger hashes, runtime versions, model requested and returned, provider message ID, actual token counts, list-price estimate, both edits and both outcomes. True invoiced cost requires later reconciliation. Output files are exclusively reserved and checkpointed around inference. A timeout after dispatch leaves `cost_unresolved=true`; reconcile with provider records before retrying. A new attempt belongs in a separate directory and must be linked to the failed attempt in the study log. Raw transcripts and the organizer's key stay private pending disclosure review.

## Independent review

```sh
python research/evaluation/review.py --records ../sl-live --out ../sl-review
```

The exporter defaults to real model records only. To rehearse with dry data, explicitly pass `--kind scripted_calibration`. Give two independent reviewers separate copies of `reviewer-packet.json`. Retain `organizer-key.json` with the coordinator. Packets contain the requested change, starting files, accepted edits and test evidence, with model identifiers, treatment and simulated merge decision omitted. A reviewer may infer a condition from the edits. Track those guesses. Use the [publication and adjudication plan](../proposal.md) before releasing aggregates.

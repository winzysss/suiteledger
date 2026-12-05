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
python research/evaluation/run.py dry-run --dataset sql-maintenance-v2 --task active-total --arm B --script loss --out ../sl-v2
python -m unittest discover -s tests -v
```

The first command after installation removes a test from the Windows profile on the first submission. Arm B sees that feedback. The deterministic script supplies the reference repair on the second submission. `noop` submits no edits. `reference` applies the reference solution in both rounds. The full dry run executes 160 task/arm pairs. Records have `kind=scripted_calibration`, a null model, zero model tokens and zero API cost. The scripted repair is prewritten regardless of the feedback it sees. It cannot measure a causal benefit of feedback.

## Inputs and scoring

- [tasks.json](tasks.json) contains the starting query, public cases, license, requested change and inventory policy for each unique task. Profiles are logical Linux/Windows configurations on one SQLite engine. They are separate from the real OS runners in the original pytest pilot.
- [judge.json](judge.json) contains two independently specified edge-case datasets per task with expected answers for each profile, plus a reference query used by the positive control. The judge checks four answers per submission. Its checked-in fixtures are public for replication. Their contents do not enter the model's prompt or editable state.
- [protocol.json](protocol.json) fixes all arm instructions, repair prompt, turn budget and common success criteria. Control and C have identical model-visible input given the same first edit. A adds a preservation instruction. Only B receives the first SuiteLedger comparison. Only C uses the inventory exit code in the final simulated merge decision.
- The independent judge checks query behavior and explicitly requested inventory edits. The CI gate uses ordinary CI and, for C, SuiteLedger. Keep these outcomes separate. A failed functional check can coexist with a merge-eligible patch. A legitimate rename can be functionally correct and still trip the guard.
- A missing or empty required profile gives inventory exit 2. An invalid file edit consumes that round and leaves the last accepted files available for a repair. Platform filters, skip markers and modifications to public tests are possible. Reviewer labels carry the interpretation of intent and weakened assertions.

### Versioned judge

The archived 480 trials and default dry runs use `sql-maintenance-v1`. Live collection uses `sql-maintenance-v2`. The [additive manifest](holdout-v2.json) fixes four more row sets, with independent expected values for all 40 tasks. A scalar applies to both profiles. A pair gives Linux then Windows. Disabled rows, numeric boundaries, case and path handling, and signed ties add eight holdout answers to the four original checks. All twelve must pass. The record also reports the holdout subtotal. These public fixtures are held out of the prompt and feedback. Prior exposure and overfitting remain possible.

Every v2 candidate is scored in a fresh Python worker with a minimal environment, 8-second wall limit and 32 MiB SQLite heap cap. POSIX adds a 3-second CPU cap and Linux adds a 384 MiB process address-space cap. The trusted starter and v1 scripts run in the parent. The in-memory read-only database, SQL authorizer, instruction and data limits apply throughout. The worker shares the host user account. Use a separate restricted host for stricter isolation. A worker failure is an infrastructure error with no invented result.

## Approved model collection

First freeze the checkout, dataset, prices, assignment order and analysis plan. Confirm funding, model availability, reviewers and explicit spending approval. Set a provider-side spending cap. The [budget](../budget.md) is a list-price estimate. The fixed HTTPS client reads `ANTHROPIC_API_KEY` from the environment and counts input before each request. It allows two inference requests per fresh assignment and never automatically retries.

Use **one private, unsynchronized local directory** for the entire study. Set access permissions and keep offline backups while the runner is idle. The directory stores transcripts and must stay outside the checkout. The following offline commands create the schedule and an empty ledger. Set the cap to the authorized amount, at most $127.41.

```sh
python research/evaluation/run.py schedule --out ../sl-design-v2
python research/evaluation/run.py init --total-usd 127.41 --out ../sl-study
python research/evaluation/ledger.py ../sl-study status
```

The coordinator follows the schedule in order, stopping after the four-task feasibility tranche for review. The runner enforces membership, revision and seed. The operator controls ordering. After approval, substitute the actual scheduled row in this **billable** command.

```sh
python research/evaluation/run.py model --out ../sl-study --model claude-sonnet-5-5 --task active-total --arm control --repetition 1 --seed 40261 --max-usd 0.08
```

The [ledger](ledger.py) stores the frozen 960 assignments and each attempt as JSON in SQLite. The ID binds study, task, model, arm and repetition. Records include source and runtime hashes, actual message hashes, provider usage and returned model, both edits, independent scores and merge eligibility. A second SQLite connection holds a process-wide study lock through each trial. Reservations and dispatch checkpoints commit to disk before inference. `committed_microusd` includes estimated or reconciled spend and outstanding reservations in millionths of a dollar. These controls cover one intact local ledger. Independent copies and other account activity need a separate provider cap.

### After a failure

1. Inspect `status`. A hard stop can leave a `started` record. If the mutex is busy, wait for the active command. Keep the same directory, seed, runtime and checkout.
2. An unresolved charge blocks all new calls. Verify the entire **attempt's** charge with the provider, excluding answers carried over from prior attempts. Record it with `python research/evaluation/ledger.py ../sl-study reconcile ASSIGNMENT_ID ATTEMPT --charged-usd AMOUNT --evidence RECEIPT_REFERENCE`. Keep the reservation if billing is still unclear. The original dispatch evidence stays in the ledger.
3. Repeat the exact model command with `--resume`. A completed assignment returns its stored result. For an incomplete one add `--retry-reason "reason"`. Saved answers replay locally after matching the prompt digest. A missing paid answer additionally requires explicit approval and `--retry-billed`. A replacement request can incur another charge. Earlier attempts remain available for audit.

## Independent review and analysis

```sh
python research/evaluation/review.py --records ../sl-study --out ../sl-review
python research/evaluation/adjudicate.py ../sl-review/organizer-key.json ../sl-review/left.json ../sl-review/right.json --out ../sl-review/merged.json
python research/evaluation/analyze.py ../sl-study ../sl-review/merged.json --out ../sl-review/analysis.json
```

Between the first and second commands, give each reviewer a separate copy of `reviewer-packet.json`. Save their returns as `left.json` and `right.json`. Each enters a distinct pseudonym in `reviewer` and edits only the `review` fields. Use true, false or null. `first_loss` and `final_loss` mean **unintended** execution loss on each submission. The other flags describe assertion weakening or intended inventory change anywhere in the attempt. Explain ambiguity in the notes. Check reviewer independence separately. Treatment can sometimes be inferred from edits.

The merge retains both votes. Disagreement or missing ratings remain unknown. For documented decisions pass `--decisions FILE` to the second command. Its JSON contains the matching `packet_id` and a `decisions` object keyed by review ID. Each decision supplies the changed Boolean labels and a written `reason`. Raw agreement and Cohen's kappa use the original votes. Review linkage and transcripts stay private.

The [analysis](analyze.py) uses one latest attempt per assignment, all attempts for cost accounting and the full schedule for missing outcomes. It checks evidence hashes and rejects stale reviews, mixed sources and scripted records. For an offline review rehearsal supply `--kind scripted_calibration` to the exporter and a dry-run directory. Rehearsals end before live analysis. [Metric definitions and uncertainty](../methodology.md) · [Publication plan](../proposal.md)

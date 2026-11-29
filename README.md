# SuiteLedger

SuiteLedger catches tests that silently stop running on one CI platform. It uses JUnit XML from existing jobs and a reviewed baseline checked into Git.

A change moves tests between Linux shards while a discovery filter drops `test_lock_release` on Windows. Linux still exercises the test and the Windows job can finish successfully. SuiteLedger accepts the Linux reshuffle and identifies the Windows gap, including where the test still ran.

## Try it

Install from this checkout with Python 3.11 or later. SuiteLedger has no runtime dependencies.

```sh
python -m pip install .
suiteledger check --config examples/current/suiteledger.toml --baseline examples/expected.json
```

```text
SuiteLedger: 2 blocking changes, 3 total changes
  newly_skipped [windows] test_storage::test_atomic_write (executed in: linux)
  missing [windows] test_storage::test_lock_release (executed in: linux)
  added [windows] test_storage::test_readonly
```

The example exits with code 1. Checking `examples/baseline/suiteledger.toml` against the same baseline exits with code 0. These example reports use synthetic XML.

## Protect a CI matrix

Give each platform or runtime a stable environment name. Set up each expected shard to save or upload its JUnit XML under a unique path. Use the same environment name for equivalent shards so tests can move between them without a baseline update.

```toml
schema = 1

[environments.linux.shards]
one = ["junit/linux-1/**/*.xml"]
two = ["junit/linux-2/**/*.xml"]

[environments.windows.shards]
one = ["junit/windows-1/**/*.xml"]
```

Patterns are relative to the TOML file and use forward slashes. Every pattern must match an XML file and every shard must contain at least one test in total. A report can belong to only one shard. Within a shard, overlapping globs are deduplicated.

Download reports from a known-good run, take the first snapshot, and commit it alongside the TOML. Run `check` after collecting fresh artifacts for each pull request.

```sh
suiteledger snapshot --config suiteledger.toml --out suite-baseline.json
suiteledger check --config suiteledger.toml --baseline suite-baseline.json --format json
```

Use `--format markdown` for CI summaries. With GitHub Actions and Bash, `suiteledger check --config suiteledger.toml --baseline suite-baseline.json --format markdown >> "$GITHUB_STEP_SUMMARY"` preserves the gate's exit status. Keep the runner's normal pass/fail check as well. See [the CI integration guide](docs/ci.md) for an artifact layout and workflow.

When a PR intentionally removes tests or introduces new platform coverage, regenerate the baseline from a successful run, inspect the diff, and review the change like a test change. Update the baseline after adding tests to keep tracking their coverage. Adding or renaming an environment requires a reviewed baseline update.

| Exit | Meaning |
| --- | --- |
| 0 | Snapshot written or no missing/newly skipped tests |
| 1 | At least one expected test went missing or became skipped |
| 2 | Invalid invocation, invalid inputs, or incomplete shard evidence |

## What counts as a test

- Inside each environment the key is `classname` plus `name`. If `classname` is absent or empty, the tool uses the enclosing suite names and `name`. Parameter strings are preserved.
- Duplicate keys within one environment make the run ambiguous and exit with code 2. If an XML producer emits separate rows for retries, configure it to export one final row per test.
- A test with a `<skipped>` child is skipped. Failures and errors are recorded as executed for the coverage check. A run marked as executed can still fail the test runner.
- Nested suites and namespaced XML are accepted. DTDs are rejected. Each XML file is limited to 32 MiB and 128 levels of nesting. SuiteLedger reads test identities and skip markers without copying test logs or failure messages into its outputs.
- Report identity must be stable between runs, including across environments if you want cross-platform evidence. Keep runner reporting settings consistent and review baseline diffs after changing how tests are named.

The JSON baseline and JSON findings each have a `schema` field set to `1`. Findings list the environment, test identity, change kind, and environments where the identity still executed.

MIT licensed. See [Contributing](CONTRIBUTING.md) to report a runner format or propose a change.

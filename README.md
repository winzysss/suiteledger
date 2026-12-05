# SuiteLedger

[![CI](https://github.com/winzysss/suiteledger/actions/workflows/ci.yml/badge.svg)](https://github.com/winzysss/suiteledger/actions/workflows/ci.yml)
[![Cross-platform demo](https://github.com/winzysss/suiteledger/actions/workflows/demo.yml/badge.svg)](https://github.com/winzysss/suiteledger/actions/workflows/demo.yml)
[![Release](https://img.shields.io/github/v/release/winzysss/suiteledger)](https://github.com/winzysss/suiteledger/releases/latest)

**Your CI passed. But did all your tests actually run?**

SuiteLedger is a GitHub Action and Python CLI for finding missing or newly skipped tests in JUnit XML. It compares each platform's CI reports to a reviewed baseline, even when tests move between shards. Line coverage measures the code exercised by a run. SuiteLedger checks which expected tests supplied that evidence.

| Job | Tests that ran | What CI reports |
| --- | --- | --- |
| Linux | Writes a file, opens an empty file | Pass |
| Windows | Writes a file | Pass |
| SuiteLedger | **Opening an empty file went missing on Windows. It still ran on Linux.** | **Fail** |

[Try the interactive report](https://winzysss.github.io/suiteledger/). Search for `test_empty_file` or filter by Windows to see the missing test. The report comes from a [real Linux and Windows workflow run](https://github.com/winzysss/suiteledger/actions/runs/47089895614).

[SuiteLedger on GitHub Marketplace](https://github.com/marketplace/actions/suiteledger-test-coverage)

## Try the offline demo

On Windows x64, download and extract [SuiteLedger-windows-x64.zip](https://github.com/winzysss/suiteledger/releases/download/v0.5.0/SuiteLedger-windows-x64.zip) and double-click the executable. It opens a console and shows the missing-test example using bundled sample JUnit data. It requires no Python installation.

After installing the Python wheel, run the same example with `suiteledger demo`. To use the portable executable from PowerShell, pass a subcommand such as `./SuiteLedger-windows-x64.exe check --help`.

## Add it to GitHub Actions

1. Collect JUnit XML from a complete, known-good CI run under `junit/`, keeping one `junit-ENVIRONMENT-SHARD` directory per artifact. See the [CI guide](docs/ci.md) for a download command and example layout.
2. [Install SuiteLedger](#run-locally), then run `suiteledger init --report-root junit` from your checkout. Check that every expected environment and shard is represented, then commit both generated files in `.suiteledger/`.
3. Download future runs into the same layout and add this step to the aggregation job. It writes findings to the job summary and fails if an expected test goes missing or becomes skipped.

```yaml
- uses: winzysss/suiteledger@v0.5.0
  with:
    config: .suiteledger/suiteledger.toml
    baseline: .suiteledger/suite-baseline.json
    report-root: junit
```

Add `report-only: 'true'` to try the action without failing the step for missing or newly skipped tests. The action still records exit code `1` in its output and fails for invalid evidence. Set `html-report: suiteledger.html` to save a standalone report with environment counts, test search, and filters. The [CI guide](docs/ci.md#start-in-report-only-mode) shows how to attach it to a workflow run.

## Run locally

Install the wheel with Python 3.11 or later. SuiteLedger has no runtime dependencies.

```sh
python -m pip install https://github.com/winzysss/suiteledger/releases/download/v0.5.0/suiteledger-0.5.0-py3-none-any.whl
```

For the example below, run from a checkout of this repository.

```sh
suiteledger check --config examples/current/suiteledger.toml --baseline examples/expected.json
```

```text
SuiteLedger: 2 blocking changes, 3 total changes
  newly_skipped [windows] test_storage::test_atomic_write (executed in: linux)
  missing [windows] test_storage::test_lock_release (executed in: linux)
  added [windows] test_storage::test_readonly
```

Checking `examples/baseline/suiteledger.toml` with the same baseline produces exit code 0. These checked-in demo reports are synthetic. The linked workflow above generates its own reports.

| Exit | Meaning |
| --- | --- |
| 0 | Setup or snapshot written, or no missing or newly skipped tests |
| 1 | At least one expected test went missing or became skipped |
| 2 | Invalid invocation, invalid inputs, or incomplete shard evidence |

## What it checks

- Test identity is `classname` and `name`. When `classname` is empty it uses the suite names and `name` instead. Parameter strings are preserved.
- Every report pattern must match an XML file. Every configured shard must contain at least one test across its reports. A run with incomplete evidence lists the missing paths and empty shards in one check. Overlapping patterns within a shard are deduplicated.
- Duplicate test identities within one environment make the run ambiguous. A runner that emits each retry as a separate test row should export the final result for each test.
- SuiteLedger reads skip markers and test names. Failed assertions still count as tests that ran. Keep the runner’s own pass/fail check.
- Nested suites and namespaced XML are accepted. DTDs are rejected. Each XML file is limited to 32 MiB and 128 nesting levels.
- If you intentionally remove or add tests, regenerate the baseline, inspect the diff and review it alongside the test changes. Adding or renaming an environment also requires an updated baseline.

Use `--format json` for machine-readable findings, `--format markdown` for CI summaries, or `--format html --out suiteledger.html` for a searchable report that opens offline. Relative report patterns default to the config directory. Use `--report-root` when reports are collected elsewhere.

## Choosing a reporter or reviewing a pull request

Check the [reporter compatibility matrix](docs/frameworks.md) for tested versions, sample sizes and known limitations. Keep the base branch's inventory separate when [checking pull requests](docs/reviewing-baselines.md).

## Coding agent research

Try one [offline experiment](research/evaluation/README.md#an-offline-experiment) or read the [protocol and analysis](research/methodology.md). The [seven-scenario pilot](research/README.md) shows which test edits are visible in JUnit. The [separate evaluation harness](research/evaluation/README.md) pairs an execution check with independent functional tests on 40 synthetic SQLite maintenance tasks. Model and human-review results are pending. You can run it locally without a model account.

MIT licensed. [Report an issue](https://github.com/winzysss/suiteledger/issues) or see [how to contribute](CONTRIBUTING.md).

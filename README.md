# SuiteLedger

[![CI](https://github.com/winzysss/suiteledger/actions/workflows/ci.yml/badge.svg)](https://github.com/winzysss/suiteledger/actions/workflows/ci.yml)
[![Cross-platform demo](https://github.com/winzysss/suiteledger/actions/workflows/demo.yml/badge.svg)](https://github.com/winzysss/suiteledger/actions/workflows/demo.yml)
[![Release](https://img.shields.io/github/v/release/winzysss/suiteledger)](https://github.com/winzysss/suiteledger/releases/latest)

**A passing CI job can forget to run a test. SuiteLedger tells you which test and on which platform.**

| Job | Tests that ran | What CI reports |
| --- | --- | --- |
| Linux | Writes a file, opens an empty file | Pass |
| Windows | Writes a file | Pass |
| SuiteLedger | **Opening an empty file went missing on Windows. It still ran on Linux.** | **Fail** |

[See the live Windows and Linux demo](https://github.com/winzysss/suiteledger/actions/workflows/demo.yml). Each pytest job passes. The final job checks both the complete and filtered reports so you can see the difference in its summary.

[SuiteLedger on GitHub Marketplace](https://github.com/marketplace/actions/suiteledger-test-coverage)

## Try the offline demo

On Windows x64, download and extract [SuiteLedger-windows-x64.zip](https://github.com/winzysss/suiteledger/releases/download/v0.3.1/SuiteLedger-windows-x64.zip) and double-click the executable. It opens a console and shows the missing-test example using bundled sample JUnit data. It requires no Python installation.

After installing the Python wheel, run the same example with `suiteledger demo`. To use the portable executable from PowerShell, pass a subcommand such as `./SuiteLedger-windows-x64.exe check --help`.

## Add it to GitHub Actions

Download your JUnit XML artifacts from the test jobs, then add this step to the job that aggregates them. The action writes findings to the workflow summary and fails the step if test scope shrinks.

```yaml
- uses: winzysss/suiteledger@v0.3.1
  with:
    config: suiteledger.toml
    baseline: suite-baseline.json
    report-root: junit
```

Use a stable environment name for each operating system or runtime and a separate artifact for each shard. Tests can move between shards inside the same environment.

```toml
schema = 1

[environments.linux.shards]
one = ["junit-linux-1/**/*.xml"]
two = ["junit-linux-2/**/*.xml"]

[environments.windows.shards]
one = ["junit-windows-1/**/*.xml"]
```

Then create the baseline from a successful run and commit it alongside the TOML. See the [CI integration guide](docs/ci.md) for the complete setup, including how to bootstrap the baseline.

## Run locally

Install the wheel with Python 3.11 or later. SuiteLedger has no runtime dependencies.

```sh
python -m pip install https://github.com/winzysss/suiteledger/releases/download/v0.3.1/suiteledger-0.3.1-py3-none-any.whl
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
| 0 | Snapshot written or no missing or newly skipped tests |
| 1 | At least one expected test went missing or became skipped |
| 2 | Invalid invocation, invalid inputs, or incomplete shard evidence |

## What it checks

- Test identity is `classname` and `name`. When `classname` is empty it uses the suite names and `name` instead. Parameter strings are preserved.
- Every report pattern must match an XML file. Every configured shard must contain at least one test across its reports. A run with incomplete evidence lists the missing paths and empty shards in one check. Overlapping patterns within a shard are deduplicated.
- Duplicate test identities within one environment make the run ambiguous. A runner that emits each retry as a separate test row should export the final result for each test.
- SuiteLedger reads skip markers and test names. Failed assertions still count as tests that ran. Keep the runner’s own pass/fail check.
- Nested suites and namespaced XML are accepted. DTDs are rejected. Each XML file is limited to 32 MiB and 128 nesting levels.
- If you intentionally remove or add tests, regenerate the baseline, inspect the diff and review it alongside the test changes. Adding or renaming an environment also requires an updated baseline.

Use `--format json` for machine-readable findings or `--format markdown` for CI summaries. Relative report patterns default to the config directory. Use `--report-root` when reports are collected elsewhere.

MIT licensed. [Report an issue](https://github.com/winzysss/suiteledger/issues) or see [how to contribute](CONTRIBUTING.md).

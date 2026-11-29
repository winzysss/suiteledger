# Collecting JUnit XML in CI

Keep the output of each shard distinct. The test job can return normally as long as the aggregation job receives the reports even when a test fails.

| Runner | Example command for one unsharded job |
| --- | --- |
| pytest | `python -m pytest --junitxml=junit.xml` |
| Gradle | `gradle test` with XML under each module's `build/test-results/test/` |
| Maven Surefire | `mvn test` with XML under each module's `target/surefire-reports/` |

Add your runner's shard options in your existing workflow. Name each uploaded artifact after its environment and shard, such as `junit-linux-1`, `junit-linux-2`, and `junit-windows-1`. Set `if: ${{ !cancelled() }}` and `if-no-files-found: error` on the upload step so a failed runner can still provide evidence.

## Take a baseline

Gather a complete run in the directory layout below. Create `suiteledger.toml` at the root of your checkout.

```text
junit/
  junit-linux-1/junit.xml
  junit-linux-2/junit.xml
  junit-windows-1/junit.xml
```

```toml
schema = 1

[environments.linux.shards]
one = ["junit-linux-1/**/*.xml"]
two = ["junit-linux-2/**/*.xml"]

[environments.windows.shards]
one = ["junit-windows-1/**/*.xml"]
```

Install the release wheel using the [local installation command](../README.md#run-locally). Generate a baseline from the collected reports and commit the TOML and JSON files.

```sh
suiteledger snapshot --config suiteledger.toml --report-root junit --out suite-baseline.json
```

## Compare future runs

Add the following steps in the aggregation job after checking out your repository. Set `needs` to the IDs of the test jobs that upload reports.

```yaml
- uses: actions/download-artifact@37930b1c2abaa49bbe596cd826c3c89aef350131 # v7
  with:
    pattern: junit-*
    path: junit
- uses: winzysss/suiteledger@v0.3.0
  with:
    config: suiteledger.toml
    baseline: suite-baseline.json
    report-root: junit
```

The action exposes an `exit-code` output and writes findings to the job summary. Keep `merge-multiple` disabled so reports land under their separate artifact names. Use `if: ${{ !cancelled() }}` on the aggregation job if it should inspect evidence after a shard fails. Give each shard a fresh output directory so stale reports stay out of the check.

For a CI service that runs shell scripts, install the wheel and use the CLI directly.

```bash
suiteledger check --config suiteledger.toml --baseline suite-baseline.json --report-root junit --format markdown
```

Review changes to the baseline JSON and configuration like changes to the tests. The demo repo's [workflow](../.github/workflows/demo.yml) shows report upload, download, and both kinds of comparison.

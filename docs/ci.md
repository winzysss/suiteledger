# Collecting JUnit XML in CI

Use your test runner to write JUnit XML in each test job. Keep the output of each shard in its own artifact.

| Runner | Example command for one unsharded job |
| --- | --- |
| pytest | `python -m pytest --junitxml=junit.xml` |
| Gradle | `gradle test` with XML under each module's `build/test-results/test/` |
| Maven Surefire | `mvn test` with XML under each module's `target/surefire-reports/` |

For example, a Linux job with one shard can upload its pytest report this way. Use `junit-windows-1` for the equivalent Windows job. For sharded jobs, generate a unique artifact name using the matrix's environment and shard values.

```yaml
- uses: actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f # v6
  if: ${{ !cancelled() }}
  with:
    name: junit-linux-1
    path: junit.xml
    if-no-files-found: error
```

## Take a baseline

Choose a complete, known-good CI run. From a local checkout, use the GitHub CLI to download its artifacts. Replace `RUN_ID` with the number at the end of your workflow run URL. Use a fresh download directory for each run.

```sh
gh run download RUN_ID --pattern 'junit-*' --dir junit
```

The report root has one directory per artifact. The last hyphen separates the environment from the shard, so `junit-linux-py312-1` uses the environment `linux-py312` and the shard `1`. Use numeric shard labels for a consistent naming scheme.

For a single unsharded platform, one directory such as `junit-linux-1/` is enough. For two Linux shards and one Windows job, use the layout below. Each shard must run a disjoint subset of the environment's tests and upload under its own name. See the [runnable platform matrix](../.github/workflows/demo.yml) and the [configuration with two Linux shards](../examples/baseline/suiteledger.toml).

```text
junit/
  junit-linux-1/junit.xml
  junit-linux-2/junit.xml
  junit-windows-1/junit.xml
```

[Install SuiteLedger](../README.md#run-locally), then run:

```sh
suiteledger init --report-root junit
```

Review `.suiteledger/suiteledger.toml` and `.suiteledger/suite-baseline.json`. Check the generated configuration against your CI matrix. Initialization sees the artifact directories on disk, so a shard that never uploaded its directory cannot appear in the baseline. An empty or invalid report in a discovered shard makes initialization fail. Commit both generated files after review.

Use `--out-dir` to choose a different new directory. For custom artifact layouts, write a TOML configuration with one glob list per shard, as in the [example configuration](../examples/baseline/suiteledger.toml), then use `suiteledger snapshot --config suiteledger.toml --report-root junit --out suite-baseline.json`.

## Compare future runs

Add these steps to your aggregation job after checking out your repository. Set `needs` to the IDs of the test jobs that upload reports.

```yaml
- uses: actions/download-artifact@37930b1c2abaa49bbe596cd826c3c89aef350131 # v7
  with:
    pattern: junit-*
    path: junit
- uses: winzysss/suiteledger@v0.5.0
  with:
    config: .suiteledger/suiteledger.toml
    baseline: .suiteledger/suite-baseline.json
    report-root: junit
```

The action exposes an `exit-code` output and writes findings to the job summary. Keep `merge-multiple` disabled so reports land under their separate artifact names. Use `if: ${{ !cancelled() }}` on the aggregation job if it should check evidence after a shard fails.

### Start in report-only mode

Use report-only mode to see how the comparison behaves before making it a required check. The action records the same comparison exit code, adds a warning to the run, and keeps the step successful when expected tests go missing or become skipped. Invalid reports or a failed export still make the step fail.

```yaml
- uses: winzysss/suiteledger@v0.5.0
  id: suiteledger
  with:
    config: .suiteledger/suiteledger.toml
    baseline: .suiteledger/suite-baseline.json
    report-root: junit
    report-only: 'true'
    html-report: suiteledger.html
- uses: actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f # v6
  if: ${{ !cancelled() && (steps.suiteledger.outputs.exit-code == '0' || steps.suiteledger.outputs.exit-code == '1') }}
  with:
    name: suiteledger-report
    path: suiteledger.html
    if-no-files-found: error
```

Download the artifact and open the HTML in a browser. The report lists baseline, executed, and skipped test counts by environment. Filter the changes by environment, change type, or text. The standalone file includes test names, so share it with people who can see that test inventory.

Remove `report-only` once the baseline is reviewed and the comparison is ready to block merges. The action then fails for missing and newly skipped tests.

For pull requests, [compare against the target branch's trusted baseline](reviewing-baselines.md). The job summary is visible on the check without a write-enabled token.

### Run the CLI in other CI systems

For a shell-based CI job, install the wheel and use the CLI directly.

```sh
suiteledger check --config .suiteledger/suiteledger.toml --baseline .suiteledger/suite-baseline.json --report-root junit --format html --out suiteledger.html
```

When changes to the test matrix or inventory are intentional, update the configuration as needed and regenerate the baseline with `suiteledger snapshot` from a fresh, complete run. Review and commit the diff. The [live workflow](../.github/workflows/demo.yml) exercises report upload, initialization, and a comparison with a missing Windows test.

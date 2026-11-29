# Collecting JUnit XML in CI

Keep the output of each shard distinct. The test job can return normally as long as the aggregation job receives the reports even when a test fails.

| Runner | Example command for one unsharded job |
| --- | --- |
| pytest | `python -m pytest --junitxml=junit.xml` |
| Gradle | `gradle test` with XML under each module's `build/test-results/test/` |
| Maven Surefire | `mvn test` with XML under each module's `target/surefire-reports/` |

Add your runner's shard options in your existing workflow. Name each uploaded artifact after its environment and shard, such as `junit-linux-1`, `junit-linux-2`, and `junit-windows-1`. Run artifact upload after the test step with `if: ${{ !cancelled() }}` and `if-no-files-found: error` so test failures still leave evidence.

In the aggregation job, download those artifacts with `actions/download-artifact`. Set `pattern: junit-*` and `path: junit`. Keep `merge-multiple` disabled so downloaded reports land under their artifact names. Create a matching configuration in the repository root.

```toml
schema = 1

[environments.linux.shards]
one = ["junit/junit-linux-1/**/*.xml"]
two = ["junit/junit-linux-2/**/*.xml"]

[environments.windows.shards]
one = ["junit/junit-windows-1/**/*.xml"]
```

Install a reviewed SuiteLedger wheel in the aggregator. Set up Python 3.11 or later and run the following after the download step. Set `SUITELEDGER_WHEEL` to the path of your local wheel artifact.

```bash
python -m pip install --no-deps "$SUITELEDGER_WHEEL"
suiteledger check --config suiteledger.toml --baseline suite-baseline.json --format markdown >> "$GITHUB_STEP_SUMMARY"
```

Use `if: ${{ !cancelled() }}` on the aggregation job if it should inspect evidence even after a failed shard job. Keep each test job's normal exit status and review changes to the checked-in baseline. SuiteLedger treats report files as the record of what a job ran. Give each shard a fresh output directory or clean it before running tests so stale reports do not enter the comparison.

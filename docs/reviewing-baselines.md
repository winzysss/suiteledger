# Reviewing a baseline in pull requests

Start with a clean run from the trusted default branch. Compare the expected matrix in the workflow to the downloaded artifact directories, then run `suiteledger init --report-root junit`. An absent platform in that initial run cannot teach the tool that it should exist.

For a pull request, compare its JUnit evidence with the baseline **and configuration from the target commit**. Keep the test process on the pull request checkout. In a separate read-only aggregation job on `pull_request`, check out the trusted targets into another directory and point the published action at those files. Put this after the artifact download in the [integration example](ci.md).

```yaml
- uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803
  with:
    ref: ${{ github.event.pull_request.base.sha }}
    path: trusted-base
    persist-credentials: false
- uses: winzysss/suiteledger@19f7b057b3f14a31c940c020fd8789370ff321db # v0.5.0
  with:
    config: trusted-base/.suiteledger/suiteledger.toml
    baseline: trusted-base/.suiteledger/suite-baseline.json
    report-root: junit
```

Use a fresh aggregation job with only the trusted checkout and the downloaded XML. Give the workflow `contents: read` and read access to same-run artifacts as needed. Download artifacts from that workflow run only. Keep secrets out of jobs running fork code. Use the standard job summary to show findings. For a gate that must withstand changes to the workflow itself, enforce a trusted required workflow or ruleset outside the candidate's control. Test inventory alone cannot authenticate a report produced by candidate code.

A rename produces a removed identity and a new one. For intentional changes, review the before/after inventory with the reason, expected platforms and related code. Run the approved change on a complete trusted matrix before regenerating the baseline. Require review of CI/config/baseline paths by an actual maintainer through the repository's protection settings if that is part of your merge policy. Automatic baseline refresh would erase the evidence under review.

## Triage a failed check

| Finding | First thing to inspect |
| --- | --- |
| Missing on one OS | Compare that job's test selection arguments, discovery output and runner filters with the previous run. |
| Newly skipped | Look up the exact identity in the XML and check conditional markers and runner options on that platform. |
| Duplicate identity | Look for repeated final rows, overlapping shard assignments and unstable parameter names. Keep one definitive outcome per identity and environment. |
| Missing artifact, empty shard or changed environment list | Restore the expected uploads or explicitly review the matrix change. Treat exit 2 as incomplete evidence. |
| Whole job or gate absent | Inspect required checks in the branch rules and compare planned jobs to the trusted workflow. |

A shard can change the order or worker that ran a test. SuiteLedger merges shards within an environment before comparison. Test names containing parameter values stay distinct. Avoid putting secrets or personal data in test IDs because reports and summaries include them.

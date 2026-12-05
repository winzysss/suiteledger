# Changelog

## 0.5.1 (prepared, pending publication)

- Count named, disabled GoogleTest cases as skipped and keep completed failed cases that later recorded a skip as executed. Regenerate a GoogleTest baseline after reviewing any corrected outcomes.
- Reject a case nested inside another case instead of losing its original identity.
- Launch the GitHub Action with Python's safe-path option so the working directory is excluded from implicit module lookup.
- Stop formatting additional Markdown rows once the GitHub job summary would exceed the size budget. The CLI still emits full reports.
- Add a tested reporter matrix, a guarded pull request baseline example and reproducible three-platform performance and synthetic pilot data.

## 0.5.0

- Export a standalone HTML comparison with environment totals, test search, and filters for environment and change type.
- Use `report-only` in GitHub Actions to see test scope changes before enforcing them. Comparison outputs and invalid-input failures are preserved.
- Demonstrate report-only and enforcing checks on the same Windows test regression and attach the HTML report to the run.

## 0.4.0

- Generate configuration and a baseline from a complete JUnit run with `suiteledger init --report-root junit`.
- Document the upload and download steps and exercise generated setup in the live Windows and Linux demo.

## 0.3.1

- Add an offline demo that shows a test going missing on Windows.
- Provide a standalone Windows x64 executable in a ZIP with license notices.
- List missing reports and empty shards together in one input error and in the GitHub Actions summary.

## 0.2.0

- Add a reusable GitHub Action with a job summary and status output.
- Add a live Windows and Linux demo that catches a test filter while the test jobs stay green.
- Support `--report-root` in both CLI commands so reports can sit outside the configuration directory.

## 0.1.0

- Record test identities and skip status per CI environment from JUnit XML.
- Require a report from each configured shard and flag duplicate test identities within an environment.
- Detect missing tests and new skips with evidence of where each affected test still executed.
- Allow shard rebalancing within an environment and export text, Markdown, or JSON findings.

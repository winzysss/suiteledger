# Changelog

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

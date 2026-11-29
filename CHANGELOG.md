# Changelog

## 0.1.0

- Record test identities and skip status per CI environment from JUnit XML.
- Require a report from each configured shard and flag duplicate test identities within an environment.
- Detect missing tests and new skips with evidence of where each affected test still executed.
- Allow shard rebalancing within an environment and export text, Markdown, or JSON findings.

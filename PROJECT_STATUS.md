# SuiteLedger project status

Updated 3 December 2026. SuiteLedger tracks whether expected tests ran in each CI environment. The published version is [v0.5.0](https://github.com/winzysss/suiteledger/releases/tag/v0.5.0). The parser correction, Action hardening and summary changes documented in [Unreleased](CHANGELOG.md) are available on main.

## Assessment and decisions

| Area | Finding | Decision or evidence |
| --- | --- | --- |
| Verified behavior | Baselines, shard moves, duplicate detection, per-environment comparison, CLI exits, Markdown/JSON/HTML and report-only mode have coverage. | [Tests](tests) · [cross-platform demonstration](https://github.com/winzysss/suiteledger/actions/runs/47097972725) |
| Partial coverage | Reporter dialects and retries vary. An anonymized two-case fixture cannot validate every exporter version. | [Reporter-specific results](docs/frameworks.md) distinguish generated examples from archived fixtures. |
| Defects | Named, disabled GoogleTest tests could count as executed. Nested cases could overwrite an active case. | Fixed in [f71f0c3](https://github.com/winzysss/suiteledger/commit/f71f0c3). Review the first baseline refresh after upgrading. |
| Technical debt | Whole inventories, snapshot JSON and offline HTML live in memory. Larger numbers of changed rows increase report cost. | Fixed early termination of oversized Action summary formatting in [d95e7a8](https://github.com/winzysss/suiteledger/commit/d95e7a8). Measure dense changes before redesigning storage. |
| Security | XML input has per-file limits. Generated HTML escapes test data. A trusted gate still depends on trusted config and truthful reports. | Action uses safe module lookup. Keep secrets out of untrusted jobs and review baseline updates. [Security and reporting](SECURITY.md) |
| Usability | The live example shows a Windows-only loss in a passing matrix. The portable executable and wheel work without setting up a service. | [Live report](https://winzysss.github.io/suiteledger/) · [install](README.md#run-locally) · [troubleshooting](docs/reviewing-baselines.md#triage-a-failed-check) |
| Growth | The Marketplace listing, Pages and a merged OSSDrop entry are public. Production use in another repository has yet to be confirmed. | Prioritize one opt-in report-only integration and time to a first interpretable result. [Directory entry](https://github.com/OSSDrop/OSSDrop/pull/151) |
| Research | Seven predeclared tasks calibrated the detector on three hosted OSes. Real-agent trials and human adjudication are pending. | [Pilot, raw measurements and methodology](research/README.md) |

## Architecture and contribution

`junit.py` parses each XML document into stable case identities and skip states. `inputs.py` validates config, resolves report paths and joins shards by environment. `model.py` compares inventories in deterministic order. `report.py` builds the offline table. `cli.py` and `github.py` expose the comparison to local users and Actions. The tool has no runtime service or third-party dependency. The research runners are optional.

The upstream GitHub repository has issue reporting, Discussions and documentation/help-wanted labels. A starter contribution with a bounded scope is one anonymized runner fixture, its original reporter version and a test for the exact expected identities. File an issue when someone can reproduce a real problem. [Contributor guide](CONTRIBUTING.md)

## Gates for the next stages

| Priority | Stage | Acceptance and status |
| --- | --- | --- |
| P0 | Correctness and trust | New regressions cover named disabled tests and invalid nesting. Action safe-path launch and report-only behavior passed on hosted CI. Retain independent review for changes to the reference matrix. |
| P1 | Supported install and CI | Run the complete unit suite, Linux/macOS/Windows CI, wheel and sdist checks, portable build and real two-platform report workflow. Preserve exit codes 0/1/2. Review and tag the exact tested revision for a patch. |
| P1 | Resource use | The baseline measurements cover 100 to 100,000 identities. Full-diff HTML and total-input resource ceilings need additional representative data before choosing limits. |
| P2 | Onboarding, reporters and distribution | Publish a simple live example and a reporter matrix with explicit boundaries. Validate a fresh report-only integration with a consenting maintainer. Confirm a named package can be published on TestPyPI before requesting a production upload. |
| P2 | Discovery and contribution | A verified external workflow or an explicit maintainer confirmation counts as an adoption milestone. Directory submissions and release downloads remain distinct. |
| P3 | Research | Free calibration is complete. Freeze task manifests and reviewer assignments, preregister endpoints and confirm API access and a spending cap before the model experiment. |

## Release policy

The next proposed patch is **v0.5.1**. It corrects outcomes and hardens the existing action. Config schema and JSON schema remain at 1. Recheck GoogleTest results and review affected snapshots before enforcing the upgraded action. Keep tagged releases immutable.

Before v1.0, require a documented schema compatibility policy, maintained reporter regressions, tested clean installation paths, a repeatable release with integrity checks, real multi-platform CI, published input limits and evidence from an external pilot that the reference review process works. Private reporting controls, a new registry publication, external outreach and paid research require a separate maintainer decision.

[Live CI runs](https://github.com/winzysss/suiteledger/actions/workflows/ci.yml) · [Three-platform measurement run](https://github.com/winzysss/suiteledger/actions/runs/47096261482)

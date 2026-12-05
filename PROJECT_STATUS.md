# SuiteLedger project status

Updated 5 December 2026. The published release is [v0.5.0](https://github.com/winzysss/suiteledger/releases/tag/v0.5.0). The [research branch](https://github.com/winzysss/suiteledger/tree/research/agent-evaluation-v1) prepares v0.5.1, the Anthropic proposal and the evaluation harness. [Changes since main](https://github.com/winzysss/suiteledger/compare/main...research/agent-evaluation-v1) · [Release preparation](docs/release-0.5.1.md)

## Current verification

The local suite passed 57 tests on Windows with Python 3.11, 3.12 and 3.14. [PR and checks](https://github.com/winzysss/suiteledger/pulls?q=is%3Apr+head%3Aresearch%2Fagent-evaluation-v1) · [Demo history](https://github.com/winzysss/suiteledger/actions/workflows/demo.yml)

At starting commit `1277fa9`, the [46-test CI](https://github.com/winzysss/suiteledger/actions/runs/47411186265), [calibration](https://github.com/winzysss/suiteledger/actions/runs/47411193973) and [real CI demo](https://github.com/winzysss/suiteledger/actions/runs/47411201823) passed. The [first hosted run](https://github.com/winzysss/suiteledger/actions/runs/47410217625) exposed a report lookup failure on macOS and Windows. The harness now resolves the temporary report directory before collecting evidence, with a regression test for alternate paths to the same directory. The [branch CI history](https://github.com/winzysss/suiteledger/actions/workflows/ci.yml?query=branch%3Aresearch%2Fagent-evaluation-v1) records the hosted OS/Python matrix and both package builds. The [branch research workflow](https://github.com/winzysss/suiteledger/actions/workflows/research.yml?query=branch%3Aresearch%2Fagent-evaluation-v1) runs the original pilot, benchmark and full 480-trial scripted replay. Each artifact identifies the platform, and the harness report records the source revision.

At revision `8e52cf0573285e2a85c10cd00d85e598b90112d9`, three scripts each exercised 40 tasks in four arms, for 480 dry trials and 960 submissions. The reference edit satisfied all 40 tasks. The required gate still flagged the four explicitly authorized renames or retirements. Omitting one Windows test triggered an inventory finding in all 160 scripted first submissions. All 160 no-edit controls had green ordinary CI and failed independent task completion. Six archived pilot/benchmark files matched fresh downloads from GitHub. The seven-scenario pytest pilot reproduced its exact findings. [Evidence and replay timings](research/results/2026-12-04-harness-calibration.json)

The v2 study adds eight fixed holdout answers per task and isolates candidate scoring in a subprocess. Its one-host ledger locks assignments, budgets new requests, retains retries, replays saved answers and blocks uncertain charges. Review and analysis commands retain disagreements, unknowns and unstarted slots. Transport, process-death and statistical checks use temporary fixtures. [Readiness tests](tests/test_readiness.py) · [Worked procedure](research/evaluation/README.md)

GitHub's TestPyPI environment requires the owner's approval on main. CI produces SHA-256 checksums for both Python packages and the Windows bundle. Registration on TestPyPI, upload, production release and PR merge remain pending. [Publication workflow](.github/workflows/testpypi.yml)

No real model trial, API spend or new independent adoption was verified. Live trials require confirmed funding, a key, budget approval and assigned reviewers. Two independent review packets can be prepared with the [runner](research/evaluation/README.md). [Application copy and publication plan](research/proposal.md) · [Budget](research/budget.md)

The [integration proposals](community/integration-proposals.md) cover pytest, Click, coverage.py and PyPA build. The [launch drafts](community/launch-drafts.md) are available for maintainer review. External outreach and downstream adoption remain separate milestones.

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
| Research | The historical pytest detector pilot is reproducible. The editing harness has frozen synthetic tasks, independent functional checks, four arms, bounded inference and a separate blinded-review export. Real-agent trials and human adjudication are pending. | [Pilot and methodology](research/README.md) |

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
| P3 | Research | Source and synthetic inputs are frozen. Confirm independent reviewer availability, preregister the revision and analysis, verify account credit and approve the four-task feasibility tranche. |

## Release policy

The proposed patch is **v0.5.1**. It corrects outcomes and hardens the existing action. Config schema and JSON schema remain at 1. Recheck GoogleTest results and review affected snapshots before enforcing the upgraded action. Keep tagged releases immutable.

Before v1.0, require a documented schema compatibility policy, maintained reporter regressions, tested clean installation paths, a repeatable release with integrity checks, real multi-platform CI, published input limits and evidence from an external pilot that the reference review process works. Private reporting controls, a new registry publication, external outreach and paid research require a separate maintainer decision.

[Live CI runs](https://github.com/winzysss/suiteledger/actions/workflows/ci.yml) · [Three-platform measurement run](https://github.com/winzysss/suiteledger/actions/runs/47096261482)

# Four scoped integration proposals

These projects were shortlisted from the 21-project scan. The eight pinned workflow and contributor links were checked on 5 December 2026. Use the released v0.5.0 for a report-only pilot. The v0.5.1 candidate and SQLite research tools have separate validation histories. Reconfirm HEAD, read the guide, and ask if the maintainer wants a local trial before sharing a patch. No downstream installation, defect or permission to contact is implied.

### pytest-dev/pytest

The upstream workflow includes many tox combinations and a JUnit path. Start with two runs of the **same** stable tox environment. Keep pluggy, xdist and unittest compatibility lanes as separate environments. First determine whether the existing report upload gives a complete stable inventory. A practical success criterion is a clean repeat and a single deliberately filtered ID caught in an isolated copy. Suggested note: “I noticed your workflow already references JUnit output. If comparing two existing reports would be useful, I can return a redacted inventory diff for just one tox lane. Do you already have a check that covers that case?” [Test workflow](https://github.com/pytest-dev/pytest/blob/f0b067d1921ab1fcb96aa484aa9ce0574e1fe8c0/.github/workflows/test.yml#L300) · [Contributing](https://github.com/pytest-dev/pytest/blob/f0b067d1921ab1fcb96aa484aa9ce0574e1fe8c0/CONTRIBUTING.rst)

### pallets/click

The matrix names a Windows job and runs tox via uv. Start with a terminal behavior group on Windows, keep the matching Ubuntu job as context, and leave PyPy out of the first sample. Export JUnit for a single comparable pair and check whether conditional skips are stable on a repeat run. Suggested note: “For terminal tests that intentionally vary on Windows, would a per-platform baseline help or just add review noise? I can show the diff on a small permissioned example before proposing any workflow changes.” [Matrix](https://github.com/pallets/click/blob/08b803cf32ceb2ae6a772c62d5da42757a897d44/.github/workflows/tests.yaml#L18) · [Contributing](https://github.com/pallets/click/blob/08b803cf32ceb2ae6a772c62d5da42757a897d44/docs/contributing.md)

### coveragepy/coveragepy

Start with one CPython version and two host labels from the test suite matrix. Preserve the existing coverage collection. Compare only the identities supplying evidence to those two jobs; keep PyPy, interpreter and tracer variants distinct. Suggested note: “Does an existing check tell you when one expected test stops contributing evidence on one runtime? I’d like to compare that signal with a report-only inventory check. If it duplicates something you already use, that is a meaningful result.” [CI workflow](https://github.com/coveragepy/coveragepy/blob/8630005093b22d47f7ce77018840cf2132e77b31/.github/workflows/testsuite.yml#L92) · [Contributing](https://github.com/coveragepy/coveragepy/blob/8630005093b22d47f7ce77018840cf2132e77b31/doc/contributing.rst)

### pypa/build

The reusable pytest workflow configures selective reruns and has Ubuntu and Windows lanes. Before introducing a gate, capture whether its exporter writes one final row per identity. SuiteLedger rejects ambiguous duplicate rows. Keep backend and tox target in the environment name. Suggested note: “Your workflow already retries some subprocess and network failures. Could we check one sanitized report to see how the exporter represents retries? A two-run comparison is useful only if the identities are unambiguous.” [Reusable workflow](https://github.com/pypa/build/blob/13b0d28b44eeeb59c3188a4968bec6168b664fd4/.github/workflows/reusable-pytest.yml#L37) · [Contributing](https://github.com/pypa/build/blob/13b0d28b44eeeb59c3188a4968bec6168b664fd4/docs/development/contributing.rst)

Record maintainer consent, setup time, actionable findings, intentional-change alerts and whether a second comparison was run. Count a public integration or explicit maintainer confirmation as adoption. A response or a directory entry alone measures another stage.

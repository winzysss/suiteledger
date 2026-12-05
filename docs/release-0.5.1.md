# SuiteLedger 0.5.1 release candidate

The public release is still [0.5.0](https://github.com/winzysss/suiteledger/releases/tag/v0.5.0). This checkout prepares 0.5.1. The GoogleTest fixes, safe-path Action startup and bounded GitHub summary are already on public main; this patch packages them under a new version. CLI exits and schema version 1 are preserved. Teams using GoogleTest should inspect corrected disabled-case classifications before refreshing a baseline.

## Local package and smoke checks

Use a clean checkout and Python 3.11 or later. The research tools have no effect on the installed CLI dependencies. The source distribution includes the study code and manifests. Run it from an extracted source distribution or checkout.

```sh
python -m pip install build twine
python -m build
python -m twine check --strict dist/*.whl dist/*.tar.gz
python -m pip install --no-deps dist/suiteledger-0.5.1-py3-none-any.whl
suiteledger --version
suiteledger demo
python -m unittest discover -s tests -v
```

On Windows x64 the existing `tools/build_windows.py` produces the portable ZIP with license notices. Confirm an unchanged baseline returns 0, a known missing test returns 1 and incomplete evidence returns 2. Verify the contents of a freshly extracted ZIP and save SHA-256 hashes for the exact reviewed files.

## TestPyPI and PyPI decision

Both public `/pypi/suiteledger/json` endpoints returned HTTP 404 on 4 December 2026. The name is unlisted. Reservation, account access, name-policy approval and publisher configuration remain unverified. TestPyPI and PyPI maintain separate accounts and publisher settings. [Production JSON](https://pypi.org/pypi/suiteledger/json) · [Test registry JSON](https://test.pypi.org/pypi/suiteledger/json) · [TestPyPI guide](https://packaging.python.org/en/latest/guides/using-testpypi/)

GitHub's [testpypi environment](https://github.com/winzysss/suiteledger/settings/environments) permits only the `main` branch, requires approval by `winzysss` and disables administrator bypass. The owner can approve their own manual dispatch. The [workflow](../.github/workflows/testpypi.yml) accepts a successful main CI run ID at the same commit and two lowercase SHA-256 hashes. It checks provenance and package bytes, then uses a short-lived OIDC identity for TestPyPI only. PRs, pushes and tags cannot trigger an upload.

The TestPyPI account owner must register these exact values on the [TestPyPI publishing page](https://test.pypi.org/manage/account/publishing/). A pending publisher does not reserve the name. [Publisher settings](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)

| Field | Value |
| --- | --- |
| Project | `suiteledger` |
| GitHub owner | `winzysss` |
| Repository | `suiteledger` |
| Workflow filename | `testpypi.yml` |
| Environment | `testpypi` |

After merge and separate publication approval, download `python-distribution` from the approved main CI run. Compare both file hashes to the CI job summary. Enter them and the run ID in the manual workflow and review the deployment. Reconcile any partial upload against the registry hashes before retrying. Verify the registry files and install in a fresh environment with `python -m pip install --index-url https://test.pypi.org/simple/ --no-deps suiteledger==0.5.1`. Repeat the smoke tests. Production publication requires a separate decision.

Check the [hosted tests and package builds for this branch](https://github.com/winzysss/suiteledger/actions/workflows/ci.yml?query=branch%3Aresearch%2Fagent-evaluation-v1) for the exact commit to be tagged. Tagging the release, publishing assets, updating Marketplace and uploading to a registry are pending release decisions. Update README download examples after the published asset URLs are verified.

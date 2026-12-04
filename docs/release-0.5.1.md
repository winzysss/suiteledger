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

After separate authorization, configure a pending trusted publisher with the exact repository owner, repository name, dedicated workflow filename and protected environment. Verify on TestPyPI first. Grant `id-token: write` only to the approved publish job. Build/check once and publish the approved immutable bytes. For the release check, install the exact version using TestPyPI alone and `--no-deps` in a fresh environment, then repeat the smoke tests. This dependency-free package does not require adding a second registry to that command. [Trusted Publishing setup](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)

Check the [hosted tests and package builds for this branch](https://github.com/winzysss/suiteledger/actions/workflows/ci.yml?query=branch%3Aresearch%2Fagent-evaluation-v1) for the exact commit to be tagged. Tagging the release, publishing assets, updating Marketplace and uploading to a registry are pending release decisions. Update README download examples after the published asset URLs are verified.

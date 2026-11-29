# Contributing

Use Python 3.11 or later. Install the local package and run the standard-library test suite.

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

For a report compatibility issue, include the runner and version, a minimal XML sample with synthetic names, the matching TOML, and the expected result. For a CI issue, include the expected environment and shard layout and the actual finding. Remove tokens, credentials, internal paths, and private test data before sharing reports.

For a pull request, describe the behavior change and include a reproducer when existing tests do not cover the case. Preserve the documented exit codes and JSON field meanings.

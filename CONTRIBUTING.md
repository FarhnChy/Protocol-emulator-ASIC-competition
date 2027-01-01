# Contributing

Start from the branch containing the [submission candidate](docs/submission.md).
Keep changes focused and include a failing example for a bug fix.
Update the pin or instruction documentation if behavior changes.

Follow the [verification guide](test/README.md) and run `python verify.py`.
For the CI lint check, install `python -m pip install ruff==0.11.12` and run
`python -m ruff check --select E9,F verify.py test`.
Include the tested commit, commands, results and any skipped checks in the PR.

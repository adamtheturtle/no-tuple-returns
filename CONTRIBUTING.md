# Contributing

Clone the repository and install the development dependencies with `uv sync --locked`.

```console
uv run --locked pytest
uv run --locked mypy
uv run --locked ruff check
uv run --locked ruff format --check
uv build
uv run --locked twine check --strict dist/*
```

The CLI tests invoke the installed console script. The project fixture's
`diagnostics.txt` records the expected output, including source locations and
the diagnostic code. Review changes to that file along with the fixture inputs.

Run `prek run --all-files` for the repository hooks. Run
`scripts/check-hook.sh` after committing changes to test the exported hook
from a separate Git repository.

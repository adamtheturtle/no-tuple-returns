[![CI](https://github.com/adamtheturtle/no-tuple-returns/actions/workflows/ci.yml/badge.svg)](https://github.com/adamtheturtle/no-tuple-returns/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/no-tuple-returns)](https://pypi.org/project/no-tuple-returns/)

# no-tuple-returns

A Python linter that forbids returning fixed-shape tuples, including tuples inside containers.
Use named fields when callers need to know what each part of a result means.

```python
from dataclasses import dataclass


def coordinates():
    return 51.5, -0.1  # NTR001


def route() -> list[tuple[float, float]]:  # NTR001
    return [coordinates()]


@dataclass(frozen=True)
class Coordinate:
    latitude: float
    longitude: float


def named_route() -> list[Coordinate]:
    return [Coordinate(latitude=51.5, longitude=-0.1)]
```

## Installation

Install with Python 3.13 or later.

```console
uv tool install no-tuple-returns
```

Wheels and source distributions are also available on the
[GitHub releases page](https://github.com/adamtheturtle/no-tuple-returns/releases).

## Usage

```console
no-tuple-returns .
no-tuple-returns src tests
no-tuple-returns --output-format json src/example.py
no-tuple-returns --python-executable .venv/bin/python src
```

Run it from the project root so imports resolve relative to the project and its
`src` directory. Set `MYPYPATH` for additional source roots. The
`--python-executable` option lets the checker find types from packages installed
in a separate environment.

Directory scans respect `.gitignore` and skip hidden entries. A `.pyi` stub takes
precedence over a same-named implementation during discovery. You can pass the
implementation file explicitly to check its body. The exit status is `0` for a
clean check, `1` for violations, and `2` for errors such as a missing path or
invalid Python syntax.

## What it checks

- Return annotations and values in functions, methods, async functions, and stubs.
- Fixed-shape tuple literals, tuple subclasses such as `NamedTuple`, and
  fixed-shape tuples nested inside containers, generic types, dataclasses, or
  `TypedDict` fields.
- Variable-length tuples such as `tuple[str, ...]` are allowed. Their element
  types are still checked, so `tuple[tuple[str, int], ...]` is reported.
  A variable-length tuple or sequence return annotation can include branches
  that construct a short or empty tuple of the declared element type.
- Types inferred from assignments, comprehensions, and calls, including
  types provided by imports. An annotation containing a fixed-shape tuple is reported once
  at the function definition. Otherwise, each offending return is reported.
- Generator payloads, including values emitted by `yield` and `yield from`.

The checker uses mypy's compiler interface for static type inference. It checks
the files you select and uses imported modules for type information. Regular
mypy type errors are outside this rule. Values hidden behind `Any` or `object`,
unknown dependencies, arbitrary object attributes, and runtime mutation can
limit what static inference finds.

## Suppression

Use `# noqa: NTR001` on a `def` line to suppress a function or on a `return` or
`yield` line to suppress that expression. A standalone `# ruff: noqa: NTR001`
suppresses the entire file. When using Ruff, register the code prefix so Ruff
recognizes these directives.

```toml
[tool.ruff.lint]
external = ["NTR"]
```

## pre-commit and prek

```yaml
repos:
  - repo: https://github.com/adamtheturtle/no-tuple-returns
    rev: 2026.12.16
    hooks:
      - id: no-tuple-returns
```

For development and verification commands, see [Contributing](CONTRIBUTING.md).

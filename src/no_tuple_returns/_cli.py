"""Command-line entry point."""

import argparse
import json
import sys
import tokenize
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

from mypy.errors import CompileError
from mypy.find_sources import InvalidSourceList

from no_tuple_returns._check import check


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="no-tuple-returns", description="Forbid tuples in Python return values."
    )
    parser.add_argument(
        "--version", action="version", version=version(distribution_name=parser.prog)
    )
    parser.add_argument(
        "--output-format", choices=["concise", "json"], default="concise"
    )
    parser.add_argument(
        "--python-executable",
        type=Path,
        help="Python interpreter whose installed type information should be used",
    )
    parser.add_argument(
        "paths", nargs="*", type=Path, help="Python files or directories"
    )
    args = parser.parse_args()
    try:
        diagnostics = check(
            paths=args.paths or [Path(".")], python_executable=args.python_executable
        )
    except (
        CompileError,
        InvalidSourceList,
        OSError,
        SyntaxError,
        ValueError,
        tokenize.TokenError,
    ) as error:
        print(f"no-tuple-returns: {error}", file=sys.stderr)
        return 2

    if args.output_format == "json":
        print(json.dumps(obj=[asdict(obj=diagnostic) for diagnostic in diagnostics]))
    else:
        for report in diagnostics:
            print(
                f"{report.path}:{report.line}:{report.column}: "
                f"{report.code} {report.message}"
            )
    return int(bool(diagnostics))

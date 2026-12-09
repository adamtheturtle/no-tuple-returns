"""Select Python sources and report tuple return contracts and values."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import zip_longest
from os import devnull
from pathlib import Path

from mypy import nodes, types
from mypy.build import BuildSource, build
from mypy.find_sources import create_source_list
from mypy.options import Options
from mypy.traverser import (
    YieldFromCollector,
    all_return_statements,
    all_yield_expressions,
)

from no_tuple_returns._inference import ReturnTypes, contains_tuple, definitions
from no_tuple_returns._noqa import suppressions


@dataclass(frozen=True, order=True, kw_only=True)
class Diagnostic:
    path: str
    line: int
    column: int
    message: str
    code: str


def check(*, paths: list[Path], python_executable: Path | None) -> list[Diagnostic]:
    options = Options()
    options.export_types = True
    options.preserve_asts = True
    options.check_untyped_defs = True
    options.incremental = False
    options.cache_dir = devnull
    options.exclude_gitignore = True
    options.explicit_package_bases = True
    if Path("src").is_dir():
        options.mypy_path = [str(Path("src").resolve())]
    if python_executable is not None:
        options.python_executable = str(python_executable.absolute())

    for path in paths:
        if path.is_file() and path.suffix not in {".py", ".pyi"}:
            raise ValueError(f"{path} is not a Python source file")
        if not path.exists():
            raise ValueError(f"{path} does not exist")
    sources = create_source_list(
        paths=[str(path) for path in paths], options=options, allow_empty_dir=True
    )
    unique = {Path(source.path).resolve(): source for source in sources if source.path}
    by_module: dict[str, list[BuildSource]] = defaultdict(list)
    for source in unique.values():
        by_module[source.module].append(source)
    # The compiler accepts one source per module. When a caller explicitly
    # supplies both an implementation and its stub, check them in separate runs.
    return sorted(
        {
            report
            for batch in zip_longest(*by_module.values())
            for report in _check_batch(
                sources=[source for source in batch if source is not None],
                options=options,
            )
        }
    )


def _check_batch(*, sources: list[BuildSource], options: Options) -> list[Diagnostic]:
    # Ordinary typing errors are outside this lint rule. Fatal analysis errors
    # (including syntax errors) propagate to the CLI.
    result = build(sources=sources, options=options)
    inferred = ReturnTypes(expression_types=result.types)
    reports = []
    for source in sources:
        if source.path is None:
            continue
        path = Path(source.path)
        display_path = path.as_posix()
        ignored = suppressions(path=path)
        if ignored.whole_file:
            continue
        for function in definitions(statements=result.files[source.module].defs):
            # Methods synthesized by mypy (such as dataclass __replace__)
            # have no source column.
            if function.column < 0 or function.line in ignored.lines:
                continue
            signature = types.get_proper_type(typ=function.type)
            if isinstance(signature, types.CallableType) and contains_tuple(
                value_type=signature.ret_type, seen=frozenset()
            ):
                reports.append(
                    Diagnostic(
                        code="NTR001",
                        path=display_path,
                        line=function.line,
                        column=function.column + 1,
                        message=(
                            f"`{function.name}` declares a return type "
                            "containing a tuple"
                        ),
                    )
                )
                continue

            statements: list[nodes.ReturnStmt | nodes.YieldExpr | nodes.YieldFromExpr]
            statements = list(all_return_statements(node=function))
            if function.is_generator or function.is_async_generator:
                statements.extend(
                    yielded for yielded, _ in all_yield_expressions(node=function)
                )
                delegated = YieldFromCollector()
                function.accept(visitor=delegated)
                statements.extend(
                    yielded for yielded, _ in delegated.yield_from_expressions
                )
            for statement in statements:
                expression = statement.expr
                if expression is None or any(
                    line in ignored.lines
                    for line in range(
                        statement.line,
                        max(statement.line, expression.end_line or 0) + 1,
                    )
                ):
                    continue
                active = frozenset({function})
                if isinstance(statement, nodes.YieldFromExpr):
                    has_tuple = inferred.iterates_tuples(
                        expression=expression, active=active
                    )
                elif (
                    isinstance(statement, nodes.ReturnStmt)
                    and not function.is_generator
                ):
                    has_tuple = inferred.return_contains_tuple(
                        expression=expression,
                        active=active,
                        declared=signature.ret_type
                        if isinstance(signature, types.CallableType)
                        else None,
                    )
                else:
                    has_tuple = inferred.contains_tuple(
                        expression=expression, active=active
                    )
                if has_tuple:
                    reports.append(
                        Diagnostic(
                            code="NTR001",
                            path=display_path,
                            line=statement.line,
                            column=statement.column + 1,
                            message=(
                                f"`{function.name}` returns a value containing a tuple"
                            ),
                        )
                    )
    return reports

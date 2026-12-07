"""Read suppression directives from Python comment tokens."""

import io
import re
import tokenize
from dataclasses import dataclass
from pathlib import Path

_DIRECTIVE = re.compile(
    pattern=r"^#\s*(?:(?:ruff|flake8)\s*:\s*)?noqa\b(.*)", flags=re.I
)
_GLOBAL = re.compile(pattern=r"^#\s*(?:ruff|flake8)\s*:", flags=re.I)
_CODE = re.compile(pattern=r"\b[A-Z]+[0-9]+\b")


@dataclass(frozen=True, kw_only=True)
class Suppressions:
    whole_file: bool
    lines: frozenset[int]


def suppressions(*, path: Path) -> Suppressions:
    with tokenize.open(filename=path) as source_file:
        source = source_file.read()
    lines = set()
    for token in tokenize.generate_tokens(
        readline=io.StringIO(initial_value=source).readline
    ):
        if token.type != tokenize.COMMENT:
            continue
        match = _DIRECTIVE.match(string=token.string)
        if match is None:
            continue
        tail = match[1].lstrip()
        if tail.startswith(":") and "NTR001" not in _CODE.findall(
            string=tail[1:].split(sep="#", maxsplit=1)[0].upper()
        ):
            continue
        if (
            _GLOBAL.match(string=token.string)
            and not token.line[: token.start[1]].strip()
        ):
            return Suppressions(whole_file=True, lines=frozenset())
        lines.add(token.start[0])
    return Suppressions(whole_file=False, lines=frozenset(lines))

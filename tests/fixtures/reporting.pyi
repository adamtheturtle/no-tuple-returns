from typing import TypeAlias

ExportedPairs: TypeAlias = list[tuple[int, int]]


def imported_pairs() -> ExportedPairs: ...

from collections.abc import Callable, Generator
from dataclasses import InitVar, dataclass
from typing import Literal

def literal_text() -> Literal["tuple[int]"]:
    return "tuple[int]"

def callable_contract() -> Callable[[tuple[int]], tuple[int]]:
    return lambda x: x

def yields_scalars() -> Generator[int, tuple[int], None]:
    yield 1

def tuple_class() -> type[tuple[int]]:
    return tuple

def suppressed():
    return [(
        1, 2,  # noqa: NTR001
    )]

def suppressed_entire_function():  # noqa: NTR001
    return (3, 4)


def yield_from_scalars():
    yield from (1, 2)


def text_is_not_a_directive():
    return "# noqa: NTR001"


def tuple_as_truth_test():
    return (1, 2) and 3


@dataclass(frozen=True)
class Parse:
    parts: InitVar[tuple[str, str]]
    value: str = ""


def initialized_from_tuple() -> Parse:
    return Parse(parts=("a", "b"))

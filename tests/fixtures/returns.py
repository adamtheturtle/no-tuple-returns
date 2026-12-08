from collections import namedtuple
from dataclasses import dataclass
from typing import Any, NamedTuple, TypedDict

from reporting import ExportedPairs, imported_pairs

Point = namedtuple("Point", ["x", "y"])


class Coordinate(NamedTuple):
    x: int
    y: int


@dataclass(frozen=True)
class Result:
    x: int
    y: int


class Record(TypedDict):
    values: list[Coordinate]


class ConcreteList(list[Coordinate]):
    pass


def direct():
    return 1, 2


def heterogeneous():
    return {"mixed": [0, (1, 2)]}


def assignment():
    items = [(1, 2)]
    return items


def relay():
    return direct()


def comps():
    return [{i: (i, i)} for i in range(2)]


def dictionary_keys():
    return {(1, 2): "position"}


def namedtuple_class():
    return Coordinate(1, 2)


def namedtuple_factory():
    return Point(1, 2)


def imported_call():
    return imported_pairs()


def concrete_subclass():
    return ConcreteList()


def typed_dictionary() -> Record:
    raise NotImplementedError


def alias_contract() -> "ExportedPairs | None":
    raise NotImplementedError


async def async_result():
    return await AsyncExample().value()


class AsyncExample:
    async def value(self) -> set[tuple[int, int]]:
        raise NotImplementedError


def outer():
    def inner():
        return [(1, 2)]

    return 42


def yields():
    yield (1, 2)


def returns_generator():
    return ((i, i) for i in range(2))


def tuple_subclass() -> Coordinate:
    raise NotImplementedError


def records() -> list[Result]:
    return [Result(x=1, y=2)]


def consumption() -> str:
    pair = (1, 2)
    return str(pair)


def callable_value():
    return lambda: (1, 2)


def unused_annotation(value: tuple[int, int]) -> int:
    return value[0]


def builtin_shadow():
    def tuple(value: int) -> int:
        return value

    return tuple(1)


def unpack():
    point = (1, 2)
    return [*point]


def free_of_tuples(value: Any):
    return value


def yield_from_values():
    yield from [(1, 2)]


def unpack_pairs():
    pairs = ((1, 2), (3, 4))
    return ["mixed", *pairs]


def returns_items():
    return {"a": 1}.items()


@dataclass(frozen=True)
class Route:
    coordinates: list[Coordinate]
    alternate: "Route | None" = None


def dataclass_field() -> Route:
    return Route(coordinates=[Coordinate(1, 2)])

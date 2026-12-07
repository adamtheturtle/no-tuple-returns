"""Read the type graph and source nodes produced by mypy."""

from collections.abc import Iterable, Iterator, Mapping
from typing import Final

from mypy import nodes, types
from mypy.expandtype import expand_type_by_instance
from mypy.maptype import map_instance_to_supertype
from mypy.subtypes import is_subtype
from mypy.traverser import all_return_statements

_TUPLE: Final = "builtins.tuple"
_ITERABLE: Final = "typing.Iterable"
_MAPPING: Final = "typing.Mapping"
_SEQUENCE: Final = "typing.Sequence"
_PAYLOAD_ARGUMENTS: Final = {
    "typing.Generator": (0, 2),
    "typing.AsyncGenerator": (0,),
    "typing.Coroutine": (2,),
}


def contains_tuple(
    value_type: types.Type | None,
    seen: frozenset[nodes.TypeAlias | nodes.TypeInfo] = frozenset(),
) -> bool:
    if isinstance(value_type, types.TypeAliasType) and value_type.alias is not None:
        if value_type.alias in seen:
            return False
        seen = seen | {value_type.alias}
    proper = types.get_proper_type(value_type)
    if isinstance(proper, types.TupleType):
        if len(proper.items) == 1 and isinstance(proper.items[0], types.UnpackType):
            return contains_tuple(proper.items[0].type, seen)
        return True
    if isinstance(proper, types.TypeVarTupleType):
        return contains_tuple(proper.upper_bound, seen)
    if isinstance(proper, types.Instance):
        if proper.type.fullname == _TUPLE:
            return any(contains_tuple(argument, seen) for argument in proper.args)
        if proper.type.has_base(_TUPLE):
            return True
        fields = proper.type.metadata.get("dataclass")
        if fields is not None:
            return proper.type not in seen and any(
                contains_tuple(field_type, seen | {proper.type})
                for field_type in _dataclass_field_types(proper, fields["attributes"])
            )
        arguments: Iterable[types.Type] = proper.args
        if proper.type.fullname in _PAYLOAD_ARGUMENTS:
            arguments = (
                proper.args[index]
                for index in _PAYLOAD_ARGUMENTS[proper.type.fullname]
                if index < len(proper.args)
            )
        elif proper.type not in seen:
            # Container bases expose items even for views such as dict.items().
            base = next(
                (
                    base
                    for name in (_MAPPING, _ITERABLE)
                    for base in proper.type.mro
                    if base.fullname == name
                ),
                None,
            )
            if base is not None:
                arguments = map_instance_to_supertype(proper, base).args
                seen = seen | {proper.type}
        return any(contains_tuple(argument, seen) for argument in arguments)
    if isinstance(proper, types.TypedDictType):
        return any(contains_tuple(item, seen) for item in proper.items.values())
    if isinstance(proper, types.UnionType):
        return any(contains_tuple(item, seen) for item in proper.items)
    if isinstance(proper, types.TypeVarType):
        return any(
            contains_tuple(item, seen)
            for item in (proper.values or [proper.upper_bound])
        )
    return False


def _dataclass_field_types(
    instance: types.Instance, attributes: Iterable[Mapping[str, object]]
) -> Iterator[types.Type]:
    for field in attributes:
        name = field["name"]
        if field["is_init_var"] or not isinstance(name, str):
            continue
        symbol = instance.type.get(name)
        if symbol is None or not isinstance(symbol.node, nodes.Var):
            continue
        member = symbol.node
        if member.type is not None:
            owner = map_instance_to_supertype(instance, member.info)
            yield expand_type_by_instance(member.type, owner)


def _iterable_item_contains_tuple(value_type: types.Type | None) -> bool:
    proper = types.get_proper_type(value_type)
    if isinstance(proper, types.UnionType):
        return any(_iterable_item_contains_tuple(item) for item in proper.items)
    if isinstance(proper, types.TupleType):
        return any(
            _iterable_item_contains_tuple(item.type)
            if isinstance(item, types.UnpackType)
            else contains_tuple(item)
            for item in proper.items
        )
    if isinstance(proper, types.Instance):
        for base in proper.type.mro:
            if base.fullname == _ITERABLE:
                return any(
                    contains_tuple(item)
                    for item in map_instance_to_supertype(proper, base).args
                )
    return False


def _declares_variable_length_sequence(
    declared: types.Type | None, actual: types.Type
) -> bool:
    proper = types.get_proper_type(declared)
    if (
        isinstance(proper, types.Instance)
        and proper.type.fullname == "typing.Coroutine"
    ):
        proper = types.get_proper_type(proper.args[2])
    alternatives = proper.items if isinstance(proper, types.UnionType) else [proper]
    return any(
        isinstance(alternative, types.Instance)
        and alternative.type.fullname in {_TUPLE, _SEQUENCE}
        and is_subtype(actual, alternative)
        for alternative in alternatives
    )


def function_for(node: nodes.Node | None) -> nodes.FuncDef | None:
    if isinstance(node, nodes.Decorator):
        return node.func
    if isinstance(node, nodes.FuncDef):
        return node
    return None


def definitions(statements: Iterable[nodes.Statement]) -> Iterator[nodes.FuncDef]:
    for statement in statements:
        function = function_for(statement)
        if function is not None:
            yield function
            yield from definitions(function.body.body)
        elif isinstance(statement, nodes.OverloadedFuncDef):
            yield from definitions(statement.items)
            if statement.impl is not None:
                yield from definitions([statement.impl])
        else:
            for body in _blocks(statement):
                if not body.is_unreachable:
                    yield from definitions(body.body)


def _blocks(statement: nodes.Statement) -> Iterable[nodes.Block]:
    match statement:
        case nodes.IfStmt():
            return [*statement.body, *_optional_block(statement.else_body)]
        case nodes.TryStmt():
            return [
                statement.body,
                *statement.handlers,
                *_optional_block(statement.else_body),
                *_optional_block(statement.finally_body),
            ]
        case nodes.ForStmt() | nodes.WhileStmt():
            return [statement.body, *_optional_block(statement.else_body)]
        case nodes.WithStmt():
            return [statement.body]
        case nodes.MatchStmt():
            return statement.bodies
        case nodes.ClassDef():
            return [statement.defs]
        case _:
            return []


def _optional_block(block: nodes.Block | None) -> Iterable[nodes.Block]:
    return [] if block is None else [block]


class ReturnTypes:
    def __init__(self, expression_types: Mapping[nodes.Expression, types.Type]) -> None:
        self._types = expression_types

    def return_contains_tuple(
        self,
        expression: nodes.Expression,
        active: frozenset[nodes.FuncDef],
        declared: types.Type | None,
    ) -> bool:
        actual = types.get_proper_type(self._types.get(expression))
        if isinstance(actual, types.TupleType) and _declares_variable_length_sequence(
            declared, actual
        ):
            # A particular branch may construct a short sequence, even
            # though the return contract does not promise a length.
            return self.iterates_tuples(expression, active)
        return self.contains_tuple(expression, active)

    def contains_tuple(
        self,
        expression: nodes.Expression,
        active: frozenset[nodes.FuncDef],
    ) -> bool:
        if contains_tuple(self._types.get(expression)):
            return True
        if isinstance(expression, nodes.TupleExpr) and not any(
            isinstance(item, nodes.StarExpr) for item in expression.items
        ):
            return True
        if isinstance(expression, (nodes.TupleExpr, nodes.ListExpr, nodes.SetExpr)):
            return self.iterates_tuples(expression, active)
        return self._untyped_call_contains_tuple(expression, active) or any(
            self.contains_tuple(part, active) for part in _payload(expression)
        )

    def iterates_tuples(
        self, expression: nodes.Expression, active: frozenset[nodes.FuncDef]
    ) -> bool:
        # Iterating or unpacking a tuple exposes its members.
        if isinstance(expression, (nodes.TupleExpr, nodes.ListExpr, nodes.SetExpr)):
            return any(
                self.iterates_tuples(item.expr, active)
                if isinstance(item, nodes.StarExpr)
                else self.contains_tuple(item, active)
                for item in expression.items
            )
        return _iterable_item_contains_tuple(self._types.get(expression))

    def _untyped_call_contains_tuple(
        self, expression: nodes.Expression, active: frozenset[nodes.FuncDef]
    ) -> bool:
        # Follow direct calls to visible untyped functions, using a call stack
        # so recursive helpers terminate.
        if not isinstance(
            types.get_proper_type(self._types.get(expression)), types.AnyType
        ):
            return False
        call = (
            expression.expr if isinstance(expression, nodes.AwaitExpr) else expression
        )
        if not isinstance(call, nodes.CallExpr) or not isinstance(
            call.callee, nodes.RefExpr
        ):
            return False
        target = call.callee.node
        if (
            not isinstance(target, nodes.FuncDef)
            or target.is_decorated
            or target.is_generator
            or target in active
        ):
            return False
        return any(
            statement.expr is not None
            and self.contains_tuple(statement.expr, active | {target})
            for statement in all_return_statements(target)
        )


def _payload(expression: nodes.Expression) -> Iterable[nodes.Expression]:
    # Inference may widen heterogeneous literals to object. Check their
    # actual members, without descending into arbitrary call arguments.
    match expression:
        case nodes.DictExpr():
            return [
                part
                for key, value in expression.items
                for part in (key, value)
                if part is not None
            ]
        case nodes.ConditionalExpr():
            return [expression.if_expr, expression.else_expr]
        case nodes.AssignmentExpr():
            return [expression.value]
        case nodes.CallExpr(analyzed=nodes.CastExpr(expr=nodes.Expression() as value)):
            return [value]
        case nodes.ListComprehension() | nodes.SetComprehension():
            return [expression.generator.left_expr]
        case nodes.GeneratorExpr():
            return [expression.left_expr]
        case nodes.DictionaryComprehension():
            return [
                item for item in (expression.key, expression.value) if item is not None
            ]
        case _:
            return []

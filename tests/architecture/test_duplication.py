import ast
import textwrap
from collections.abc import Callable, Iterator

import pytest

from tests.architecture.rules import (
    ENUM_BASE_NAMES,
    SourceUnit,
    function_nodes,
    read_units,
    record_fields,
)
from tests.architecture.source_index import (
    REPOSITORY_ROOT,
    TYPE_MODULE,
    production_files,
)


def _units() -> tuple[SourceUnit, ...]:
    return read_units(production_files(), REPOSITORY_ROOT, TYPE_MODULE)


def _classes(unit: SourceUnit) -> Iterator[ast.ClassDef]:
    return (node for node in ast.walk(unit.tree) if isinstance(node, ast.ClassDef))


def _base_names(node: ast.ClassDef) -> set[str]:
    return {base.id for base in node.bases if isinstance(base, ast.Name)}


def _body_without_docstring(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[ast.stmt]:
    return [
        statement
        for statement in node.body
        if not (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant))
    ]


def _forwards_own_parameters(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    body = _body_without_docstring(node)
    if len(body) != 1 or not isinstance(body[0], ast.Return):
        return False
    call = body[0].value
    parameters = [item.arg for item in node.args.args if item.arg not in {"self", "cls"}]
    return (
        isinstance(call, ast.Call)
        and bool(parameters)
        and not call.keywords
        and [item.id for item in call.args if isinstance(item, ast.Name)] == parameters
        and len(call.args) == len(parameters)
    )


def wrapper_only_functions(units: tuple[SourceUnit, ...]) -> list[str]:
    return [
        f"{unit.at(node)} {name}"
        for unit in units
        for name, node in function_nodes(unit)
        if _forwards_own_parameters(node)
    ]


def wrapper_only_classes(units: tuple[SourceUnit, ...]) -> list[str]:
    found: list[str] = []
    for unit in units:
        local = {node.name for node in _classes(unit)}
        for node in _classes(unit):
            fields = record_fields(node)
            methods = [item for item in node.body if isinstance(item, ast.FunctionDef)]
            if len(fields) == 1 and not methods and not _base_names(node) & local:
                found.append(f"{unit.at(node)} {node.name}")
    return found


def duplicate_enums(units: tuple[SourceUnit, ...]) -> list[str]:
    seen: dict[frozenset[str], str] = {}
    found: list[str] = []
    for unit in units:
        for node in _classes(unit):
            if not _base_names(node) & ENUM_BASE_NAMES:
                continue
            values = frozenset(
                ast.dump(item.value) for item in node.body if isinstance(item, ast.Assign)
            )
            if values and values in seen:
                found.append(f"{unit.at(node)} {node.name} duplicates {seen[values]}")
            seen[values] = node.name
    return found


def test_no_wrapper_only_functions() -> None:
    assert not wrapper_only_functions(_units())


def test_no_wrapper_only_classes() -> None:
    assert not wrapper_only_classes(_units())


def test_no_two_enums_describe_one_concept() -> None:
    assert not duplicate_enums(_units())


def _sample(source: str) -> tuple[SourceUnit, ...]:
    return (SourceUnit.parse("src/fedcueguard/example.py", textwrap.dedent(source)),)


@pytest.mark.parametrize(
    ("check", "source"),
    [
        (wrapper_only_functions, "def outer(a, b):\n    return inner(a, b)\n"),
        (wrapper_only_classes, "class Box:\n    value: Label\n"),
        (
            duplicate_enums,
            """
            class Mode(StrEnum):
                A = "a"

            class Kind(StrEnum):
                A = "a"
            """,
        ),
    ],
)
def test_duplication_rule_rejects_its_mutation(
    check: Callable[[tuple[SourceUnit, ...]], list[str]], source: str
) -> None:
    assert check(_sample(source))


def test_duplication_rules_accept_distinct_code() -> None:
    units = _sample(
        """
        def outer(a, b):
            return inner(b, a)

        class Pair:
            left: Label
            right: Label
        """
    )
    assert not wrapper_only_functions(units)
    assert not wrapper_only_classes(units)
    assert not duplicate_enums(units)


def test_a_class_holding_only_shared_settings_is_not_a_wrapper() -> None:
    unit = SourceUnit.parse(
        "src/fedcueguard/example.py", "class Frozen(Base):\n    model_config: ClassVar[Config]\n"
    )
    assert not wrapper_only_classes((unit,))

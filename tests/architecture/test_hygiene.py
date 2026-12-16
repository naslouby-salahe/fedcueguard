import ast
import re
import subprocess
import textwrap
from collections.abc import Callable

import pytest

from tests.architecture.rules import (
    LOG_METHODS,
    SourceUnit,
    contains_logging,
    read_units,
    record_fields,
)
from tests.architecture.source_index import (
    REPOSITORY_ROOT,
    SOURCE_ROOT,
    TYPE_MODULE,
    production_files,
)

LOGS_MODULE = SOURCE_ROOT / "logs.py"
PATHS_MODULE = SOURCE_ROOT / "paths.py"
LOGGING_LIBRARIES = frozenset({"logging", "structlog"})
GENERIC_MODULES = frozenset({"common", "core", "helpers", "misc", "utils"})
DOCKER_FILES = frozenset(
    {".dockerignore", "docker-compose.yaml", "docker-compose.yml", "dockerfile"}
)
REPOSITORY_DIRECTORIES = frozenset(
    {"configs", "data", "docs", "outputs", "results", "src", "tests"}
)
UNFINISHED_MARKER = re.compile(
    r"\b(?:TODO|FIXME|XXX|HACK|NOT\s+IMPLEMENTED|PLACEHOLDER)\b", re.IGNORECASE
)
FILE_LITERAL = re.compile(r"\.(?:csv|gz|json|npy|npz|parquet|pt|toml|yaml|yml)$|/")

FROZEN_BASE = "FrozenRecord"
FROZEN_DATACLASS = "frozen=True, slots=True"


def _units(*excluded: str) -> tuple[SourceUnit, ...]:
    files = tuple(path for path in production_files() if path.name not in excluded)
    return read_units(files, REPOSITORY_ROOT, TYPE_MODULE)


def docstrings(unit: SourceUnit) -> list[str]:
    return [
        f"{unit.at(node)} has a docstring"
        for node in ast.walk(unit.tree)
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
        and ast.get_docstring(node, clean=False) is not None
    ]


def unfinished_markers(unit: SourceUnit) -> list[str]:
    return [
        f"{unit.label}:{number} unfinished work marker"
        for number, line in enumerate(unit.text.splitlines(), start=1)
        if UNFINISHED_MARKER.search(line)
    ]


def numeric_defaults(unit: SourceUnit) -> list[str]:
    return [
        f"{unit.at(node)} {node.name} has a numeric default"
        for node in ast.walk(unit.tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        for default in (*node.args.defaults, *node.args.kw_defaults)
        if isinstance(default, ast.Constant)
        and isinstance(default.value, int | float)
        and not isinstance(default.value, bool)
    ]


def _is_text(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, str)


def path_literals(unit: SourceUnit) -> list[str]:
    found: list[str] = []
    for node in ast.walk(unit.tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and (FILE_LITERAL.search(node.value) or node.value in REPOSITORY_DIRECTORIES)
        ):
            found.append(f"{unit.at(node)} path literal {node.value!r}")
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and _is_text(node.right):
            found.append(f"{unit.at(node)} manual path concatenation")
    return found


def logging_library_imports(unit: SourceUnit) -> list[str]:
    found: list[str] = []
    for node in ast.walk(unit.tree):
        modules: list[str] = []
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules = [node.module or ""]
        if any(module.split(".")[0] in LOGGING_LIBRARIES for module in modules):
            found.append(f"{unit.at(node)} imports a logging library")
    return found


def log_calls(unit: SourceUnit) -> list[str]:
    return [
        f"{unit.at(node)} logs directly; decorate with stage or step"
        for node in ast.walk(unit.tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in LOG_METHODS
    ]


def unfrozen_records(unit: SourceUnit) -> list[str]:
    found: list[str] = []
    for node in ast.walk(unit.tree):
        if not isinstance(node, ast.ClassDef):
            continue
        bases = {ast.unparse(base) for base in node.bases}
        decorators = [ast.unparse(item) for item in node.decorator_list]
        if "BaseModel" in bases and node.name != FROZEN_BASE:
            found.append(f"{unit.at(node)} {node.name} must extend {FROZEN_BASE}")
        if any(
            item.startswith("dataclass") and FROZEN_DATACLASS not in item for item in decorators
        ):
            found.append(f"{unit.at(node)} {node.name} must be a frozen slotted dataclass")
    return found


def record_defaults(unit: SourceUnit) -> list[str]:
    return [
        f"{unit.at(item)} {node.name} gives a record field a default"
        for node in ast.walk(unit.tree)
        if isinstance(node, ast.ClassDef)
        for item in record_fields(node)
        if item.value is not None
    ]


def silent_handlers(unit: SourceUnit) -> list[str]:
    return [
        f"{unit.at(node)} handler neither raises nor logs"
        for node in ast.walk(unit.tree)
        if isinstance(node, ast.ExceptHandler)
        and not any(isinstance(item, ast.Raise) for item in ast.walk(node))
        and not contains_logging(node)
    ]


def _tracked_and_new_files() -> list[str]:
    listing = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return listing.stdout.splitlines()


@pytest.mark.parametrize(
    "check",
    [
        docstrings,
        unfinished_markers,
        numeric_defaults,
        silent_handlers,
        unfrozen_records,
        record_defaults,
    ],
)
def test_production_follows_hygiene_rule(check: Callable[[SourceUnit], list[str]]) -> None:
    assert not [finding for unit in _units() for finding in check(unit)]


def test_paths_are_built_only_by_the_paths_module() -> None:
    units = _units(PATHS_MODULE.name, TYPE_MODULE.name)
    assert not [finding for unit in units for finding in path_literals(unit)]


def test_only_the_logs_module_imports_logging_libraries_or_calls_a_logger() -> None:
    units = _units(LOGS_MODULE.name)
    assert not [finding for unit in units for finding in logging_library_imports(unit)]
    assert not [finding for unit in units for finding in log_calls(unit)]


def test_no_generic_dumping_ground_modules() -> None:
    assert not [path for path in production_files() if path.stem in GENERIC_MODULES]


def test_no_container_files() -> None:
    names = _tracked_and_new_files()
    assert not [name for name in names if name.rsplit("/", 1)[-1].lower() in DOCKER_FILES]


def test_production_never_generates_narrative_markdown() -> None:
    assert not [
        unit.at(node)
        for unit in _units()
        for node in ast.walk(unit.tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and node.value.endswith(".md")
    ]


@pytest.mark.parametrize(
    ("check", "source"),
    [
        (docstrings, 'def run():\n    """Explain."""\n'),
        (unfinished_markers, "name = 'TODO'\n"),
        (numeric_defaults, "def run(limit=3): ...\n"),
        (path_literals, "target = 'outputs/run'\n"),
        (path_literals, "target = root / 'run'\n"),
        (logging_library_imports, "import structlog\n"),
        (logging_library_imports, "from logging import getLogger\n"),
        (log_calls, "logger.info(LogEvent.OPERATION_STARTED)\n"),
        (unfrozen_records, "class Loose(BaseModel):\n    name: Name\n"),
        (unfrozen_records, "@dataclass\nclass Loose:\n    name: Name\n"),
        (record_defaults, "class Note(FrozenRecord):\n    name: Name = fallback\n"),
        (silent_handlers, "try:\n    run()\nexcept OSError:\n    recover()\n"),
    ],
)
def test_hygiene_rule_rejects_its_mutation(
    check: Callable[[SourceUnit], list[str]], source: str
) -> None:
    assert check(SourceUnit.parse("src/fedcueguard/example.py", textwrap.dedent(source)))

from collections.abc import Callable
from typing import cast

import numpy as np
import pytest
import yaml
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.datasets.prepare import prepare_tables
from fedcueguard.datasets.programs import load_programs
from fedcueguard.paths import development_file, prepared_file, study_config_path
from fedcueguard.types import DataIntegrityError, PreparedTable
from tests.support.tables import (
    DATASET,
    PROGRAMS,
    Arrays,
    altered,
    population,
    settings,
    unknown_manifests,
    write_tables,
)
from tests.support.workspace import reload_configuration


def _prepared_bytes() -> dict[PreparedTable, bytes]:
    return {table: prepared_file(DATASET, table).read_bytes() for table in PreparedTable}


def test_prepare_rebuilds_exactly_the_pinned_tables_from_the_source_tables() -> None:
    pinned = _prepared_bytes()
    for table in PreparedTable:
        prepared_file(DATASET, table).unlink()
    result = CliRunner().invoke(app, ["prepare"])
    assert result.exit_code == 0, result.output
    assert _prepared_bytes() == pinned


def test_prepared_tables_are_memory_mapped_rather_than_copied() -> None:
    programs = load_programs()
    assert isinstance(programs.traffic.base, np.memmap)
    assert isinstance(programs.syscalls.base, np.memmap)


def test_a_changed_source_table_is_not_converted() -> None:
    _ = development_file(DATASET, PROGRAMS).write_bytes(b"changed")
    with pytest.raises(DataIntegrityError, match="Digest mismatch"):
        prepare_tables()


def test_a_conversion_that_differs_from_its_pinned_digest_is_reported() -> None:
    study = cast(
        "dict[str, dict[str, dict[str, str]]]",
        yaml.safe_load(study_config_path().read_text(encoding="utf-8")),
    )
    study["tables"]["prepared"][PreparedTable.TRAFFIC.value] = "0" * 64
    _ = study_config_path().write_text(yaml.safe_dump(study), encoding="utf-8")
    reload_configuration()
    result = CliRunner().invoke(app, ["prepare"])
    assert isinstance(result.exception, DataIntegrityError)
    assert "Digest mismatch" in str(result.exception)


@pytest.mark.parametrize("field", ["programs", "benign_programs"])
def test_wrong_program_counts_are_refused(field: str) -> None:
    programs = population()
    write_tables(programs, settings(programs, unknown_manifests(), {field: 1}))
    with pytest.raises(DataIntegrityError, match=field):
        prepare_tables()


@pytest.mark.parametrize(
    "field", ["panel_lengths_sha256", "windows_sha256", "syscall_totals_sha256"]
)
def test_arrays_that_differ_from_the_design_digest_are_refused(field: str) -> None:
    programs = population()
    write_tables(programs, settings(programs, unknown_manifests(), {field: "0" * 64}))
    with pytest.raises(DataIntegrityError, match=field):
        prepare_tables()


def test_reserved_programs_are_never_written() -> None:
    programs = altered(population(), "0" * 32 + "f")
    write_tables(programs, settings(programs, unknown_manifests()))
    for table in PreparedTable:
        prepared_file(DATASET, table).unlink()
    with pytest.raises(DataIntegrityError, match="reserved"):
        prepare_tables()
    assert not any(prepared_file(DATASET, table).exists() for table in PreparedTable)


def _infinite_window(table: Arrays, windows: Arrays) -> None:
    _ = table
    windows["W"][0] = float("inf")


def _program_without_windows(table: Arrays, windows: Arrays) -> None:
    last = len(table["md5"]) - 1
    windows["who"][windows["who"] == last] = 0


def _unknown_window_owner(table: Arrays, windows: Arrays) -> None:
    windows["who"][0] = len(table["md5"])


def _short_family_column(table: Arrays, windows: Arrays) -> None:
    _ = windows
    table["family"] = table["family"][:-1]


def _short_row_counts(table: Arrays, windows: Arrays) -> None:
    _ = table
    windows["length"] = windows["length"][:-1]


def _row_count_below_the_windows_kept(table: Arrays, windows: Arrays) -> None:
    _ = table
    windows["length"][0] = 1


@pytest.mark.parametrize(
    ("damage", "complaint"),
    [
        (_infinite_window, "windows must be finite"),
        (_program_without_windows, "without traffic windows"),
        (_unknown_window_owner, "unknown program"),
        (_short_family_column, "one row per program"),
        (_short_row_counts, "one row per program"),
        (_row_count_below_the_windows_kept, "disagree with the row counts"),
    ],
)
def test_malformed_tables_are_refused_with_a_readable_reason(
    damage: Callable[[Arrays, Arrays], None], complaint: str
) -> None:
    programs = population()
    write_tables(programs, settings(programs, unknown_manifests()), damage)
    with pytest.raises(DataIntegrityError, match=complaint):
        prepare_tables()

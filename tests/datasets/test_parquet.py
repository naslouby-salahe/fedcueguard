from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.datasets.parquet import (
    call_indices,
    call_name,
    complementary_sources,
    parquet_sources,
)
from fedcueguard.paths import parquet_file
from fedcueguard.types import Architecture, ColumnName, DataIntegrityError, ParquetInput
from tests.support.tables import (
    DATASET,
    Program,
    population,
    settings,
    unknown_manifests,
    write_tables,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Call__llseek", "lseek"),
        ("Call__newselect", "select"),
        ("Call_send2", "send"),
        ("Call_clock_gettime64", "clock_gettime"),
        ("Call_fstat64", "fstat"),
        ("Call___getgid32", "getgid"),
        ("Call___foo6464", "foo64"),
        ("Call_connect", "connect"),
    ],
)
def test_syscall_schema_normalizes_once(raw: str, expected: str) -> None:
    assert call_name(ColumnName(raw)) == expected


@pytest.mark.parametrize("lab", list(Architecture))
@pytest.mark.parametrize("name", list(ParquetInput))
def test_parquet_source_requires_exactly_one_match(lab: Architecture, name: ParquetInput) -> None:
    root = Path("data/raw") / DATASET / lab
    with pytest.raises(DataIntegrityError, match="found 0"):
        parquet_file(lab, name)
    folder = root / "Parquet Format"
    folder.mkdir(parents=True)
    (folder / name).touch()
    assert parquet_file(lab, name) == folder / name
    (root / name).touch()
    with pytest.raises(DataIntegrityError, match="found 2"):
        parquet_file(lab, name)


def test_missing_parquet_fails_before_replacing_any_table() -> None:
    result = CliRunner().invoke(app, ["parquet"])
    assert isinstance(result.exception, DataIntegrityError)


def _paired_sources() -> list[Program]:
    rows = population(4)
    changes = {"host_batch": 2, "traffic_batch": 2}
    write_tables(rows, settings(rows, unknown_manifests(), changes))
    for row in rows:
        root = Path("data/raw") / DATASET / row.arch
        root.mkdir(parents=True)
        hashes = [row.name, "reservedf", row.name, "unpaireda"]
        pq.write_table(pa.table({"Hash": hashes[:2]}), root / ParquetInput.RESOURCE)
        calls = pa.table({"Hash": hashes, "Call_read": [2, 10, 3, 11], "Call_read64": [1, 9, 2, 3]})
        pq.write_table(calls, root / ParquetInput.CALLS)
        traffic = pa.table(
            {"Hash": hashes, "MalwareFamily": [row.family] * 4, "cue": [1.0, 99.0, 3.0, 88.0]}
        )
        pq.write_table(traffic, root / ParquetInput.TRAFFIC)
    return rows


def test_complementary_sources_include_only_reserved_pairs() -> None:
    rows = _paired_sources()
    calls = call_indices()
    rng = np.random.default_rng(0)
    for row in rows:
        programs, windows = complementary_sources(row.arch, calls, rng)
        np.testing.assert_array_equal(programs.names, ["reservedf"])
        np.testing.assert_array_equal(programs.syscalls, [[19]])
        np.testing.assert_array_equal(windows.windows, [[99.0]])
        np.testing.assert_array_equal(windows.owners, [0])


def test_paired_sources_merge_batches_and_exclude_reserved_programs() -> None:
    rows = _paired_sources()
    programs, windows = parquet_sources()
    np.testing.assert_array_equal(programs.names, [row.name for row in rows])
    np.testing.assert_array_equal(programs.syscalls, [[8]] * 4)
    np.testing.assert_allclose(programs.traffic, [[2, 1, 3, np.log(3)]] * 4)
    np.testing.assert_array_equal(windows.rows, [2] * 4)
    np.testing.assert_array_equal(windows.owners, np.repeat(np.arange(4), 2))

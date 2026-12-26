import hashlib
import io
from pathlib import Path

import numpy as np
from numpy.lib.npyio import NpzFile
from numpy.typing import NDArray

from fedcueguard.config import study_config
from fedcueguard.datasets.parquet import ProgramSource, WindowSource, parquet_sources
from fedcueguard.datasets.programs import Programs, assemble
from fedcueguard.paths import development_file, prepared_file
from fedcueguard.runtime.logs import stage, step
from fedcueguard.runtime.storage import require_digests, write_array
from fedcueguard.types import (
    ArrayKey,
    ContractField,
    DataIntegrityError,
    FailureDetail,
    FileDigest,
    ItemCount,
    PreparedTable,
    TableArrays,
)


@step
def read_programs(path: Path) -> ProgramSource:
    try:
        with path.open("rb") as handle, NpzFile(handle, allow_pickle=False) as table:
            source = ProgramSource(
                names=np.asarray(table[ArrayKey.HASH], dtype=np.str_),
                architectures=np.asarray(table[ArrayKey.ARCHITECTURE], dtype=np.str_),
                families=np.asarray(table[ArrayKey.FAMILY], dtype=np.str_),
                traffic=np.asarray(table[ArrayKey.TRAFFIC], dtype=np.float64),
                syscalls=np.asarray(table[ArrayKey.SYSCALLS], dtype=np.float64),
            )
    except (OSError, KeyError) as error:
        raise DataIntegrityError(f"Program archive {path} is unreadable: {error}") from error
    columns = (source.architectures, source.families, source.traffic, source.syscalls)
    if {len(column) for column in columns} != {len(source.names)}:
        raise DataIntegrityError("Program table needs one row per program in every column")
    return source


@step
def read_windows(path: Path, programs: ItemCount) -> WindowSource:
    try:
        with path.open("rb") as handle, NpzFile(handle, allow_pickle=False) as table:
            source = WindowSource(
                windows=np.asarray(table[ArrayKey.WINDOWS], dtype=np.float32),
                owners=np.asarray(table[ArrayKey.OWNER], dtype=np.int64),
                rows=np.asarray(table[ArrayKey.ROWS], dtype=np.int64),
            )
    except (OSError, KeyError) as error:
        raise DataIntegrityError(f"Window archive {path} is unreadable: {error}") from error
    owners = source.owners
    if not np.isfinite(source.windows).all():
        raise DataIntegrityError("Traffic windows must be finite")
    if len(source.rows) != programs or len(owners) != len(source.windows):
        raise DataIntegrityError("Window table needs one row per program and one owner per window")
    if owners[(owners < 0) | (owners >= programs)].size:
        raise DataIntegrityError("A traffic window belongs to an unknown program")
    if np.unique(owners).size != programs:
        raise DataIntegrityError("Some programs are without traffic windows")
    return source


def sorted_tables(programs: ProgramSource, windows: WindowSource) -> TableArrays:
    order = np.argsort(programs.names, kind="stable")
    lengths = np.minimum(windows.rows, study_config().contract.windows_per_program)[order]
    if not np.array_equal(np.bincount(windows.owners)[order], lengths):
        raise DataIntegrityError("The windows kept per program disagree with the row counts")
    by_owner = np.argsort(np.argsort(order)[windows.owners], kind="stable")
    return {
        PreparedTable.HASHES: programs.names[order],
        PreparedTable.ARCHITECTURES: programs.architectures[order],
        PreparedTable.FAMILIES: programs.families[order],
        PreparedTable.TRAFFIC: programs.traffic[order],
        PreparedTable.SYSCALLS: programs.syscalls[order],
        PreparedTable.WINDOWS: windows.windows[by_owner],
        PreparedTable.PANEL_LENGTHS: lengths,
        PreparedTable.SOURCE_ORDER: order,
    }


def _array_digest[Scalar: np.generic](array: NDArray[Scalar]) -> FileDigest:
    return FileDigest(hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest())


def _check_contract(programs: Programs, tables: TableArrays) -> None:
    contract = study_config().contract
    for field, found, wanted in [
        (ContractField.PROGRAMS, ItemCount(len(programs.hashes)), contract.programs),
        (
            ContractField.BENIGN_PROGRAMS,
            ItemCount(len(programs.benign)),
            contract.benign_programs,
        ),
        (
            ContractField.PANEL_LENGTHS,
            _array_digest(tables[PreparedTable.PANEL_LENGTHS]),
            contract.panel_lengths_sha256,
        ),
        (
            ContractField.WINDOWS,
            _array_digest(tables[PreparedTable.WINDOWS]),
            contract.windows_sha256,
        ),
        (
            ContractField.SYSCALL_TOTALS,
            _array_digest(tables[PreparedTable.SYSCALLS]),
            contract.syscall_totals_sha256,
        ),
    ]:
        if found != wanted:
            raise DataIntegrityError(
                f"Data contract broken for {field}: {found}, expected {wanted}"
            )


@stage
def prepare_tables() -> None:
    config = study_config()
    entries = (config.tables.source.programs, config.tables.source.windows)
    paths = [development_file(entry.name) for entry in entries]
    expected = {path: entry.sha256 for path, entry in zip(paths, entries, strict=True)}
    require_digests(expected, FailureDetail("restore the source tables"))
    program_path, window_path = paths
    programs = read_programs(program_path)
    windows = read_windows(window_path, ItemCount(len(programs.names)))
    tables = sorted_tables(programs, windows)
    _check_contract(assemble(tables), tables)
    for table, array in tables.items():
        write_array(prepared_file(table), array)


@stage
def prepare_parquet() -> None:
    tables = sorted_tables(*parquet_sources())
    _check_contract(assemble(tables), tables)
    for key, array in tables.items():
        buf = io.BytesIO()
        np.save(buf, array, allow_pickle=False)
        if hashlib.sha256(buf.getbuffer()).hexdigest() != study_config().tables.prepared[key]:
            raise DataIntegrityError(f"Development data mismatch for {key}")
    for key, array in tables.items():
        write_array(prepared_file(key), array)

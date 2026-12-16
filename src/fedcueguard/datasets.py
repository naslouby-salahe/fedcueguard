import hashlib
from dataclasses import dataclass

import numpy as np
from numpy.lib.npyio import NpzFile
from numpy.typing import NDArray

from fedcueguard.config import data_config, design_config
from fedcueguard.paths import development_file
from fedcueguard.runtime.logs import stage
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.storage import file_digest
from fedcueguard.types import (
    Architecture,
    ArrayKey,
    ContractField,
    DataIntegrityError,
    DatasetName,
    FileDigest,
    FileName,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    ItemCount,
    OperationName,
    ProgramHash,
    ReservedHashSuffix,
    TrafficFamily,
)


@dataclass(frozen=True, slots=True)
class Programs:
    hashes: tuple[ProgramHash, ...]
    architectures: tuple[Architecture, ...]
    benign: frozenset[ProgramHash]
    traffic: FloatMatrix
    syscalls: FloatMatrix
    cues: FloatVector

    def __post_init__(self) -> None:
        if len(set(self.hashes)) != len(self.hashes):
            raise DataIntegrityError("Program table holds duplicate hashes")
        reserved = [name for name in self.hashes if name[-1].lower() in ReservedHashSuffix.HELD_OUT]
        if reserved:
            raise DataIntegrityError(f"Program table holds reserved hashes: {reserved[:3]}")
        if not all(np.isfinite(array).all() for array in (self.traffic, self.syscalls, self.cues)):
            raise DataIntegrityError("Program features must be finite")


@dataclass(frozen=True, slots=True)
class _WindowTable:
    panel_lengths: FileDigest
    windows: FileDigest
    cues: FloatVector


def _array_digest[Scalar: np.generic](array: NDArray[Scalar]) -> FileDigest:
    return FileDigest(hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest())


def _read_windows(order: NDArray[np.intp]) -> _WindowTable:
    path = development_file(data_config().dataset, design_config().window_table)
    with path.open("rb") as handle, NpzFile(handle, allow_pickle=False) as table:
        windows = np.asarray(table[ArrayKey.WINDOWS], dtype=np.float32)
        owners = np.asarray(table[ArrayKey.OWNER], dtype=np.int64)
        rows = np.asarray(table[ArrayKey.ROWS], dtype=np.int64)
    if not np.isfinite(windows).all():
        raise DataIntegrityError("Traffic windows must be finite")
    lengths = np.minimum(rows, design_config().contract.windows_per_program)[order]
    by_owner = windows[np.argsort(np.argsort(order)[owners], kind="stable")]
    cue = windows[:, design_config().sender.cue_column].astype(np.float64)
    cues = np.bincount(owners, weights=cue) / np.bincount(owners)
    return _WindowTable(_array_digest(lengths), _array_digest(by_owner), cues[order])


@dataclass(frozen=True, slots=True)
class _Tables:
    programs: Programs
    syscall_totals: FileDigest
    windows: _WindowTable


def _read_tables() -> _Tables:
    path = development_file(data_config().dataset, design_config().program_table)
    with path.open("rb") as handle, NpzFile(handle, allow_pickle=False) as table:
        names = np.asarray(table[ArrayKey.HASH], dtype=np.str_)
        order = np.argsort(names, kind="stable")
        hashes = tuple(ProgramHash(item.item()) for item in names[order].flat)
        architectures = np.asarray(table[ArrayKey.ARCHITECTURE], dtype=np.str_)[order]
        families = np.asarray(table[ArrayKey.FAMILY], dtype=np.str_)[order]
        traffic = np.asarray(table[ArrayKey.TRAFFIC], dtype=np.float64)[order]
        syscalls = np.asarray(table[ArrayKey.SYSCALLS], dtype=np.float64)[order]
    windows = _read_windows(order)
    programs = Programs(
        hashes=hashes,
        architectures=tuple(Architecture(item.item()) for item in architectures.flat),
        benign=frozenset(
            name
            for name, family in zip(hashes, families.flat, strict=True)
            if family.item() == TrafficFamily.BENIGN
        ),
        traffic=traffic,
        syscalls=syscalls,
        cues=windows.cues,
    )
    return _Tables(programs, _array_digest(syscalls), windows)


def _require(
    field: ContractField, found: ItemCount | FileDigest, wanted: ItemCount | FileDigest
) -> None:
    if found != wanted:
        raise DataIntegrityError(f"Data contract broken for {field}: {found}, expected {wanted}")


@stage
def load_programs() -> Programs:
    tables = _read_tables()
    programs, windows = tables.programs, tables.windows
    contract = design_config().contract
    _require(ContractField.PROGRAMS, ItemCount(len(programs.hashes)), contract.programs)
    _require(
        ContractField.BENIGN_PROGRAMS, ItemCount(len(programs.benign)), contract.benign_programs
    )
    _require(ContractField.PANEL_LENGTHS, windows.panel_lengths, contract.panel_lengths_sha256)
    _require(ContractField.WINDOWS, windows.windows, contract.windows_sha256)
    _require(ContractField.SYSCALL_TOTALS, tables.syscall_totals, contract.syscall_totals_sha256)
    return programs


class VerifiedData(FrozenRecord):
    dataset: DatasetName
    files: tuple[FileName, ...]


@stage
def verify_development_data() -> VerifiedData:
    config = data_config()
    paths = [development_file(config.dataset, entry.name) for entry in config.development_files]
    missing = [path for path in paths if not path.is_file()]
    if missing:
        raise DataIntegrityError(f"Development files are missing: {missing}")
    label = OperationName(file_digest.__qualname__)
    digests = in_parallel(file_digest, paths, label)
    for entry, path, digest in zip(config.development_files, paths, digests, strict=True):
        if digest != entry.sha256:
            raise DataIntegrityError(f"Digest mismatch: {path}")
    files = tuple(entry.name for entry in config.development_files)
    return VerifiedData(dataset=config.dataset, files=files)

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
from numpy.lib.format import open_memmap
from numpy.typing import NDArray

from fedcueguard.config import study_config
from fedcueguard.paths import prepared_file
from fedcueguard.runtime.logs import stage, step
from fedcueguard.runtime.storage import require_digests
from fedcueguard.types import (
    Architecture,
    DataIntegrityError,
    DatasetName,
    FailureDetail,
    FamilyLabel,
    FileName,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    IntVector,
    Panels,
    PreparedTable,
    ProgramHash,
    ReservedHashSuffix,
    TableArrays,
    TrafficFamily,
    WindowMatrix,
)


@dataclass(frozen=True, slots=True)
class Programs:
    hashes: tuple[ProgramHash, ...]
    architectures: tuple[Architecture, ...]
    families: tuple[FamilyLabel, ...]
    benign: frozenset[ProgramHash]
    traffic: FloatMatrix
    syscalls: FloatMatrix
    cues: FloatVector
    hosts: FloatMatrix
    positions: Mapping[ProgramHash, np.intp]
    windows: WindowMatrix
    lengths: IntVector

    def __post_init__(self) -> None:
        if len(self.positions) != len(self.hashes):
            raise DataIntegrityError("Program table holds duplicate hashes")
        reserved = [
            name for name in self.hashes if name[-1:].lower() in ReservedHashSuffix.HELD_OUT
        ]
        if reserved:
            raise DataIntegrityError(f"Program table holds reserved hashes: {reserved[:3]}")
        if not all(np.isfinite(array).all() for array in (self.traffic, self.syscalls, self.cues)):
            raise DataIntegrityError("Program features must be finite")

    def rows_of(self, names: tuple[ProgramHash, ...]) -> NDArray[np.intp]:
        return np.array([self.positions[name] for name in names], dtype=np.intp)

    def panels_of(self, rows: NDArray[np.intp]) -> Panels:
        lengths = self.lengths[rows]
        first = np.cumsum(self.lengths)[rows] - np.cumsum(lengths)
        index = np.repeat(first, lengths) + np.arange(lengths.sum(dtype=np.int64))
        return Panels(np.asarray(self.windows[index], dtype=np.float64), lengths)

    def mean_windows_of(self, rows: NDArray[np.intp]) -> FloatMatrix:
        panels = self.panels_of(rows)
        starts = np.cumsum(panels.lengths) - panels.lengths
        totals: FloatMatrix = np.add.reduceat(panels.windows, starts)
        return totals / panels.lengths[:, np.newaxis]


def assemble(tables: TableArrays) -> Programs:
    lengths = np.asarray(tables[PreparedTable.PANEL_LENGTHS], dtype=np.int64)
    windows = np.asarray(tables[PreparedTable.WINDOWS], dtype=np.float32)
    column = study_config().cue.column
    if column >= windows.shape[1]:
        raise DataIntegrityError(f"The window table has no cue column: {windows.shape[1]} columns")
    owners = np.repeat(np.arange(lengths.size), lengths)
    cue = windows[:, column].astype(np.float64)
    names = np.asarray(tables[PreparedTable.HASHES], dtype=np.str_)
    architectures = np.asarray(tables[PreparedTable.ARCHITECTURES], dtype=np.str_)
    families = np.asarray(tables[PreparedTable.FAMILIES], dtype=np.str_)
    hashes = tuple(ProgramHash(item.item()) for item in names.flat)
    syscalls = np.asarray(tables[PreparedTable.SYSCALLS], dtype=np.float64)
    return Programs(
        hashes=hashes,
        architectures=tuple(Architecture(item.item()) for item in architectures.flat),
        families=tuple(FamilyLabel(item.item()) for item in families.flat),
        benign=frozenset(
            name
            for name, family in zip(hashes, families.flat, strict=True)
            if family.item() == TrafficFamily.BENIGN
        ),
        traffic=np.asarray(tables[PreparedTable.TRAFFIC], dtype=np.float64),
        syscalls=syscalls,
        cues=np.bincount(owners, weights=cue) / lengths,
        hosts=(syscalls > 0).astype(np.float64),
        positions=dict(zip(hashes, np.arange(len(hashes), dtype=np.intp), strict=True)),
        windows=windows,
        lengths=lengths,
    )


def _mapped(table: PreparedTable) -> NDArray[np.generic]:
    return np.asarray(open_memmap(prepared_file(table), mode="r"))


@step
def source_order() -> IntVector:
    return np.asarray(_mapped(PreparedTable.SOURCE_ORDER), dtype=np.int64)


@stage
def load_programs() -> Programs:
    return assemble({table: _mapped(table) for table in PreparedTable})


class VerifiedData(FrozenRecord):
    dataset: DatasetName
    files: tuple[FileName, ...]


@stage
def verify_development_data() -> VerifiedData:
    config = study_config()
    expected = {prepared_file(table): config.tables.prepared[table] for table in PreparedTable}
    require_digests(
        expected, FailureDetail("run `make prepare` for Parquet or `fedcueguard prepare` for NPZ")
    )
    files = tuple(FileName(table) for table in PreparedTable)
    return VerifiedData(dataset=config.dataset, files=files)

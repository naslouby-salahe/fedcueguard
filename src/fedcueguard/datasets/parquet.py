import re
from dataclasses import dataclass

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from numpy.typing import NDArray

from fedcueguard.config import study_config
from fedcueguard.paths import parquet_file
from fedcueguard.runtime.logs import stage, step
from fedcueguard.types import (
    Architecture,
    ColumnIndex,
    ColumnName,
    DataIntegrityError,
    FamilyLabel,
    FloatMatrix,
    FloatVector,
    HostCounts,
    IntVector,
    ParquetField,
    ParquetInput,
    ProgramHash,
    ReservedHashSuffix,
    WindowMatrix,
)


@dataclass(frozen=True, slots=True)
class ProgramSource:
    names: NDArray[np.str_]
    architectures: NDArray[np.str_]
    families: NDArray[np.str_]
    traffic: NDArray[np.float64]
    syscalls: NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class WindowSource:
    windows: NDArray[np.float32]
    owners: NDArray[np.int64]
    rows: NDArray[np.int64]


@dataclass(frozen=True, slots=True)
class _Traffic:
    sums: FloatVector
    squares: FloatVector
    peaks: FloatVector
    blocks: list[WindowMatrix]


@dataclass(frozen=True, slots=True)
class _Execution:
    name: ProgramHash
    lab: Architecture
    family: FamilyLabel
    traffic: FloatVector
    host: FloatVector
    windows: WindowMatrix
    length: np.int64


def call_name(name: ColumnName) -> ColumnName:
    key = re.sub(r"(_time64|64|32)$", "", name.removeprefix(ParquetField.PREFIX).lstrip("_"))
    aliases = {
        ColumnName(ParquetField.SELECT): "select",
        ColumnName(ParquetField.SEEK): "lseek",
        ColumnName(ParquetField.SEND): "send",
    }
    return ColumnName(aliases.get(ColumnName(key), key))


def _columns(lab: Architecture) -> list[ColumnName]:
    schema = pq.ParquetFile(parquet_file(lab, ParquetInput.CALLS)).schema_arrow
    return [ColumnName(c) for c in schema.names if c.startswith(ParquetField.PREFIX)]


def _reduce(
    batch: pa.RecordBatch, known: set[ProgramHash], columns: list[ColumnName]
) -> HostCounts:
    encoded = pc.dictionary_encode(batch.column(ParquetField.HASH))
    names = [ProgramHash(h) for h in encoded.dictionary.to_pylist()]
    keep = pa.array([h in known for h in names])
    table = pa.Table.from_batches([batch]).set_column(0, ParquetField.HASH, encoded.indices)
    table = table.filter(pc.take(keep, encoded.indices))
    reduced = table.group_by(ParquetField.HASH).aggregate([(c, "sum") for c in columns])
    values: FloatMatrix = np.column_stack(
        [pc.fill_null(v, 0).to_numpy() for v in reduced.columns[1:]]
    )
    keys: IntVector = reduced[ParquetField.HASH].to_numpy().astype(np.int64)
    return {names[k]: values[i] for i, k in enumerate(keys.flat)}


@step
def _hosts(lab: Architecture, calls: dict[ColumnName, ColumnIndex]) -> HostCounts:
    sar = pq.ParquetFile(parquet_file(lab, ParquetInput.RESOURCE)).read(columns=[ParquetField.HASH])
    known = {
        ProgramHash(h)
        for h in pc.unique(sar[ParquetField.HASH]).to_pylist()
        if h and h[-1].lower() not in ReservedHashSuffix.HELD_OUT
    }
    traces = pq.ParquetFile(parquet_file(lab, ParquetInput.CALLS))
    columns = _columns(lab)
    indices = [calls[call_name(c)] for c in columns]
    out: HostCounts = {}
    for batch in traces.iter_batches(
        study_config().contract.host_batch, columns=[ParquetField.HASH, *columns]
    ):
        for name, counts in _reduce(batch, known, columns).items():
            row = out.setdefault(name, np.zeros(len(calls)))
            np.add.at(row, indices, counts)
    return out


def _accumulate(
    batch: pa.RecordBatch,
    host: HostCounts,
    labels: dict[ProgramHash, FamilyLabel],
    totals: dict[ProgramHash, _Traffic],
) -> None:
    hashes = [ProgramHash(h) for h in batch.column(ParquetField.HASH).to_pylist()]
    mask = np.fromiter((h in host for h in hashes), dtype=bool)
    names = [h for h in hashes if h in host]
    if not names:
        return
    families = batch.column(ParquetField.FAMILY).to_pylist()
    labels.update((h, FamilyLabel(f)) for h, f in zip(hashes, families, strict=True) if h in host)
    columns = study_config().contract.network_columns
    matrix: FloatMatrix = np.column_stack(
        [batch.column(c).to_numpy(zero_copy_only=False)[mask] for c in columns]
    )
    limit = study_config().external.max_window_value
    np.nan_to_num(matrix, copy=False, posinf=limit, neginf=-limit)
    order: IntVector = np.argsort(names, kind="stable")
    ordered: NDArray[np.str_] = np.take(np.asarray(names, dtype=np.str_), order)
    start: IntVector = np.insert(np.flatnonzero(np.not_equal(ordered[1:], ordered[:-1])) + 1, 0, 0)
    x: FloatMatrix = np.take(matrix, order, axis=0)
    sums: FloatMatrix = np.add.reduceat(x, start, axis=0)
    squares: FloatMatrix = np.add.reduceat(x * x, start, axis=0)
    peaks: FloatMatrix = np.maximum.reduceat(x, start, axis=0)
    for i, begin in enumerate(start.flat):
        end = start.item(i + 1) if i + 1 < len(start) else len(x)
        key = names[order.item(begin)]
        prior = totals.get(key)
        blocks: list[WindowMatrix] = []
        if prior is not None:
            sums[i] += prior.sums
            squares[i] += prior.squares
            peaks[i : i + 1] = np.maximum(peaks[i : i + 1], prior.peaks)
            blocks = prior.blocks
        blocks.append(x[begin:end].astype(np.float32))
        totals[key] = _Traffic(
            sums[i : i + 1].ravel(), squares[i : i + 1].ravel(), peaks[i : i + 1].ravel(), blocks
        )


@step
def _traffic(lab: Architecture, host: HostCounts, rng: np.random.Generator) -> list[_Execution]:
    contract = study_config().contract
    columns = [ParquetField.HASH, ParquetField.FAMILY, *contract.network_columns]
    labels: dict[ProgramHash, FamilyLabel] = {}
    totals: dict[ProgramHash, _Traffic] = {}
    pcap = pq.ParquetFile(parquet_file(lab, ParquetInput.TRAFFIC))
    for batch in pcap.iter_batches(contract.traffic_batch, columns=columns):
        _accumulate(batch, host, labels, totals)
    samples: dict[ProgramHash, list[np.float64]] = {}
    for batch in pcap.iter_batches(contract.traffic_batch, columns=[ParquetField.HASH]):
        names = [
            ProgramHash(h)
            for h in batch.column(0).to_pylist()
            if ProgramHash(h) in labels and labels[ProgramHash(h)] != ParquetField.UNKNOWN
        ]
        draws: FloatVector = rng.random(len(names))
        for name, draw in zip(names, draws.flat, strict=True):
            samples.setdefault(name, []).append(draw)
    rows: list[_Execution] = []
    for name, total in totals.items():
        if name not in samples:
            continue
        n = len(samples[name])
        mu = total.sums / n
        sd = np.sqrt(np.maximum(0, total.squares / n - mu * mu))
        summary = np.concatenate((mu, sd, total.peaks, np.array([np.log1p(n)])))
        indices = np.argsort(samples[name])[: contract.windows_per_program]
        windows = np.vstack(total.blocks)[indices]
        rows.append(_Execution(name, lab, labels[name], summary, host[name], windows, np.int64(n)))
    return rows


def _sources(rows: list[_Execution]) -> tuple[ProgramSource, WindowSource]:
    programs = ProgramSource(
        np.array([r.name for r in rows]),
        np.array([r.lab for r in rows], dtype=np.str_),
        np.array([r.family for r in rows]),
        np.vstack([r.traffic for r in rows]),
        np.vstack([r.host for r in rows]),
    )
    owners = np.repeat(np.arange(len(rows)), [len(r.windows) for r in rows])
    source = WindowSource(
        np.vstack([r.windows for r in rows]), owners, np.array([r.length for r in rows])
    )
    return programs, source


@stage
def parquet_sources() -> tuple[ProgramSource, WindowSource]:
    names = sorted({call_name(c) for lab in Architecture for c in _columns(lab)})
    calls = {name: ColumnIndex(i) for i, name in enumerate(names)}
    rng = np.random.default_rng(study_config().contract.sampling_seed)
    rows = [row for lab in Architecture for row in _traffic(lab, _hosts(lab, calls), rng)]
    if len(rows) != study_config().contract.programs:
        raise DataIntegrityError(f"Unexpected number of paired programs: {len(rows)}")
    return _sources(rows)

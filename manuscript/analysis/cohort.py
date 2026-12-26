# Replay the study internals directly to verify published estimates.
# ruff: noqa: SLF001, PLR2004, S101
"""Read test-only inputs directly from public Parquet files, without writing training data."""

from collections import defaultdict
from collections.abc import Iterator

import numpy as np

from fedcueguard.datasets import parquet as q
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import _unit_profiles


def complementary(
    p: Programs,
) -> Iterator[tuple[str, tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]]:
    cfg = q.study_config()
    names = sorted({q.call_name(c) for lab in q.Architecture for c in q._columns(lab)})
    rng = np.random.default_rng(cfg.contract.sampling_seed)
    dev = _unit_profiles(p)
    seen = set()
    for lab in q.Architecture:
        key = q.ParquetField.HASH
        sar = q.pq.ParquetFile(q.parquet_file(lab, q.ParquetInput.RESOURCE)).read(columns=[key])
        known = {h for h in q.pc.unique(sar[key]).to_pylist() if h and h[-1].lower() in "cdef"}
        traces = q.pq.ParquetFile(q.parquet_file(lab, q.ParquetInput.CALLS))
        columns = q._columns(lab)
        indices = [names.index(q.call_name(c)) for c in columns]
        counts = defaultdict(lambda: np.zeros(len(names)))
        for batch in traces.iter_batches(cfg.contract.host_batch, columns=[key, *columns]):
            for name, values in q._reduce(batch, known, columns).items():
                np.add.at(counts[name], indices, values)
        programs, windows = q._sources(q._traffic(lab, counts, rng))
        assert set(programs.names).isdisjoint(p.hashes)
        assert set(programs.names).isdisjoint(seen)
        seen.update(programs.names)
        profiles = _unit_profiles(programs)
        nearest = np.concatenate(
            [(block @ dev.T).max(axis=1) for block in np.array_split(profiles, 8)]
        )
        yield (
            lab.value,
            (
                windows.windows.astype(float),
                np.bincount(windows.owners),
                programs.families,
                nearest,
            ),
        )
    assert len(seen) == 4207


def positions(p: Programs) -> dict[str, np.ndarray]:
    cfg = q.study_config()
    rng = np.random.default_rng(cfg.contract.sampling_seed)
    draws = defaultdict(list)
    for lab in q.Architecture:
        pcap = q.pq.ParquetFile(q.parquet_file(lab, q.ParquetInput.TRAFFIC))
        for batch in pcap.iter_batches(cfg.contract.traffic_batch, columns=[q.ParquetField.HASH]):
            names = [n for n in batch.column(0).to_pylist() if n in p.positions]
            for name, value in zip(names, rng.random(len(names)), strict=True):
                draws[name].append(value)
    return {k: np.argsort(v)[: cfg.contract.windows_per_program] for k, v in draws.items()}


def first_rows(p: Programs) -> Iterator[tuple[str, np.ndarray]]:
    cfg = q.study_config()
    key = q.ParquetField.HASH
    columns = [key, q.ParquetField.FAMILY, *cfg.contract.network_columns]
    for lab in q.Architecture:
        if lab == q.Architecture.ARM:
            continue
        totals = {}
        pcap = q.pq.ParquetFile(q.parquet_file(lab, q.ParquetInput.TRAFFIC))
        for batch in pcap.iter_batches(cfg.contract.traffic_batch, columns=columns):
            q._accumulate(batch, p.positions, {}, totals)
        for name, total in totals.items():
            yield name, np.vstack(total.blocks)[: cfg.contract.windows_per_program]

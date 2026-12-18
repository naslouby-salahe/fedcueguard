import csv
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.external.cohorts.episodes import (
    Collector,
    add_row,
    is_full,
    merge_collectors,
    new_collector,
    parse_token,
    require_attacks,
    shared_caps,
)
from fedcueguard.paths import nbaiot_devices
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ColumnName,
    CsvToken,
    DataIntegrityError,
    ExternalCohort,
    ExternalDataset,
    ExternalGlob,
    ExternalSite,
    ExternalSubdir,
    FileName,
    ItemCount,
    NbaiotAttack,
    TextEncoding,
    TrafficBucket,
)


def _buckets() -> tuple[TrafficBucket, ...]:
    return (
        TrafficBucket.BENIGN,
        TrafficBucket.SYN_DOS,
        TrafficBucket.UDP_DOS,
        TrafficBucket.TCP_DOS,
        TrafficBucket.RECON,
        TrafficBucket.OTHER_ATTACK,
    )


def _attack_bucket(stem: FileName) -> TrafficBucket:
    match stem:
        case NbaiotAttack.SYN:
            return TrafficBucket.SYN_DOS
        case NbaiotAttack.UDP | NbaiotAttack.UDPPLAIN:
            return TrafficBucket.UDP_DOS
        case NbaiotAttack.ACK | NbaiotAttack.TCP:
            return TrafficBucket.TCP_DOS
        case NbaiotAttack.SCAN:
            return TrafficBucket.RECON
        case _:
            return TrafficBucket.OTHER_ATTACK


def _device_files(device: Path) -> tuple[tuple[Path, TrafficBucket], ...]:
    benign = ((device / ExternalSubdir.NBAIOT_BENIGN_FILE, TrafficBucket.BENIGN),)
    attacks = tuple(
        (path, _attack_bucket(FileName(path.stem)))
        for family in (ExternalSubdir.NBAIOT_MIRAI, ExternalSubdir.NBAIOT_GAFGYT)
        for path in sorted((device / family).glob(ExternalGlob.CSV))
    )
    return benign + attacks


def _read_file(
    path: Path, bucket: TrafficBucket, state: Collector, expected: tuple[ColumnName, ...] | None
) -> tuple[ColumnName, ...]:
    with path.open(encoding=TextEncoding.UTF8) as handle:
        reader = csv.reader(handle)
        header = tuple(ColumnName(item) for item in next(reader, list[str]()))
        if expected is not None and header != expected:
            raise DataIntegrityError(f"Unexpected N-BaIoT columns in {path}")
        for raw in reader:
            if is_full(state) or state.counts[bucket] >= state.caps[bucket]:
                break
            if len(raw) == len(header):
                add_row(state, bucket, [parse_token(CsvToken(cell)) for cell in raw])
    return header


def _collect_device(
    device: Path, sources: ItemCount, expected: tuple[ColumnName, ...] | None
) -> tuple[Collector, tuple[ColumnName, ...]]:
    state = new_collector(shared_caps(_buckets(), sources, sources))
    columns = expected or ()
    for path, bucket in _device_files(device):
        columns = _read_file(path, bucket, state, columns or None)
    return state, columns


@step
def build_nbaiot() -> ExternalCohort:
    devices = nbaiot_devices()
    site_count = study_config().external.site_count
    if len(devices) < site_count:
        raise DataIntegrityError(f"Expected at least {site_count} N-BaIoT devices")
    columns: tuple[ColumnName, ...] = ()
    sites: list[ExternalSite] = []
    for chunk in np.array_split(np.arange(len(devices)), site_count):
        members: Sequence[Path] = [devices[pos.item()] for pos in chunk.flat]
        collected: list[Collector] = []
        for device in members:
            state, columns = _collect_device(device, ItemCount(len(members)), columns or None)
            collected.append(state)
        sites.append(merge_collectors(collected, ExternalDataset.N_BAIOT))
    require_attacks(sites, ExternalDataset.N_BAIOT)
    return ExternalCohort(ExternalDataset.N_BAIOT, columns, tuple(sites), None)

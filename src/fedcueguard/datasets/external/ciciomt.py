import csv
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.external.parsing import parse_finite_float, sanitize_episode
from fedcueguard.paths import ciciomt_csv_files
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    BucketToken,
    ColumnIndex,
    CsvColumnAlias,
    CsvHeader,
    CsvToken,
    DataIntegrityError,
    ExternalCohort,
    ExternalDataset,
    ExternalSite,
    ExternalSubdir,
    FloatMatrix,
    ItemCount,
    Measurement,
    Panels,
    TextEncoding,
    TrafficBucket,
)


@dataclass(frozen=True, slots=True)
class _FileTarget:
    episodes: list[FloatMatrix]
    buckets: list[TrafficBucket]
    bucket: TrafficBucket


def _ciciomt_bucket(path: Path) -> TrafficBucket:
    upper = path.name.upper()
    if upper.startswith(BucketToken.BENIGN):
        return TrafficBucket.BENIGN
    mapping = (
        (BucketToken.MQTT, TrafficBucket.MQTT),
        (BucketToken.RECON, TrafficBucket.RECON),
        (BucketToken.ARP, TrafficBucket.ARP),
        (BucketToken.SYN, TrafficBucket.SYN_DOS),
        (BucketToken.UDP, TrafficBucket.UDP_DOS),
        (BucketToken.ICMP, TrafficBucket.ICMP_DOS),
        (BucketToken.TCP, TrafficBucket.TCP_DOS),
    )
    for token, bucket in mapping:
        if token in upper:
            return bucket
    return TrafficBucket.OTHER_ATTACK


def _column_indices(header: Sequence[CsvHeader]) -> list[ColumnIndex]:
    expected = study_config().contract.network_columns
    try:
        return [
            ColumnIndex(
                header.index(CsvHeader(CsvColumnAlias.DURATION))
                if col == CsvColumnAlias.TIME_TO_LIVE
                else header.index(CsvHeader(col))
            )
            for col in expected
        ]
    except ValueError as error:
        raise DataIntegrityError(f"CICIoMT2024 header missing expected column: {error}") from error


def _read_row(
    row: Sequence[CsvToken], col_map: Sequence[ColumnIndex], buffer: list[list[Measurement]]
) -> FloatMatrix | None:
    if len(row) < len(col_map):
        return None
    buffer.append([parse_finite_float(row[index]) for index in col_map])
    if len(buffer) < study_config().external.windows_per_episode:
        return None
    episode = sanitize_episode(buffer)
    buffer.clear()
    return episode


def _read_file_episodes(path: Path, limit: ItemCount, target: _FileTarget) -> ItemCount:
    buffer: list[list[Measurement]] = []
    taken = 0
    with path.open(encoding=TextEncoding.UTF8) as handle:
        reader = csv.reader(handle)
        header = [CsvHeader(col) for col in next(reader, list[CsvHeader]())]
        col_map = _column_indices(header)
        for raw_row in reader:
            row = [CsvToken(cell) for cell in raw_row]
            episode = _read_row(row, col_map, buffer)
            if episode is not None:
                target.episodes.append(episode)
                target.buckets.append(target.bucket)
                taken += 1
                if taken >= limit:
                    break
    return ItemCount(taken)


def _collect_split(split: ExternalSubdir, caps: Mapping[TrafficBucket, ItemCount]) -> ExternalSite:
    files = ciciomt_csv_files(split)
    win_per_ep = study_config().external.windows_per_episode
    by_bucket: dict[TrafficBucket, list[Path]] = defaultdict(list)
    for path in files:
        bucket = _ciciomt_bucket(path)
        if bucket in caps:
            by_bucket[bucket].append(path)
    episodes: list[FloatMatrix] = []
    buckets: list[TrafficBucket] = []
    for bucket, bucket_files in sorted(by_bucket.items()):
        total_cap = caps[bucket]
        per_file = max(1, -(-total_cap // len(bucket_files)))
        taken_bucket = 0
        for path in bucket_files:
            if taken_bucket >= total_cap:
                break
            limit = ItemCount(min(per_file, total_cap - taken_bucket))
            taken_bucket += _read_file_episodes(path, limit, _FileTarget(episodes, buckets, bucket))
    if not episodes:
        raise DataIntegrityError(f"CICIoMT2024 {split} split produced no episodes")
    lengths = np.full(len(episodes), win_per_ep, dtype=np.int64)
    return ExternalSite(Panels(np.vstack(episodes), lengths), tuple(buckets), None)


@step
def build_ciciomt() -> ExternalCohort:
    rules = study_config().external
    attack_buckets = (
        TrafficBucket.MQTT,
        TrafficBucket.RECON,
        TrafficBucket.ARP,
        TrafficBucket.SYN_DOS,
        TrafficBucket.UDP_DOS,
        TrafficBucket.ICMP_DOS,
        TrafficBucket.TCP_DOS,
    )
    cal_caps = {TrafficBucket.BENIGN: ItemCount(rules.benign_cap)}
    test_caps: dict[TrafficBucket, ItemCount] = {TrafficBucket.BENIGN: ItemCount(rules.benign_cap)}
    for bucket in attack_buckets:
        test_caps[bucket] = ItemCount(rules.attack_cap)
    cal_site = _collect_split(ExternalSubdir.TRAIN, cal_caps)
    test_site = _collect_split(ExternalSubdir.TEST, test_caps)
    columns = tuple(study_config().contract.network_columns)
    return ExternalCohort(ExternalDataset.CICIOMT_2024, columns, (test_site,), cal_site.panels)

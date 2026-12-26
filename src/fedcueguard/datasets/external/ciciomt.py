import csv
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.external.parsing import (
    parse_finite_float,
    sanitize_episode,
    slice_site_panels,
)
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


def _shard_indices(
    site: ExternalSite, cal_cut: ItemCount, count: ItemCount
) -> tuple[list[ItemCount], ...]:
    by_bucket: dict[TrafficBucket, list[ItemCount]] = defaultdict(list)
    benign_seen = 0
    for idx, bucket in enumerate(site.buckets):
        if bucket is TrafficBucket.BENIGN and benign_seen < cal_cut:
            benign_seen += 1
            continue
        by_bucket[bucket].append(ItemCount(idx))
    rng = np.random.default_rng(study_config().calibration_curve.seed)
    shards: tuple[list[ItemCount], ...] = tuple([] for _ in range(count))
    pos = 0
    for bucket in sorted(by_bucket):
        group = by_bucket[bucket]
        for item in rng.permutation(len(group)).flat:
            shards[pos % count].append(group[item.item()])
            pos += 1
    return shards


def _split_train_sites(
    site: ExternalSite, count: ItemCount
) -> tuple[Panels, tuple[ExternalSite, ...]]:
    benign = [ItemCount(idx) for idx, b in enumerate(site.buckets) if b is TrafficBucket.BENIGN]
    cal_cut = ItemCount(max(1, len(benign) // 2))
    calibration = slice_site_panels(site, benign[:cal_cut])
    shards = _shard_indices(site, cal_cut, count)
    sites: list[ExternalSite] = []
    for shard in shards:
        if not shard:
            raise DataIntegrityError("CICIoMT2024 train split produced an empty site shard")
        ordered = sorted(shard)
        buckets = tuple(site.buckets[idx] for idx in ordered)
        sites.append(ExternalSite(slice_site_panels(site, ordered), buckets, None))
    return calibration, tuple(sites)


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
    train_caps: dict[TrafficBucket, ItemCount] = {
        TrafficBucket.BENIGN: ItemCount(rules.benign_cap * 2)
    }
    test_caps: dict[TrafficBucket, ItemCount] = {TrafficBucket.BENIGN: ItemCount(rules.benign_cap)}
    for bucket in attack_buckets:
        train_caps[bucket] = ItemCount(rules.attack_cap)
        test_caps[bucket] = ItemCount(rules.attack_cap)
    train_site = _collect_split(ExternalSubdir.TRAIN, train_caps)
    cal_panel, train_sites = _split_train_sites(train_site, ItemCount(rules.site_count - 1))
    test_site = _collect_split(ExternalSubdir.TEST, test_caps)
    columns = tuple(study_config().contract.network_columns)
    return ExternalCohort(
        ExternalDataset.CICIOMT_2024, columns, (test_site, *train_sites), cal_panel
    )

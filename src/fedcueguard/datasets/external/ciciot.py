import csv
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.external.parsing import parse_finite_float, sanitize_episode
from fedcueguard.paths import ciciot_csv_files
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    BucketToken,
    ColumnName,
    CsvToken,
    DataIntegrityError,
    ExternalCohort,
    ExternalDataset,
    ExternalSite,
    FloatMatrix,
    ItemCount,
    Measurement,
    Panels,
    TextEncoding,
    TrafficBucket,
)


@dataclass(frozen=True, slots=True)
class _SiteCollector:
    caps: Mapping[TrafficBucket, ItemCount]
    buffers: dict[TrafficBucket, list[list[Measurement]]]
    episodes: list[FloatMatrix]
    buckets: list[TrafficBucket]
    counts: dict[TrafficBucket, ItemCount]


def _bucket_for(label: CsvToken) -> TrafficBucket:
    upper = label.strip().upper()
    if upper == BucketToken.BENIGN:
        return TrafficBucket.BENIGN
    token_map = (
        (BucketToken.MIRAI, TrafficBucket.MIRAI),
        (BucketToken.SYN, TrafficBucket.SYN_DOS),
        (BucketToken.UDP, TrafficBucket.UDP_DOS),
        (BucketToken.ICMP, TrafficBucket.ICMP_DOS),
    )
    for token, bucket in token_map:
        if token in upper:
            return bucket
    tcp_tokens = (
        BucketToken.TCP,
        BucketToken.PSHACK,
        BucketToken.RSTFIN,
        BucketToken.ACK,
        BucketToken.SLOWLORIS,
    )
    return (
        TrafficBucket.TCP_DOS
        if any(token in upper for token in tcp_tokens)
        else TrafficBucket.OTHER_ATTACK
    )


def _consume_ciciot_row(
    row: Sequence[CsvToken], expected: Sequence[ColumnName], state: _SiteCollector
) -> None:
    if len(row) != len(expected) + 1:
        return
    bucket = _bucket_for(row[-1])
    if bucket not in state.caps or state.counts[bucket] >= state.caps[bucket]:
        return
    state.buffers[bucket].append([parse_finite_float(cell) for cell in row[:-1]])
    win_per_ep = study_config().external.windows_per_episode
    if len(state.buffers[bucket]) == win_per_ep:
        state.episodes.append(sanitize_episode(state.buffers[bucket]))
        state.buckets.append(bucket)
        state.buffers[bucket].clear()
        state.counts[bucket] = ItemCount(state.counts[bucket] + 1)


def _collect_site(files: tuple[Path, ...], caps: Mapping[TrafficBucket, ItemCount]) -> ExternalSite:
    expected = study_config().contract.network_columns
    win_per_ep = study_config().external.windows_per_episode
    state = _SiteCollector(caps, defaultdict(list), [], [], defaultdict(lambda: ItemCount(0)))
    for path in files:
        if all(state.counts[bucket] >= cap for bucket, cap in caps.items()):
            break
        with path.open(encoding=TextEncoding.UTF8) as handle:
            reader = csv.reader(handle)
            header = [ColumnName(item) for item in next(reader, list[CsvToken]())]
            if tuple(header[:-1]) != expected:
                raise DataIntegrityError(f"Unexpected CIC-IoT-2023 CSV columns in {path}")
            for raw_row in reader:
                _consume_ciciot_row([CsvToken(cell) for cell in raw_row], expected, state)
    if not state.episodes:
        raise DataIntegrityError("CIC-IoT-2023 site produced no complete episodes")
    lengths = np.full(len(state.episodes), win_per_ep, dtype=np.int64)
    return ExternalSite(Panels(np.vstack(state.episodes), lengths), tuple(state.buckets), None)


@step
def build_ciciot() -> ExternalCohort:
    files = ciciot_csv_files()
    site_count = study_config().external.site_count
    if len(files) < site_count:
        raise DataIntegrityError(f"Expected at least {site_count} CIC-IoT-2023 CSV files")
    rules = study_config().external
    attack_buckets = (
        TrafficBucket.MIRAI,
        TrafficBucket.SYN_DOS,
        TrafficBucket.UDP_DOS,
        TrafficBucket.ICMP_DOS,
        TrafficBucket.TCP_DOS,
        TrafficBucket.OTHER_ATTACK,
    )
    caps: dict[TrafficBucket, ItemCount] = {TrafficBucket.BENIGN: ItemCount(rules.benign_cap)}
    for bucket in attack_buckets:
        caps[bucket] = ItemCount(rules.attack_cap)
    chunks = [
        tuple(files[pos.item()] for pos in chunk.flat)
        for chunk in np.array_split(np.arange(len(files)), site_count)
    ]
    sites = tuple(_collect_site(chunk, caps) for chunk in chunks)
    columns = tuple(study_config().contract.network_columns)
    return ExternalCohort(ExternalDataset.CIC_IOT_2023, columns, sites, None)

import csv
import itertools
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.external.cohorts.episodes import (
    Collector,
    add_row,
    merge_collectors,
    new_collector,
    parse_token,
    require_attacks,
)
from fedcueguard.types import (
    ColumnName,
    CsvToken,
    ExternalDataset,
    ExternalSite,
    ItemCount,
    PositionRule,
    TextEncoding,
    TrafficBucket,
)


def read_head(path: Path, limit: ItemCount) -> tuple[list[ColumnName], list[list[CsvToken]]]:
    with path.open(encoding=TextEncoding.UTF8, errors="replace", newline="") as handle:
        reader = csv.reader(handle)
        header = [ColumnName(item) for item in next(reader, list[str]())]
        rows = [
            [CsvToken(cell) for cell in raw]
            for raw in itertools.islice(reader, limit)
            if len(raw) == len(header)
        ]
    return header, rows


def _quotas(buckets: Sequence[TrafficBucket]) -> dict[TrafficBucket, ItemCount]:
    rules = study_config().external
    counts = Counter(buckets)
    return {
        bucket: ItemCount(
            -(-(rules.benign_cap if bucket is TrafficBucket.BENIGN else rules.attack_cap) // count)
        )
        for bucket, count in counts.items()
    }


def _site_states(
    path: Path, bucket: TrafficBucket, quota: ItemCount, rule: PositionRule
) -> list[Collector]:
    sites = study_config().external.site_count
    rows_per_site = quota * study_config().external.windows_per_episode
    header, rows = read_head(path, ItemCount(sites * rows_per_site))
    positions = rule(header)
    states: list[Collector] = []
    for chunk in np.array_split(np.arange(len(rows)), sites):
        state = new_collector({bucket: quota})
        for index in chunk.flat:
            raw = rows[index.item()]
            add_row(state, bucket, [parse_token(raw[pos]) for pos in positions])
        states.append(state)
    return states


def chronological_cohort(
    dataset: ExternalDataset,
    files: Sequence[Path],
    buckets: Sequence[TrafficBucket],
    rule: PositionRule,
) -> tuple[tuple[ExternalSite, ...], tuple[ColumnName, ...]]:
    quotas = _quotas(buckets)
    per_site: list[list[Collector]] = [[] for _ in range(study_config().external.site_count)]
    for path, bucket in zip(files, buckets, strict=True):
        for site, state in zip(
            per_site, _site_states(path, bucket, quotas[bucket], rule), strict=True
        ):
            site.append(state)
    sites = tuple(merge_collectors(states, dataset) for states in per_site)
    require_attacks(sites, dataset)
    header, _ = read_head(files[0], ItemCount(0))
    return sites, tuple(header[pos] for pos in rule(header))

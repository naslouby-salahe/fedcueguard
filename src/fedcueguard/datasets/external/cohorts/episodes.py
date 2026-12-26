import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.external.parsing import parse_signed_float, sanitize_episode
from fedcueguard.types import (
    CsvToken,
    DataIntegrityError,
    ExternalDataset,
    ExternalSite,
    FloatMatrix,
    ItemCount,
    Panels,
    SignedMeasurement,
    Switch,
    TrafficBucket,
)

_HEX_TOKEN = re.compile(r"^0[xX](?P<digits>[0-9a-fA-F]+)$")


@dataclass(frozen=True, slots=True)
class Collector:
    caps: Mapping[TrafficBucket, ItemCount]
    buffers: dict[TrafficBucket, list[list[SignedMeasurement]]]
    episodes: list[FloatMatrix]
    buckets: list[TrafficBucket]
    counts: dict[TrafficBucket, ItemCount]


def new_collector(caps: Mapping[TrafficBucket, ItemCount]) -> Collector:
    return Collector(
        caps,
        {bucket: [] for bucket in caps},
        [],
        [],
        {bucket: ItemCount(0) for bucket in caps},
    )


def shared_caps(
    buckets: Sequence[TrafficBucket], benign_sources: ItemCount, attack_sources: ItemCount
) -> dict[TrafficBucket, ItemCount]:
    rules = study_config().external
    return {
        bucket: ItemCount(
            -(-rules.benign_cap // max(1, benign_sources))
            if bucket is TrafficBucket.BENIGN
            else -(-rules.attack_cap // max(1, attack_sources))
        )
        for bucket in buckets
    }


def accepts(state: Collector, bucket: TrafficBucket) -> Switch:
    return Switch(bucket in state.caps and state.counts[bucket] < state.caps[bucket])


def is_full(state: Collector) -> bool:
    return all(state.counts[bucket] >= cap for bucket, cap in state.caps.items())


def parse_token(token: CsvToken) -> SignedMeasurement:
    found = _HEX_TOKEN.match(token.strip())
    if found is None:
        return parse_signed_float(token)
    digits = found.group("digits")
    padded = digits.rjust(len(digits) + len(digits) % 2, "0")
    return SignedMeasurement(int.from_bytes(bytes.fromhex(padded), "big"))


def add_row(state: Collector, bucket: TrafficBucket, row: list[SignedMeasurement]) -> None:
    if not accepts(state, bucket):
        return
    state.buffers[bucket].append(row)
    if len(state.buffers[bucket]) == study_config().external.windows_per_episode:
        state.episodes.append(sanitize_episode(state.buffers[bucket]))
        state.buckets.append(bucket)
        state.buffers[bucket].clear()
        state.counts[bucket] = ItemCount(state.counts[bucket] + 1)


@dataclass(frozen=True, slots=True)
class _Ranked:
    rank: ItemCount
    source: ItemCount
    episode: FloatMatrix
    bucket: TrafficBucket


def merge_collectors(states: Sequence[Collector], dataset: ExternalDataset) -> ExternalSite:
    ranked = sorted(
        (
            _Ranked(ItemCount(rank), ItemCount(source), episode, bucket)
            for source, state in enumerate(states)
            for rank, (episode, bucket) in enumerate(
                zip(state.episodes, state.buckets, strict=True)
            )
        ),
        key=lambda item: (item.rank, item.source),
    )
    if not ranked:
        raise DataIntegrityError(f"{dataset} site produced no complete episodes")
    lengths = np.full(len(ranked), study_config().external.windows_per_episode, dtype=np.int64)
    windows = np.vstack([item.episode for item in ranked])
    return ExternalSite(Panels(windows, lengths), tuple(item.bucket for item in ranked), None)


def require_attacks(sites: Sequence[ExternalSite], dataset: ExternalDataset) -> None:
    for site in sites:
        has_benign = any(bucket is TrafficBucket.BENIGN for bucket in site.buckets)
        has_attack = any(bucket is not TrafficBucket.BENIGN for bucket in site.buckets)
        if not (has_benign and has_attack):
            raise DataIntegrityError(f"A {dataset} site needs benign and attack episodes")

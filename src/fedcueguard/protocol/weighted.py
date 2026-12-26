import math
import struct
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.learning.adaptive_ferns import EpisodeMasses
from fedcueguard.learning.ferns import Coverage
from fedcueguard.learning.residual import pool_weighted_summaries, weighted_exposure_histogram
from fedcueguard.protocol.detector import decode_upload, encode_upload
from fedcueguard.types import (
    ByteCount,
    FloatMatrix,
    FloatVector,
    ItemCount,
    PackFormat,
    ProtocolError,
    ScoreValue,
    Switch,
    UploadBytes,
    WireFormat,
)


@dataclass(frozen=True, slots=True)
class PooledUpload:
    summary: FloatMatrix
    size: ByteCount


def encode_weighted(coverage: Coverage, masses: EpisodeMasses) -> UploadBytes:
    header = struct.pack(PackFormat.MASSES, masses.positive.sum(), masses.negative.sum())
    return UploadBytes(header + encode_upload(weighted_exposure_histogram(coverage, masses)))


def pool_uploads(
    payloads: Sequence[UploadBytes], cells: ItemCount, weighted: Switch
) -> PooledUpload:
    offset = struct.calcsize(PackFormat.MASSES) if weighted else 0
    summaries: list[FloatMatrix] = []
    positive: list[ScoreValue] = []
    negative: list[ScoreValue] = []
    for packet in payloads:
        if len(packet) < offset:
            raise ProtocolError("Missing class masses")
        if weighted:
            pair: FloatVector = np.frombuffer(packet[:offset], dtype=WireFormat.THRESHOLD)
            pos = pair.item(0)
            neg = pair.item(1)
            if not (math.isfinite(pos) and math.isfinite(neg) and min(pos, neg) >= 0):
                raise ProtocolError("Invalid class masses")
            positive.append(ScoreValue(pos))
            negative.append(ScoreValue(neg))
        summaries.append(decode_upload(UploadBytes(packet[offset:]), cells))
    if not summaries:
        raise ProtocolError("No source histograms")
    summary = (
        pool_weighted_summaries(summaries, positive, negative)
        if weighted
        else np.mean(summaries, axis=0)
    )
    return PooledUpload(summary, ByteCount(sum(map(len, payloads))))


def exchange_histograms(
    coverage: Sequence[Coverage], masses: Sequence[EpisodeMasses], weighted: Switch
) -> PooledUpload:
    packets = [
        encode_weighted(cov, mass)
        if weighted
        else encode_upload(weighted_exposure_histogram(cov, mass))
        for cov, mass in zip(coverage, masses, strict=True)
    ]
    if not coverage:
        raise ProtocolError("Empty coverage")
    return pool_uploads(packets, ItemCount(coverage[0].cells), weighted)

import math
import struct
from dataclasses import dataclass

import numpy as np

from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.studies.targets import site_target
from fedcueguard.experiment.support import HeldOut, passed_senders, training_sites
from fedcueguard.learning.calibration import calibration_threshold, run_maxima
from fedcueguard.learning.forest import encode_forest
from fedcueguard.paths import edge_model_path, edge_reference_path
from fedcueguard.protocol.donor import DonorField
from fedcueguard.runtime.storage import write_bytes
from fedcueguard.types import (
    ByteCount,
    DetectorBytes,
    EdgeModel,
    FileName,
    FloatMatrix,
    FrozenRecord,
    ItemCount,
    LeafCap,
    Lesson,
    OperatingPoint,
    PackFormat,
    RotationLab,
    ScoreValue,
    SiteIndex,
    TeachingRule,
    TreeBytes,
)


class EdgeModelMetrics(FrozenRecord):
    model: EdgeModel
    wire_bytes: ByteCount
    alerts: ItemCount
    threshold: ScoreValue | None


@dataclass(frozen=True, slots=True)
class RotationTarget:
    tag: FileName
    manifest: SplitManifest
    held: HeldOut
    n_test: ItemCount


@dataclass(frozen=True, slots=True)
class ForestSpec:
    model: EdgeModel
    rule: TeachingRule
    leaves: LeafCap | None


def pack_forest(packets: tuple[TreeBytes, ...], threshold: ScoreValue | None) -> DetectorBytes:
    cutoff = math.inf if threshold is None else threshold
    header = struct.pack(PackFormat.FOREST_HEADER, len(packets), cutoff)
    chunks = [struct.pack(PackFormat.FOREST_NODE_LEN, len(packet)) + packet for packet in packets]
    return DetectorBytes(b"".join([header, *chunks]))


def export_forest(
    programs: Programs, screen: SenderReport, target: RotationTarget, spec: ForestSpec
) -> EdgeModelMetrics:
    sites = training_sites(programs, target.manifest)
    passed = frozenset(passed_senders(screen, target.manifest.rotation))
    field = DonorField(sites.views, passed, target.manifest.rotation)
    packets: list[TreeBytes] = []
    replayed_parts: list[FloatMatrix] = []
    for index, view in enumerate(sites.views):
        provider = RotationLab(rotation=target.manifest.rotation, lab=view.lab)
        lesson = Lesson(sites.panels[index], site_target(field, SiteIndex(index), spec.rule))
        site_packets, replayed = encode_forest(lesson, target.held.windows, provider, spec.leaves)
        packets.extend(site_packets)
        replayed_parts.append(replayed)
    scores = np.mean(np.concatenate(replayed_parts, axis=0), axis=0, dtype=np.float64)
    peaks = run_maxima(scores[target.n_test :], target.held.calibration)
    threshold = calibration_threshold(peaks, OperatingPoint.MARGINAL)
    cutoff = math.inf if threshold is None else threshold
    test_scores = scores[: target.n_test]
    packed = pack_forest(tuple(packets), threshold)
    write_bytes(edge_model_path(spec.model, target.tag), packed)
    write_bytes(
        edge_reference_path(spec.model, target.tag),
        DetectorBytes(np.ascontiguousarray(test_scores, dtype=PackFormat.FLOAT64_LE).tobytes()),
    )
    return EdgeModelMetrics(
        model=spec.model,
        wire_bytes=ByteCount(len(packed)),
        alerts=ItemCount((test_scores > cutoff).sum(dtype=np.int64).item()),
        threshold=threshold,
    )

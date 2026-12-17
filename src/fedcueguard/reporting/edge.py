import math
import struct
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.experiment.compact import ReleaseSpec, release_detector_cycles
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.studies.targets import site_target
from fedcueguard.experiment.support import (
    HeldOut,
    held_out,
    passed_senders,
    training_sites,
)
from fedcueguard.learning.calibration import calibration_threshold, run_maxima
from fedcueguard.learning.forest import encode_forest
from fedcueguard.paths import (
    edge_meta_path,
    edge_model_path,
    edge_reference_path,
    edge_windows_path,
)
from fedcueguard.protocol.detector import detector_scores, encode_detector
from fedcueguard.protocol.donor import DonorField
from fedcueguard.runtime.storage import write_bytes, write_record
from fedcueguard.types import (
    Architecture,
    ByteCount,
    CycleCount,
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
    Repetition,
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


class EdgeRotationMeta(FrozenRecord):
    tag: FileName
    seed: ItemCount
    recipient: Architecture
    n_windows: ItemCount
    n_cols: ItemCount
    models: tuple[EdgeModelMetrics, ...]


class EdgeSummary(FrozenRecord):
    model_count: ItemCount
    rotations: tuple[EdgeRotationMeta, ...]


@dataclass(frozen=True, slots=True)
class _RotationTarget:
    tag: FileName
    manifest: SplitManifest
    held: HeldOut
    n_test: ItemCount


@dataclass(frozen=True, slots=True)
class _ForestSpec:
    model: EdgeModel
    rule: TeachingRule
    leaves: LeafCap | None


@dataclass(frozen=True, slots=True)
class _NamedManifest:
    tag: FileName
    manifest: SplitManifest


@dataclass(frozen=True, slots=True)
class _CompactSpec:
    model: EdgeModel
    cycles: CycleCount


def _target_rotations(splits: SplitReport) -> tuple[_NamedManifest, ...]:
    by_rotation = {manifest.rotation: manifest for manifest in splits.manifests}
    preferred = study_config().edge.rotations
    if all(rotation in by_rotation for rotation in preferred):
        return tuple(
            _NamedManifest(
                FileName(f"s{rotation.seed}_{rotation.recipient}"), by_rotation[rotation]
            )
            for rotation in preferred
        )
    wanted = {rotation.recipient for rotation in preferred}
    seen: set[Architecture] = set()
    chosen: list[_NamedManifest] = []
    for manifest in splits.manifests:
        recipient = manifest.rotation.recipient
        if recipient in wanted and recipient not in seen:
            seen.add(recipient)
            chosen.append(
                _NamedManifest(FileName(f"s{manifest.rotation.seed}_{recipient}"), manifest)
            )
    return tuple(chosen)


def _write_windows(tag: FileName, windows: FloatMatrix) -> None:
    matrix = np.ascontiguousarray(windows, dtype=PackFormat.FLOAT32_LE)
    payload = (
        struct.pack(PackFormat.WINDOW_SHAPE, matrix.shape[0], matrix.shape[1]) + matrix.tobytes()
    )
    write_bytes(edge_windows_path(tag), DetectorBytes(payload))


def _pack_forest(packets: tuple[TreeBytes, ...], threshold: ScoreValue | None) -> DetectorBytes:
    cutoff = math.inf if threshold is None else threshold
    header = struct.pack(PackFormat.FOREST_HEADER, len(packets), cutoff)
    chunks = [struct.pack(PackFormat.FOREST_NODE_LEN, len(packet)) + packet for packet in packets]
    return DetectorBytes(b"".join([header, *chunks]))


def _export_compact(
    programs: Programs, screen: SenderReport, target: _RotationTarget, spec: _CompactSpec
) -> EdgeModelMetrics:
    layout = study_config().compact.first_layout
    released = release_detector_cycles(
        programs,
        target.manifest,
        screen,
        ReleaseSpec(Repetition(layout), spec.cycles),
    )
    raw = encode_detector(released.detector)
    test_windows = target.held.windows[: target.n_test].astype(np.float64)
    scores = detector_scores(released.detector, test_windows)
    threshold = released.detector.threshold
    cutoff = math.inf if threshold is None else threshold
    write_bytes(edge_model_path(spec.model, target.tag), raw)
    write_bytes(
        edge_reference_path(spec.model, target.tag),
        DetectorBytes(np.ascontiguousarray(scores, dtype=PackFormat.FLOAT64_LE).tobytes()),
    )
    return EdgeModelMetrics(
        model=spec.model,
        wire_bytes=ByteCount(len(raw)),
        alerts=ItemCount((scores > cutoff).sum(dtype=np.int64).item()),
        threshold=threshold,
    )


def _export_forest(
    programs: Programs, screen: SenderReport, target: _RotationTarget, spec: _ForestSpec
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
    packed = _pack_forest(tuple(packets), threshold)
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


def export_edge_fixtures(
    programs: Programs, splits: SplitReport, screen: SenderReport
) -> EdgeSummary:
    rules = study_config()
    compact_specs = (
        _CompactSpec(EdgeModel.COMPACT_3C, rules.compact.cycles),
        _CompactSpec(EdgeModel.COMPACT_2C, rules.edge.secondary_cycles),
    )
    forest_specs = (
        _ForestSpec(EdgeModel.FOREST_10, TeachingRule.PAIR, rules.profiles.small_leaves),
        _ForestSpec(EdgeModel.FOREST_16, TeachingRule.DONOR, None),
    )
    rotations: list[EdgeRotationMeta] = []
    for item in _target_rotations(splits):
        held = held_out(programs, item.manifest)
        n_test = ItemCount(held.lengths.sum(dtype=np.int64).item())
        test_win = held.windows[:n_test]
        _write_windows(item.tag, test_win)
        target = _RotationTarget(item.tag, item.manifest, held, n_test)
        metrics = tuple(
            [_export_compact(programs, screen, target, spec) for spec in compact_specs]
            + [_export_forest(programs, screen, target, spec) for spec in forest_specs]
        )
        meta = EdgeRotationMeta(
            tag=item.tag,
            seed=ItemCount(item.manifest.rotation.seed),
            recipient=item.manifest.rotation.recipient,
            n_windows=n_test,
            n_cols=ItemCount(len(test_win.T)),
            models=metrics,
        )
        write_record(edge_meta_path(item.tag), meta)
        rotations.append(meta)
    total = ItemCount(sum(len(rotation.models) for rotation in rotations))
    return EdgeSummary(model_count=total, rotations=tuple(rotations))

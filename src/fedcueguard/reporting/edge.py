import math
import struct
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.experiment.adaptive.fit import dev_adaptive_spec, release_adaptive_detector
from fedcueguard.experiment.compact import ReleaseSpec, release_detector_cycles
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.support import (
    held_out,
)
from fedcueguard.paths import (
    edge_meta_path,
    edge_model_path,
    edge_reference_path,
    edge_windows_path,
)
from fedcueguard.protocol.detector import (
    adaptive_detector_scores,
    detector_scores,
    encode_adaptive_detector,
    encode_detector,
)
from fedcueguard.reporting.edge_forest import (
    EdgeModelMetrics,
    ForestSpec,
    RotationTarget,
    export_forest,
)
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
    PackFormat,
    ReleaseFormat,
    Repetition,
    TeachingRule,
)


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


def _export_compact(
    programs: Programs, screen: SenderReport, target: RotationTarget, spec: _CompactSpec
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


def _export_adaptive(
    programs: Programs, screen: SenderReport, target: RotationTarget
) -> EdgeModelMetrics:
    layout = study_config().compact.first_layout
    released = release_adaptive_detector(
        programs,
        target.manifest,
        screen,
        dev_adaptive_spec(
            target.manifest.rotation.seed, Repetition(layout), ReleaseFormat.ADAPTIVE
        ),
    )
    detector = released.detector
    cycles = CycleCount(len(detector.layout.T) // len(detector.tests))
    raw = encode_adaptive_detector(detector, cycles)
    test_windows = target.held.windows[: target.n_test].astype(np.float32).astype(np.float64)
    scores = adaptive_detector_scores(detector, test_windows)
    threshold = detector.threshold
    cutoff = math.inf if threshold is None else threshold
    write_bytes(edge_model_path(EdgeModel.ADAPTIVE_3C, target.tag), raw)
    write_bytes(
        edge_reference_path(EdgeModel.ADAPTIVE_3C, target.tag),
        DetectorBytes(np.ascontiguousarray(scores, dtype=PackFormat.FLOAT64_LE).tobytes()),
    )
    return EdgeModelMetrics(
        model=EdgeModel.ADAPTIVE_3C,
        wire_bytes=ByteCount(len(raw)),
        alerts=ItemCount((scores > cutoff).sum(dtype=np.int64).item()),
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
        ForestSpec(EdgeModel.FOREST_10, TeachingRule.PAIR, rules.profiles.small_leaves),
        ForestSpec(EdgeModel.FOREST_16, TeachingRule.DONOR, None),
    )
    rotations: list[EdgeRotationMeta] = []
    for item in _target_rotations(splits):
        held = held_out(programs, item.manifest)
        n_test = ItemCount(held.lengths.sum(dtype=np.int64).item())
        test_win = held.windows[:n_test]
        _write_windows(item.tag, test_win)
        target = RotationTarget(item.tag, item.manifest, held, n_test)
        metrics = tuple(
            [_export_compact(programs, screen, target, spec) for spec in compact_specs]
            + [_export_adaptive(programs, screen, target)]
            + [export_forest(programs, screen, target, spec) for spec in forest_specs]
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

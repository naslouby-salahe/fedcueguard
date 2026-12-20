import hashlib
import json
import math
from collections.abc import Sequence

from fedcueguard.config import study_config
from fedcueguard.learning.calibration import calibration_rank, effective_alert_rate
from fedcueguard.protocol.detector import (
    AdaptiveDetector,
    Detector,
    decode_adaptive_detector,
    decode_detector,
)
from fedcueguard.runtime.logs import step
from fedcueguard.runtime.reuse import fingerprint
from fedcueguard.types import (
    ByteCount,
    ColumnName,
    CompactVariant,
    Comparison,
    DataIntegrityError,
    DetectorBytes,
    FileDigest,
    FrozenRecord,
    ItemCount,
    OperatingPoint,
    ReleaseFormat,
    Repetition,
    Rotation,
    SchemaBytes,
    ScoreValue,
    Share,
    Switch,
    TextEncoding,
)


class ReleaseContext(FrozenRecord):
    rotation: Rotation
    layout: Repetition
    variant: CompactVariant
    feedback_sha256: FileDigest | None
    calibration_sha256: FileDigest
    calibration_runs: ItemCount


class _Binding(FrozenRecord):
    context: ReleaseContext
    format: ReleaseFormat
    study: FileDigest
    detector: FileDigest


class ReleaseManifest(ReleaseContext):
    operating_point: OperatingPoint
    format: ReleaseFormat
    binding_sha256: FileDigest
    detector_sha256: FileDigest
    detector_bytes: ByteCount
    schema_sha256: FileDigest
    rank: ItemCount | None
    threshold: ScoreValue | None
    tail_bound: Share | None
    comparison: Comparison


def _digest(data: DetectorBytes | SchemaBytes) -> FileDigest:
    return FileDigest(hashlib.sha256(data).hexdigest())


@step
def schema_digest(columns: Sequence[ColumnName]) -> FileDigest:
    return _digest(SchemaBytes(json.dumps(list(columns)).encode(TextEncoding.UTF8)))


def maxima_digest(maxima: tuple[ScoreValue, ...]) -> FileDigest:
    return _digest(SchemaBytes(json.dumps(maxima).encode(TextEncoding.UTF8)))


def _consistent(runs: ItemCount, threshold: ScoreValue | None) -> ItemCount | None:
    rank = calibration_rank(runs, OperatingPoint.POPULATION_TAIL)
    if (rank is None) != (threshold is None):
        raise DataIntegrityError(
            f"A threshold of {threshold} does not match rank {rank} of {runs} calibration runs"
        )
    return rank


def _bound(runs: ItemCount, rank: ItemCount | None) -> Share | None:
    return effective_alert_rate(runs, rank) if rank is not None else None


def _binding(context: ReleaseContext, detector: FileDigest, profile: ReleaseFormat) -> FileDigest:
    return fingerprint(
        _Binding(
            context=context,
            format=profile,
            study=fingerprint(study_config()),
            detector=detector,
        )
    )


def _decode_profile(data: DetectorBytes, profile: ReleaseFormat) -> Detector | AdaptiveDetector:
    if profile in (
        ReleaseFormat.CYCLIC,
        ReleaseFormat.RESIDUAL,
        ReleaseFormat.GUARDED_RESIDUAL,
        ReleaseFormat.TRAFFIC_SOFT,
        ReleaseFormat.RESIDUAL_WINDOW,
        ReleaseFormat.GUARDED_RESIDUAL_WINDOW,
        ReleaseFormat.TRAFFIC_SOFT_WINDOW,
    ):
        return decode_detector(data)
    detector = decode_adaptive_detector(data)
    rules = study_config().adaptive
    cycles = rules.base_cycles + (0 if profile is ReleaseFormat.LEAN else rules.boost_cycles)
    if len(detector.layout.T) != cycles * len(detector.tests):
        raise DataIntegrityError("Unexpected adaptive cycle count")
    return detector


@step
def bind_release(
    data: DetectorBytes, context: ReleaseContext, profile: ReleaseFormat = ReleaseFormat.CYCLIC
) -> ReleaseManifest:
    detector = _decode_profile(data, profile)
    digest = _digest(data)
    rank = _consistent(context.calibration_runs, detector.threshold)
    return ReleaseManifest(
        operating_point=OperatingPoint.POPULATION_TAIL,
        format=profile,
        binding_sha256=_binding(context, digest, profile),
        rotation=context.rotation,
        layout=context.layout,
        variant=context.variant,
        feedback_sha256=context.feedback_sha256,
        calibration_sha256=context.calibration_sha256,
        calibration_runs=context.calibration_runs,
        detector_sha256=digest,
        detector_bytes=ByteCount(len(data)),
        schema_sha256=schema_digest(study_config().contract.network_columns),
        rank=rank,
        threshold=detector.threshold,
        tail_bound=_bound(context.calibration_runs, rank),
        comparison=Comparison.STRICTLY_ABOVE,
    )


def _context(manifest: ReleaseManifest) -> ReleaseContext:
    return ReleaseContext(
        rotation=manifest.rotation,
        layout=manifest.layout,
        variant=manifest.variant,
        feedback_sha256=manifest.feedback_sha256,
        calibration_sha256=manifest.calibration_sha256,
        calibration_runs=manifest.calibration_runs,
    )


def _matches(expected: ScoreValue | Share | None, found: ScoreValue | Share | None) -> Switch:
    if expected is None or found is None:
        return Switch(expected is found)
    return Switch(math.isclose(expected, found))


@step
def verify_release(manifest: ReleaseManifest, data: DetectorBytes) -> Detector | AdaptiveDetector:
    if len(data) != manifest.detector_bytes or _digest(data) != manifest.detector_sha256:
        raise DataIntegrityError("The detector does not match the digest in its release manifest")
    if manifest.schema_sha256 != schema_digest(study_config().contract.network_columns):
        raise DataIntegrityError("The release was built for another network schema")
    if (
        manifest.operating_point is not OperatingPoint.POPULATION_TAIL
        or manifest.binding_sha256
        != _binding(_context(manifest), manifest.detector_sha256, manifest.format)
    ):
        raise DataIntegrityError(
            "Release binding disagrees with the context or study configuration"
        )
    detector = _decode_profile(data, manifest.format)
    if not _matches(detector.threshold, manifest.threshold):
        raise DataIntegrityError("The threshold in the manifest differs from the detector")
    if _consistent(manifest.calibration_runs, detector.threshold) != manifest.rank:
        raise DataIntegrityError("The calibration rank in the manifest is not the one required")
    if not _matches(_bound(manifest.calibration_runs, manifest.rank), manifest.tail_bound):
        raise DataIntegrityError("The release tail bound in the manifest is not the one required")
    return detector

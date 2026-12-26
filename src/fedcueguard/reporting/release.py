from dataclasses import dataclass
from pathlib import Path

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.experiment.adaptive.fit import dev_adaptive_spec, release_adaptive_detector
from fedcueguard.experiment.adaptive.residual_fit import (
    release_compact_profile,
    release_variant,
)
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.paths import (
    detector_path,
    edge_report_path,
    feedback_path,
    manifest_path,
    release_directory,
)
from fedcueguard.protocol.detector import encode_adaptive_detector, encode_detector
from fedcueguard.protocol.release import (
    ReleaseContext,
    ReleaseManifest,
    bind_release,
    maxima_digest,
    verify_release,
)
from fedcueguard.protocol.request import (
    BenignHistory,
    Predictions,
    parse_request,
    predict,
    render_predictions,
    validate_request,
)
from fedcueguard.reporting.edge import EdgeSummary, export_edge_fixtures
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.runtime.storage import read_record, write_bytes, write_record, write_text
from fedcueguard.types import (
    CycleCount,
    DataIntegrityError,
    DetectorBytes,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
    PrefixPlan,
    ReleaseFormat,
    Repetition,
    Rotation,
    TableText,
    TextEncoding,
    Verdict,
)


def _manifest_of(splits: SplitReport, rotation: Rotation) -> SplitManifest:
    for manifest in splits.manifests:
        if manifest.rotation == rotation:
            return manifest
    raise DataIntegrityError(f"There is no split for {rotation}")


def _present(path: Path) -> Path:
    if not path.is_file():
        raise DataIntegrityError(f"There is no file at {path}")
    return path


@dataclass(frozen=True, slots=True)
class ReleasePlan:
    layout: Repetition
    profile: ReleaseFormat


@stage
def release_model(
    programs: Programs, splits: SplitReport, rotation: Rotation, plan: ReleasePlan
) -> ReleaseManifest:
    manifest = _manifest_of(splits, rotation)
    screen = screen_senders(programs, splits)
    static = plan.profile in (
        ReleaseFormat.RESIDUAL,
        ReleaseFormat.GUARDED_RESIDUAL,
        ReleaseFormat.TRAFFIC_SOFT,
        ReleaseFormat.RESIDUAL_WINDOW,
        ReleaseFormat.GUARDED_RESIDUAL_WINDOW,
        ReleaseFormat.TRAFFIC_SOFT_WINDOW,
    )
    if static or plan.profile is ReleaseFormat.CYCLIC:
        released = release_compact_profile(
            programs, manifest, screen, PrefixPlan(rotation, plan.layout, plan.profile)
        )
        data = encode_detector(released.detector)
    else:
        spec = dev_adaptive_spec(rotation.seed, plan.layout, plan.profile)
        released = release_adaptive_detector(programs, manifest, screen, spec)
        detector = released.detector
        data = encode_adaptive_detector(
            detector, CycleCount(len(detector.layout.T) // len(detector.tests))
        )
    feedback = (
        not static
        and study_config().calibration.aci_step
        and released.detector.threshold is not None
    )
    context = ReleaseContext(
        feedback_sha256=maxima_digest(released.maxima) if feedback else None,
        rotation=rotation,
        layout=plan.layout,
        variant=release_variant(plan.profile),
        calibration_sha256=study_config().expected_manifests[rotation.seed][rotation.recipient],
        calibration_runs=released.calibration_runs,
    )
    bound = bind_release(data, context, plan.profile)
    directory = release_directory(rotation, plan.profile)
    write_bytes(detector_path(directory), data)
    write_record(manifest_path(directory), bound)
    if feedback:
        history = BenignHistory(
            detector_sha256=bound.detector_sha256, calibration=released.maxima, verified=()
        )
        write_record(feedback_path(rotation, plan.profile), history)
    emit(
        LogLevel.INFO,
        LogEvent.RELEASE_WRITTEN,
        {LogField.KEY: bound.detector_sha256, LogField.TOTAL: bound.calibration_runs},
    )
    return bound


@stage
def predict_windows(
    directory: Path, request: Path, output: Path, feedback: Path | None = None
) -> Predictions:
    manifest = read_record(_present(manifest_path(directory)), ReleaseManifest)
    data = DetectorBytes(_present(detector_path(directory)).read_bytes())
    detector = verify_release(manifest, data)
    found = parse_request(TableText(_present(request).read_text(encoding=TextEncoding.UTF8)))
    validate_request(found, manifest)
    history = read_record(_present(feedback), BenignHistory) if feedback is not None else None
    if history is not None and (
        history.detector_sha256 != manifest.detector_sha256
        or maxima_digest(history.calibration) != manifest.feedback_sha256
        or len(history.calibration) != manifest.calibration_runs
    ):
        raise DataIntegrityError(
            "Feedback disagrees with the release detector or calibration maxima"
        )
    predictions = predict(detector, found, history, manifest.format)
    write_text(output, render_predictions(predictions))
    emit(
        LogLevel.INFO,
        LogEvent.PREDICTIONS_WRITTEN,
        {
            LogField.TOTAL: ItemCount(len(predictions.scores)),
            LogField.ALERTS: ItemCount(predictions.verdicts.count(Verdict.ALERT)),
        },
    )
    return predictions


@stage
def export_edge(programs: Programs, splits: SplitReport) -> EdgeSummary:
    screen = screen_senders(programs, splits)
    summary = export_edge_fixtures(programs, splits, screen)
    write_record(edge_report_path(), summary)
    emit(LogLevel.INFO, LogEvent.EDGE_EXPORTED, {LogField.TOTAL: ItemCount(len(summary.rotations))})
    return summary

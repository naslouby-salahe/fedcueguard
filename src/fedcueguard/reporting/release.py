from pathlib import Path

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.experiment.compact import release_detector
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.paths import detector_path, manifest_path, release_directory
from fedcueguard.protocol.detector import encode_detector
from fedcueguard.protocol.release import (
    ReleaseContext,
    ReleaseManifest,
    bind_release,
    verify_release,
)
from fedcueguard.protocol.request import (
    Predictions,
    parse_request,
    predict,
    render_predictions,
    validate_request,
)
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.runtime.storage import read_record, write_bytes, write_record, write_text
from fedcueguard.types import (
    DataIntegrityError,
    DetectorBytes,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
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


@stage
def release_model(
    programs: Programs, splits: SplitReport, rotation: Rotation, layout: Repetition
) -> ReleaseManifest:
    manifest = _manifest_of(splits, rotation)
    released = release_detector(programs, manifest, screen_senders(programs, splits), layout)
    data = encode_detector(released.detector)
    context = ReleaseContext(
        rotation=rotation,
        layout=layout,
        variant=study_config().compact.released,
        calibration_sha256=study_config().expected_manifests[rotation.seed][rotation.recipient],
        calibration_runs=released.calibration_runs,
    )
    bound = bind_release(data, context)
    directory = release_directory(rotation)
    write_bytes(detector_path(directory), data)
    write_record(manifest_path(directory), bound)
    emit(
        LogLevel.INFO,
        LogEvent.RELEASE_WRITTEN,
        {LogField.KEY: bound.detector_sha256, LogField.TOTAL: bound.calibration_runs},
    )
    return bound


@stage
def predict_windows(directory: Path, request: Path, output: Path) -> Predictions:
    manifest = read_record(_present(manifest_path(directory)), ReleaseManifest)
    data = DetectorBytes(_present(detector_path(directory)).read_bytes())
    detector = verify_release(manifest, data)
    found = parse_request(TableText(_present(request).read_text(encoding=TextEncoding.UTF8)))
    validate_request(found, manifest)
    predictions = predict(detector, found)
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

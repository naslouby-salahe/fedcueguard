from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.learning.calibration import adaptive_verdicts
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.protocol.detector import (
    AdaptiveDetector,
    Detector,
    adaptive_detector_scores,
    detector_scores,
)
from fedcueguard.protocol.release import ReleaseManifest, schema_digest
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ColumnName,
    FileDigest,
    FloatVector,
    FrozenRecord,
    ItemCount,
    ProtocolError,
    ReleaseFormat,
    ScoreValue,
    TableFormat,
    TableText,
    Verdict,
    WindowMatrix,
)


@dataclass(frozen=True, slots=True)
class Request:
    columns: tuple[ColumnName, ...]
    windows: WindowMatrix


@dataclass(frozen=True, slots=True)
class Predictions:
    scores: FloatVector
    verdicts: tuple[Verdict, ...]


class BenignHistory(FrozenRecord):
    detector_sha256: FileDigest
    calibration: tuple[ScoreValue, ...]
    verified: tuple[ScoreValue, ...]


def _numbers(rows: list[TableText], width: ItemCount) -> WindowMatrix:
    try:
        windows = np.loadtxt(rows, delimiter=TableFormat.DELIMITER, dtype=np.float32, ndmin=2)
    except (ValueError, OverflowError) as error:
        raise ProtocolError(f"The windows are not numbers of {width} columns: {error}") from error
    if len(windows.T) != width:
        raise ProtocolError(f"The windows have {len(windows.T)} columns, the header {width}")
    if not np.all(np.isfinite(windows)):
        raise ProtocolError("The windows hold values that are not finite in single precision")
    return windows


@step
def parse_request(text: TableText) -> Request:
    header, *lines = text.splitlines() or [""]
    rows = [TableText(line) for line in lines]
    if not rows:
        raise ProtocolError("A request needs a header line and at least one window")
    columns = tuple(ColumnName(name) for name in header.split(TableFormat.DELIMITER))
    return Request(columns, _numbers(rows, ItemCount(len(columns))))


@step
def validate_request(request: Request, manifest: ReleaseManifest) -> None:
    expected = study_config().contract.network_columns
    if request.columns != expected:
        raise ProtocolError(f"The request columns {request.columns} are not the schema {expected}")
    if schema_digest(request.columns) != manifest.schema_sha256:
        raise ProtocolError("The request schema is not the one this release was built for")


def _verdict(score: ScoreValue, detector: Detector | AdaptiveDetector) -> Verdict:
    if detector.threshold is None:
        return Verdict.ABSTAIN
    return Verdict.ALERT if score > detector.threshold else Verdict.CLEAR


def _request_scores(detector: Detector | AdaptiveDetector, request: Request) -> FloatVector:
    width = len(request.windows.T)
    windows = np.asarray(request.windows, dtype=np.float64)
    if isinstance(detector, AdaptiveDetector):
        if any(test.column >= width for test in detector.tests):
            raise ProtocolError(
                "The adaptive detector reads columns that the request does not have"
            )
        scores = adaptive_detector_scores(detector, windows)
    else:
        if np.max(detector.layout) >= width:
            raise ProtocolError("The detector reads columns that the request does not have")
        scores = detector_scores(detector, windows)
    return scores


@step
def predict(
    detector: Detector | AdaptiveDetector,
    request: Request,
    history: BenignHistory | None = None,
    profile: ReleaseFormat = ReleaseFormat.CYCLIC,
) -> Predictions:
    scores = _request_scores(detector, request)
    if profile in (
        ReleaseFormat.RESIDUAL,
        ReleaseFormat.GUARDED_RESIDUAL,
        ReleaseFormat.TRAFFIC_SOFT,
    ):
        if history is not None:
            raise ProtocolError(
                "Prefix detectors use one complete episode per request without feedback"
            )
        limit = study_config().contract.windows_per_program
        lengths = np.diff(np.append(np.arange(0, scores.size, limit, dtype=np.int64), scores.size))
        scores = prefix_running_mean(scores, lengths, ItemCount(0))
    if history is not None:
        if (
            not history.calibration
            or not study_config().calibration.aci_step
            or detector.threshold is None
        ):
            raise ProtocolError(
                "Adaptive feedback requires calibration peaks, a threshold and an enabled step"
            )
        verdicts = adaptive_verdicts(scores, history.calibration, history.verified)
    else:
        verdicts = tuple(
            _verdict(ScoreValue(scores.item(index)), detector) for index in range(len(scores))
        )
    return Predictions(scores, verdicts)


@step
def render_predictions(predictions: Predictions) -> TableText:
    header = TableFormat.DELIMITER.join((TableFormat.SCORE, TableFormat.VERDICT))
    rows = [
        f"{predictions.scores.item(index):.17g}{TableFormat.DELIMITER}{verdict}"
        for index, verdict in enumerate(predictions.verdicts)
    ]
    return TableText(TableFormat.NEWLINE.join([header, *rows, ""]))

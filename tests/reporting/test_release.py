from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.datasets.programs import load_programs
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.evaluation.compact import CompactReport
from fedcueguard.experiment.support import held_out
from fedcueguard.learning.calibration import calibration_thresholds
from fedcueguard.paths import compact_report_path, detector_path, manifest_path, release_directory
from fedcueguard.protocol.detector import decode_detector, detector_scores
from fedcueguard.protocol.release import ReleaseManifest
from fedcueguard.types import (
    Architecture,
    DataIntegrityError,
    DetectorBytes,
    LogEvent,
    OperatingPoint,
    ProtocolError,
    Repetition,
    Rotation,
    Seed,
    Verdict,
    WindowMatrix,
)
from tests.support.tables import write_signed_tables

ROTATION = Rotation(seed=Seed(41), recipient=Architecture.ARM)


def _release(layout: list[str] | None = None) -> Path:
    result = CliRunner().invoke(app, ["release", "41", "arm", *(layout or [])])
    assert result.exit_code == 0, result.output
    assert LogEvent.RELEASE_WRITTEN in result.output
    return release_directory(ROTATION)


def _request(path: Path, header: str, windows: WindowMatrix) -> Path:
    np.savetxt(path, windows, fmt="%.9g", delimiter=",", header=header, comments="")
    return path


def _predict(directory: Path, request: Path, output: Path) -> tuple[int, BaseException | None]:
    result = CliRunner().invoke(app, ["predict", str(directory), str(request), str(output)])
    return result.exit_code, result.exception


def test_a_release_is_the_calibrated_detector_the_evaluation_measured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    directory = _release()
    manifest = load_config(manifest_path(directory), ReleaseManifest)
    data = DetectorBytes(detector_path(directory).read_bytes())
    detector = decode_detector(data)
    programs = load_programs()
    split = next(item for item in reproduce_splits(programs).manifests if item.rotation == ROTATION)
    held = held_out(programs, split)
    cut = int(held.lengths.sum())
    scores = detector_scores(detector, held.windows)
    expected = calibration_thresholds(scores[cut:], held.calibration)[OperatingPoint.MARGINAL]
    assert expected is not None
    assert manifest.threshold == detector.threshold == expected
    assert manifest.calibration_runs == len(held.calibration)
    assert manifest.layout == study_config().compact.first_layout
    assert manifest.variant == study_config().compact.released
    assert CliRunner().invoke(app, ["compact"]).exit_code == 0
    report = load_config(compact_report_path(), CompactReport)
    measured = next(item for item in report.results if item.rotation == ROTATION)
    assert measured.fits[0].layouts[0].detector_bytes == len(data)


def test_predictions_equal_the_detector_scores_and_alert_strictly_above_the_threshold(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    directory = _release()
    programs = load_programs()
    split = next(item for item in reproduce_splits(programs).manifests if item.rotation == ROTATION)
    windows = held_out(programs, split).windows.astype(np.float32)
    request = _request(tmp_path / "request.csv", "cue", windows)
    output = tmp_path / "predictions.csv"
    assert _predict(directory, request, output) == (0, None)
    detector = decode_detector(DetectorBytes(detector_path(directory).read_bytes()))
    scores = detector_scores(detector, windows.astype(np.float64))
    lines = output.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "score,verdict"
    assert [float(line.split(",")[0]) for line in lines[1:]] == scores.tolist()
    assert detector.threshold is not None
    alerts = [line.endswith(Verdict.ALERT) for line in lines[1:]]
    assert alerts == (scores > detector.threshold).tolist()


def test_a_release_with_too_few_calibration_runs_abstains_on_every_window(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.0001})
    directory = _release()
    manifest = load_config(manifest_path(directory), ReleaseManifest)
    assert manifest.rank is None
    assert manifest.threshold is None
    request = _request(tmp_path / "request.csv", "cue", np.array([[1.0], [-1.0]]))
    output = tmp_path / "predictions.csv"
    assert _predict(directory, request, output) == (0, None)
    assert {line.split(",")[1] for line in output.read_text().splitlines()[1:]} == {"abstain"}


def test_a_tampered_detector_or_a_changed_schema_stops_the_prediction(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    directory = _release()
    request = _request(tmp_path / "request.csv", "cue", np.array([[1.0]]))
    output = tmp_path / "predictions.csv"
    renamed = _request(tmp_path / "renamed.csv", "host", np.array([[1.0]]))
    assert isinstance(_predict(directory, renamed, output)[1], ProtocolError)
    missing = tmp_path / "absent.csv"
    assert isinstance(_predict(directory, missing, output)[1], DataIntegrityError)
    data = detector_path(directory).read_bytes()
    detector_path(directory).write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    assert isinstance(_predict(directory, request, output)[1], DataIntegrityError)
    assert not output.exists()


def test_an_unknown_rotation_or_layout_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    result = CliRunner().invoke(app, ["release", "7", "arm"])
    assert isinstance(result.exception, DataIntegrityError)
    other = _release(["--layout", str(Repetition(6))])
    manifest = load_config(manifest_path(other), ReleaseManifest)
    assert manifest.layout == 6

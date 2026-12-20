from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.datasets.programs import load_programs
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.evaluation.compact import CompactReport
from fedcueguard.experiment.adaptive.residual_fit import PrefixReport
from fedcueguard.experiment.support import held_out
from fedcueguard.learning.calibration import calibration_thresholds
from fedcueguard.paths import (
    compact_report_path,
    detector_path,
    manifest_path,
    release_directory,
    residual_report_path,
)
from fedcueguard.protocol.detector import (
    adaptive_detector_scores,
    decode_adaptive_detector,
    decode_detector,
    detector_scores,
)
from fedcueguard.protocol.release import ReleaseManifest
from fedcueguard.protocol.request import BenignHistory
from fedcueguard.types import (
    Architecture,
    DataIntegrityError,
    DetectorBytes,
    FileDigest,
    LogEvent,
    OperatingPoint,
    ProtocolError,
    ReleaseFormat,
    Repetition,
    Rotation,
    Seed,
    Verdict,
    WindowMatrix,
)
from tests.support.tables import write_signed_tables

ROTATION = Rotation(seed=Seed(41), recipient=Architecture.ARM)


def _release(layout: list[str] | None = None) -> Path:
    result = CliRunner().invoke(
        app, ["release", "41", "arm", "--profile", ReleaseFormat.CYCLIC, *(layout or [])]
    )
    assert result.exit_code == 0, result.output
    assert LogEvent.RELEASE_WRITTEN in result.output
    return release_directory(ROTATION, ReleaseFormat.CYCLIC)


def _request(path: Path, header: str, windows: WindowMatrix) -> Path:
    np.savetxt(path, windows, fmt="%.9g", delimiter=",", header=header, comments="")
    return path


def _predict(directory: Path, request: Path, output: Path) -> tuple[int, BaseException | None]:
    result = CliRunner().invoke(app, ["predict", str(directory), str(request), str(output)])
    return result.exit_code, result.exception


def _equals_the_evaluation(directory: Path) -> None:
    manifest = load_config(manifest_path(directory), ReleaseManifest)
    data = DetectorBytes(detector_path(directory).read_bytes())
    detector = decode_detector(data)
    programs = load_programs()
    split = next(item for item in reproduce_splits(programs).manifests if item.rotation == ROTATION)
    held = held_out(programs, split)
    cut = int(held.lengths.sum())
    scores = detector_scores(detector, held.windows)
    expected = calibration_thresholds(scores[cut:], held.calibration)[
        OperatingPoint.POPULATION_TAIL
    ]
    assert expected is not None
    assert manifest.threshold == detector.threshold == expected
    assert manifest.calibration_runs == len(held.calibration)
    assert manifest.layout == study_config().compact.first_layout
    assert manifest.variant == study_config().compact.released
    assert CliRunner().invoke(app, ["compact"]).exit_code == 0
    report = load_config(compact_report_path(), CompactReport)
    measured = next(item for item in report.results if item.rotation == ROTATION)
    assert measured.fits[0].layouts[0].detector_bytes == len(data)
    assert measured.fits[0].layouts[0].mask_bytes == 9


def _predicts_the_scores(directory: Path, folder: Path) -> None:
    programs = load_programs()
    split = next(item for item in reproduce_splits(programs).manifests if item.rotation == ROTATION)
    windows = held_out(programs, split).windows.astype(np.float32)
    request = _request(folder / "request.csv", "cue", windows)
    output = folder / "predictions.csv"
    assert _predict(directory, request, output) == (0, None)
    detector = decode_detector(DetectorBytes(detector_path(directory).read_bytes()))
    scores = detector_scores(detector, windows.astype(np.float64))
    lines = output.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "score,verdict"
    assert [float(line.split(",")[0]) for line in lines[1:]] == scores.tolist()
    assert detector.threshold is not None
    alerts = [line.endswith(Verdict.ALERT) for line in lines[1:]]
    assert alerts == (scores > detector.threshold).tolist()


def _refuses_damage(directory: Path, folder: Path) -> None:
    request = _request(folder / "small.csv", "cue", np.array([[1.0]]))
    output = folder / "none.csv"
    renamed = _request(folder / "renamed.csv", "host", np.array([[1.0]]))
    assert isinstance(_predict(directory, renamed, output)[1], ProtocolError)
    assert isinstance(_predict(directory, folder / "absent.csv", output)[1], DataIntegrityError)
    data = detector_path(directory).read_bytes()
    detector_path(directory).write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    assert isinstance(_predict(directory, request, output)[1], DataIntegrityError)
    assert not output.exists()


def test_a_release_is_the_measured_detector_that_predicts_its_scores_and_refuses_damage(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5, "excess_probability": 0.5})
    directory = _release()
    _equals_the_evaluation(directory)
    _predicts_the_scores(directory, tmp_path)
    _refuses_damage(directory, tmp_path)
    result = CliRunner().invoke(app, ["release", "7", "arm"])
    assert isinstance(result.exception, DataIntegrityError)
    other = _release(["--layout", str(Repetition(6))])
    assert load_config(manifest_path(other), ReleaseManifest).layout == 6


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


def test_feedback_is_explicit_and_bound_to_the_release(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    write_signed_tables(
        monkeypatch, {"alert_rate": 0.5, "excess_probability": 0.5, "aci_step": 0.02}
    )
    directory = _release()
    manifest = load_config(manifest_path(directory), ReleaseManifest)
    request = _request(tmp_path / "window.csv", "cue", np.array([[1.0]]))
    feedback = tmp_path / "feedback.json"
    output = tmp_path / "out.csv"
    args = ["predict", str(directory), str(request), str(output), "--feedback", str(feedback)]
    history = load_config(Path("outputs/feedback/seed41_arm.json"), BenignHistory)
    assert len(history.calibration) == manifest.calibration_runs
    assert not history.verified
    _ = feedback.write_text(history.model_dump_json())
    assert CliRunner().invoke(app, args).exit_code == 0
    confirmed = history.model_copy(update={"verified": (10.0,) * 120})
    _ = feedback.write_text(confirmed.model_dump_json())
    assert CliRunner().invoke(app, args).exit_code == 0
    assert output.read_text().strip().endswith("clear")
    for changed in (
        {"detector_sha256": FileDigest("0" * 64)},
        {"calibration": (-10.0,) * manifest.calibration_runs},
    ):
        _ = feedback.write_text(history.model_copy(update=changed).model_dump_json())
        assert isinstance(CliRunner().invoke(app, args).exception, DataIntegrityError)


@pytest.mark.parametrize(
    "profile", [ReleaseFormat.LEAN, ReleaseFormat.LEAN_BOOSTED, ReleaseFormat.ADAPTIVE]
)
def test_adaptive_release_round_trip(
    profile: ReleaseFormat, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5, "excess_probability": 0.5})
    result = CliRunner().invoke(app, ["release", "41", "arm", "--profile", profile])
    assert result.exit_code == 0, result.output
    directory = release_directory(ROTATION, profile)
    manifest = load_config(manifest_path(directory), ReleaseManifest)
    assert manifest.format is profile
    windows = np.array([[0.0], [1.0], [2.0]], dtype=np.float32)
    request = _request(tmp_path / "request.csv", "cue", windows)
    output = tmp_path / "predictions.csv"
    assert _predict(directory, request, output) == (0, None)
    model = decode_adaptive_detector(DetectorBytes(detector_path(directory).read_bytes()))
    scores = adaptive_detector_scores(model, windows.astype(np.float64))
    assert len(model.layout.T) == (2 if profile is ReleaseFormat.LEAN else 3) * len(model.tests)
    assert [
        float(line.split(",")[0]) for line in output.read_text().splitlines()[1:]
    ] == scores.tolist()
    _refuses_damage(directory, tmp_path)


@pytest.mark.parametrize(
    "profile",
    [
        ReleaseFormat.RESIDUAL,
        ReleaseFormat.GUARDED_RESIDUAL,
        ReleaseFormat.TRAFFIC_SOFT,
        ReleaseFormat.RESIDUAL_WINDOW,
        ReleaseFormat.GUARDED_RESIDUAL_WINDOW,
        ReleaseFormat.TRAFFIC_SOFT_WINDOW,
    ],
)
def test_prefix_release_replays_measured_profile(
    profile: ReleaseFormat, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:

    write_signed_tables(monkeypatch, {"alert_rate": 0.5, "excess_probability": 0.5})
    runner = CliRunner()
    result = runner.invoke(app, ["residual"])
    assert result.exit_code == 0, result.output
    report = load_config(residual_report_path(), PrefixReport)
    assert report.folds == study_config().compact.teacher_folds
    instant = profile in (
        ReleaseFormat.RESIDUAL_WINDOW,
        ReleaseFormat.GUARDED_RESIDUAL_WINDOW,
        ReleaseFormat.TRAFFIC_SOFT_WINDOW,
    )
    base = ReleaseFormat(profile.removesuffix("-window"))
    measured = next(x for x in report.fits if x.rotation == ROTATION and x.profile == base)
    result = runner.invoke(app, ["release", "41", "arm", "--profile", profile])
    assert result.exit_code == 0, result.output
    directory = release_directory(ROTATION, profile)
    manifest = load_config(manifest_path(directory), ReleaseManifest)
    data = DetectorBytes(detector_path(directory).read_bytes())
    detector = decode_detector(data)
    assert (
        (measured.window_threshold if instant else measured.threshold)
        == manifest.threshold
        == detector.threshold
    )
    assert measured.fit.detector_bytes == len(data)
    assert manifest.format == profile
    assert manifest.feedback_sha256 is None
    assert (measured.teacher_delivery_bytes > 0) == (base == ReleaseFormat.TRAFFIC_SOFT)
    windows = np.array([[0], [1], [1], [0]], dtype=np.float32)
    request = _request(tmp_path / "episode.csv", "cue", windows)
    output = tmp_path / "predictions.csv"
    assert _predict(directory, request, output) == (0, None)
    raw = detector_scores(detector, windows.astype(np.float64))
    expected = raw if instant else (np.cumsum(raw.reshape(2, 2), axis=1) / [1, 2]).ravel()
    lines = output.read_text().splitlines()[1:]
    np.testing.assert_array_equal([float(line.split(",")[0]) for line in lines], expected)
    assert detector.threshold is not None
    assert [line.endswith(Verdict.ALERT) for line in lines] == (
        expected > detector.threshold
    ).tolist()


def test_default_release_matches_explicit_guard_and_preserves_cyclic(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5, "excess_probability": 0.5})
    cyclic = _release()
    original = detector_path(cyclic).read_bytes()
    runner = CliRunner()
    args = ["release", "41", "arm"]
    assert runner.invoke(app, args).exit_code == 0
    directory = release_directory(ROTATION)
    assert directory != cyclic
    manifest = load_config(manifest_path(directory), ReleaseManifest)
    assert manifest.format is ReleaseFormat.GUARDED_RESIDUAL
    assert manifest.feedback_sha256 is None
    assert runner.invoke(app, [*args, "--profile", ReleaseFormat.GUARDED_RESIDUAL]).exit_code == 0
    assert load_config(manifest_path(directory), ReleaseManifest) == manifest
    assert detector_path(cyclic).read_bytes() == original

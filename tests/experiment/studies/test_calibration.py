import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.studies.extensions.calibration import CalibrationCurveReport
from fedcueguard.paths import calibration_curve_report_path
from fedcueguard.types import LogEvent
from tests.support.tables import write_signed_tables


def test_calibration_study_sweeps_sample_counts_and_tail_bounds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    result = CliRunner().invoke(app, ["calibration"])
    assert result.exit_code == 0, result.output
    assert LogEvent.CALIBRATION_CURVE_EVALUATED in result.output
    report = load_config(calibration_curve_report_path(), CalibrationCurveReport)
    counts = [row.sample_count for row in report.rows]
    assert counts == list(study_config().calibration_curve.sample_counts)
    assert all(0.0 <= row.effective_rate <= 1.0 for row in report.rows)

    assert report.rows[-1].eligible_rotations == 0
    assert report.rows[-1].tail_false_alerts is None

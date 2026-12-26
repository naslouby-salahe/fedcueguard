import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.studies.extensions.drift import DriftReport
from fedcueguard.paths import drift_report_path
from fedcueguard.types import CalibrationPolicy, LogEvent
from tests.support.tables import write_signed_tables


def test_drift_study_evaluates_dedup_and_streaming_policies(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    result = CliRunner().invoke(app, ["drift"])
    assert result.exit_code == 0, result.output
    assert LogEvent.DRIFT_EVALUATED in result.output
    report = load_config(drift_report_path(), DriftReport)
    rules = study_config().drift
    expected_policies = (
        1 + len(rules.sliding_windows) + len(rules.decay_factors) + len(rules.aci_steps)
    )
    assert len(report.policy_rows) == expected_policies
    assert {row.policy for row in report.policy_rows} == set(CalibrationPolicy)
    assert report.dedup_rows

    assert all(row.coverage <= row.any_hit for row in report.policy_rows)
    assert all(row.strict_fits <= report.rotations for row in report.dedup_rows)

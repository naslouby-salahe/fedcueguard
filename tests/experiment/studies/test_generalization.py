import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.studies.extensions.generalization import GeneralizationReport
from fedcueguard.paths import generalization_report_path
from fedcueguard.types import Architecture, CorruptionKind, LogEvent
from tests.support.tables import write_signed_tables


def test_generalization_study_evaluates_lofo_cluster_cv_and_fault_modes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    result = CliRunner().invoke(app, ["generalization"])
    assert result.exit_code == 0, result.output
    assert LogEvent.GENERALIZATION_EVALUATED in result.output
    report = load_config(generalization_report_path(), GeneralizationReport)
    assert report.lofo_rows
    assert len(report.cluster_rows) <= study_config().generalization.cluster_folds * len(
        Architecture
    )
    assert report.cluster_rows
    assert {row.kind for row in report.fault_rows} == set(CorruptionKind)

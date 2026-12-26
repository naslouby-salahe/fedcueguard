import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.studies.extensions.perturbations import PerturbationReport
from fedcueguard.paths import perturbation_report_path
from fedcueguard.types import LogEvent
from tests.support.tables import write_signed_tables


def test_perturbations_study_sweeps_epsilons_and_denoise(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    result = CliRunner().invoke(app, ["perturbations"])
    assert result.exit_code == 0, result.output
    assert LogEvent.PERTURBATIONS_EVALUATED in result.output
    report = load_config(perturbation_report_path(), PerturbationReport)
    rules = study_config().perturbations
    assert len(report.rows) == len(rules.epsilons) * len(rules.denoise)
    assert report.delta == rules.delta
    assert all(row.strict_fits <= row.supported_fits <= report.rotations for row in report.rows)

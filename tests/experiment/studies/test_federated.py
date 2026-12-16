import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.studies.federated import FederatedReport
from fedcueguard.paths import federated_report_path
from fedcueguard.types import FederatedVariant, Learner, LogEvent
from tests.support.tables import write_signed_tables

MODELS = {
    Learner.AVERAGED: 1,
    Learner.SHARED_EXACT: 1,
    Learner.LOCAL_EXACT: 3,
    Learner.PRIVATE: 3,
    Learner.PRIVATE_AVERAGED: 3,
    Learner.ADAPTED: 1,
}


def test_every_learner_is_fitted_for_every_rule_and_reruns_reuse_the_fits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    first = CliRunner().invoke(app, ["federated"])
    assert first.exit_code == 0, first.output
    second = CliRunner().invoke(app, ["federated"])
    assert LogEvent.FEDERATED_EVALUATED in first.output
    assert LogEvent.RESULT_REUSED in second.output
    report = load_config(federated_report_path(), FederatedReport)
    rules = study_config().matched
    expected = [
        FederatedVariant(learner=learner, rule=rule)
        for learner in Learner
        for rule in (rules.adapted if learner is Learner.ADAPTED else rules.rules)
    ]
    assert len(report.results) == 4
    assert [summary.variant for summary in report.variants] == expected
    for result in report.results:
        assert [item.variant for item in result.results] == expected
        for item in result.results:
            assert len(item.fits) == MODELS[item.variant.learner]

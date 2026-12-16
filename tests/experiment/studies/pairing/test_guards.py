import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.studies.pairing.guards import GuardReport
from fedcueguard.paths import guard_report_path
from fedcueguard.types import GuardArm, GuardFault, LogEvent, TargetSource
from tests.support.tables import write_signed_tables

PROVIDERS = 3


def test_every_arm_is_scored_under_every_fault_and_the_rank_arm_never_moves(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    first = CliRunner().invoke(app, ["guards"])
    assert first.exit_code == 0, first.output
    second = CliRunner().invoke(app, ["guards"])
    assert LogEvent.GUARDS_EVALUATED in first.output
    assert LogEvent.RESULT_REUSED in second.output
    report = load_config(guard_report_path(), GuardReport)
    repetitions = study_config().faults.repetitions
    assert len(report.results) == 4
    for result in report.results:
        assert len(result.conditions) == PROVIDERS * (1 + 4 * repetitions)
        for condition in result.conditions:
            assert set(condition.metrics) == set(GuardArm)
            assert condition.payload >= len(condition.planned)
            assert (condition.source is TargetSource.PARTITION) <= bool(condition.senders)
        by_provider = {c.provider: c.metrics[GuardArm.RANK] for c in result.conditions}
        assert all(c.metrics[GuardArm.RANK] == by_provider[c.provider] for c in result.conditions)
    assert [summary.fault for summary in report.faults] == list(GuardFault)
    for summary in report.faults:
        assert set(summary.arms) == set(GuardArm)
        assert summary.mean_payload >= 0

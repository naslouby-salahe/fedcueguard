import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.studies.budget import BudgetReport
from fedcueguard.paths import budget_report_path
from fedcueguard.types import BudgetVariant, LogEvent
from tests.support.tables import write_signed_tables

TREES = 16
NODE_BYTES = 5


def test_every_budget_variant_is_encoded_replayed_sized_and_reused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    first = CliRunner().invoke(app, ["budget"])
    assert first.exit_code == 0, first.output
    second = CliRunner().invoke(app, ["budget"])
    assert LogEvent.BUDGET_EVALUATED in first.output
    assert LogEvent.RESULT_REUSED in second.output
    report = load_config(budget_report_path(), BudgetReport)
    rules = study_config().budget
    expected = [BudgetVariant(rule=rule, leaves=rules.leaves) for rule in rules.capped] + [
        BudgetVariant(rule=rule, leaves=None) for rule in rules.uncapped
    ]
    assert [summary.variant for summary in report.variants] == expected
    assert len(report.results) == 4
    largest = rules.header + NODE_BYTES * (2 * rules.leaves - 1) * TREES
    for result in report.results:
        assert [fit.variant for fit in result.fits] == expected
        for fit in result.fits:
            assert fit.size > rules.header
            assert fit.variant.leaves is None or fit.size <= largest
    small, full = report.variants[0], report.variants[-1]
    assert small.size.largest <= largest < full.size.smallest

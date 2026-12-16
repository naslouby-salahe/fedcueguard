from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config
from fedcueguard.evaluation.communication import ExchangeReport
from fedcueguard.paths import exchange_report_path
from fedcueguard.types import ExchangePolicy, LogEvent
from tests.support.tables import settings, with_rules, write_reproducible_tables, write_tables


def test_every_provider_reaches_the_full_precision_grouping_and_reruns_reuse_it() -> None:
    programs, manifests = write_reproducible_tables()
    document = settings(programs, manifests)
    write_tables(programs, with_rules(document, "sender", {"passing_rows": 999}))
    first = CliRunner().invoke(app, ["exchange"])
    assert first.exit_code == 0, first.output
    second = CliRunner().invoke(app, ["exchange"])
    report = load_config(exchange_report_path(), ExchangeReport)
    assert len(report.results) == report.supported_fits == 12
    assert set(report.policies) == set(ExchangePolicy)
    for policy in (ExchangePolicy.PROGRESSIVE, ExchangePolicy.ONE_SHOT_FULL):
        assert report.policies[policy].agreements == 12
    assert LogEvent.EXCHANGES_COMPLETED in first.output
    assert '"operation": "exchanges"' in second.output

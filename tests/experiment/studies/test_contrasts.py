import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config
from fedcueguard.evaluation.compact import CompactReport
from fedcueguard.evaluation.studies.attribution import AttributionReport
from fedcueguard.paths import attribution_report_path, compact_report_path
from fedcueguard.types import (
    Accounting,
    Contender,
    Contrast,
    GroupRule,
    Metric,
    OperatingPoint,
)
from tests.support.tables import write_signed_tables


def test_the_attribution_command_pairs_the_compact_variants_it_reports(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    assert CliRunner().invoke(app, ["compact"]).exit_code == 0
    result = CliRunner().invoke(app, ["attribution"])
    assert result.exit_code == 0, result.output
    report = load_config(attribution_report_path(), AttributionReport)
    compact = load_config(compact_report_path(), CompactReport)
    assert set(report.contrasts) == set(Contrast)
    assert set(report.recipients) == {
        item.rotation.recipient for item in compact.results if item.supported
    }
    assert all(set(found) == set(Contender) for found in report.recipients.values())
    coverage = {
        (item.variant.rule, item.variant.accounting): item.means[OperatingPoint.RANKING][
            Metric.MATCHED_COVERAGE
        ]
        for item in compact.variants
        if item.variant.donors <= 1
    }
    window = coverage[(GroupRule.DONOR, Accounting.WINDOW)]
    exposure = coverage[(GroupRule.DONOR, Accounting.EXPOSURE)]
    gain = report.contrasts[Contrast.EXPOSURE_VERSUS_WINDOW]
    assert abs(gain.mean_difference - (exposure - window)) < 1e-12
    assert gain.wins + gain.losses + gain.ties == compact.supported_fits

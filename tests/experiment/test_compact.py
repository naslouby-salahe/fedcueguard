import numpy as np
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.compact import CompactReport
from fedcueguard.paths import compact_report_path
from fedcueguard.types import Architecture, GroupRule, LogEvent
from tests.support.tables import write_signed_tables


def test_every_rotation_is_scored_for_every_variant_and_layout_and_reruns_reuse_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    first = CliRunner().invoke(app, ["compact"])
    assert first.exit_code == 0, first.output
    second = CliRunner().invoke(app, ["compact"])
    report = load_config(compact_report_path(), CompactReport)
    rules = study_config().compact
    assert len(report.results) == 4
    assert LogEvent.COMPACT_EVALUATED in first.output
    assert '"operation": "compact"' in second.output
    assert [summary.variant for summary in report.variants] == list(rules.variants)
    for result in report.results:
        assert [fit.variant for fit in result.fits] == list(rules.variants)
        assert all(len(fit.layouts) == rules.layouts for fit in result.fits)
        assert 0 <= result.donors_used <= len(Architecture) - 1
    donor = next(summary for summary in report.variants if summary.variant.rule is GroupRule.DONOR)
    assert donor.size.smallest > 0
    assert np.isfinite(donor.size.mean_upload)

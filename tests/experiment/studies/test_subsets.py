import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.compact import CompactReport
from fedcueguard.evaluation.studies.sources.subsets import SubsetReport
from fedcueguard.paths import compact_report_path, subset_report_path
from fedcueguard.types import GroupRule, LogEvent
from tests.support.tables import write_signed_tables


def test_every_subset_variant_is_fitted_on_its_own_sites_and_the_full_set_is_the_compact_variant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    assert CliRunner().invoke(app, ["compact"]).exit_code == 0
    first = CliRunner().invoke(app, ["subsets"])
    assert first.exit_code == 0, first.output
    second = CliRunner().invoke(app, ["subsets"])
    assert LogEvent.SUBSETS_EVALUATED in first.output
    assert LogEvent.RESULT_REUSED in second.output
    report = load_config(subset_report_path(), SubsetReport)
    compact = load_config(compact_report_path(), CompactReport)
    expected = list(study_config().subsets)
    layouts = study_config().compact.layouts
    assert [summary.variant for summary in report.variants] == expected
    assert len(report.results) == 4
    for result, reference in zip(report.results, compact.results, strict=True):
        assert [item.variant for item in result.results] == expected
        assert all(len(item.fits) == layouts for item in result.results)
        everything = result.results[-1]
        local = next(fit for fit in reference.fits if fit.variant.rule is GroupRule.LOCAL_HOST)
        assert list(everything.fits) == [layout.metrics for layout in local.layouts]

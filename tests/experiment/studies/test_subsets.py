from collections.abc import Sequence

import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.datasets.programs import load_programs
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.evaluation.compact import CompactReport
from fedcueguard.evaluation.studies.sources.subsets import SubsetReport
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.studies.sources.subsets import evaluate_subsets
from fedcueguard.paths import compact_report_path, subset_report_path
from fedcueguard.protocol.donor import DonorField, Proxy, proxy_groups
from fedcueguard.types import CompactVariant, GroupRule, ItemCount, LogEvent, Panels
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


def test_restricted_exchange_respects_sender_rejections(monkeypatch: pytest.MonkeyPatch) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    programs = load_programs()
    splits = reproduce_splits(programs)
    observed: list[DonorField] = []

    def record(
        field: DonorField, variant: CompactVariant, panels: Sequence[Panels]
    ) -> tuple[Proxy, ...]:
        if len(field.views) == 2:
            observed.append(field)
        return proxy_groups(field, variant, panels)

    monkeypatch.setattr("fedcueguard.experiment.studies.sources.subsets.proxy_groups", record)
    _ = evaluate_subsets(programs, splits, SenderReport(passed=ItemCount(0), results=()))
    assert observed
    assert all(not field.passed for field in observed)

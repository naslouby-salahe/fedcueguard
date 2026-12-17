import numpy as np
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.datasets.programs import load_programs
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.evaluation.compact import CompactReport
from fedcueguard.experiment.compact import (
    donor_variant,
    fit_proxies,
    layout_data,
    panel_layout,
    rotation_context,
)
from fedcueguard.paths import compact_report_path
from fedcueguard.protocol.donor import Proxy
from fedcueguard.types import (
    Accounting,
    Architecture,
    GroupRule,
    LogEvent,
    OperatingPoint,
    Repetition,
    Switch,
)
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


def test_a_layout_over_all_training_panels_is_the_rotation_layout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    programs = load_programs()
    manifest = reproduce_splits(programs).manifests[0]
    context = rotation_context(programs, manifest, frozenset())
    repetition = Repetition(study_config().compact.first_layout)
    expected = layout_data(context, repetition)
    found = panel_layout(context.sites.panels, context.held, context.rotation.seed, repetition)
    np.testing.assert_array_equal(found.layout, expected.layout)
    np.testing.assert_array_equal(found.scored, expected.scored)
    assert len(found.coverage) == len(context.sites.panels)
    assert donor_variant().rule is GroupRule.DONOR


def test_groups_that_do_not_separate_the_runs_carry_no_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    programs = load_programs()
    manifest = reproduce_splits(programs).manifests[0]
    context = rotation_context(programs, manifest, frozenset())
    data = panel_layout(
        context.sites.panels[:1], context.held, context.rotation.seed, Repetition(5)
    )
    flat = Proxy(np.zeros(len(context.sites.panels[0].lengths)), Switch(0))
    fitted = fit_proxies(context, data, (flat,), Accounting.EXPOSURE)
    assert not np.any(fitted.detector.levels.values())
    assert OperatingPoint.RANKING in fitted.fit.metrics

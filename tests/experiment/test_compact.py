import numpy as np
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config, study_config_path
from fedcueguard.datasets.programs import load_programs
from fedcueguard.datasets.splits import SplitManifest, reproduce_splits
from fedcueguard.evaluation.compact import CompactReport
from fedcueguard.experiment.compact import (
    CompactContext,
    LayoutData,
    donor_variant,
    fit_proxies,
    layout_data,
    panel_layout,
    release_detector,
    rotation_context,
)
from fedcueguard.experiment.screen import screen_senders, site_cue
from fedcueguard.experiment.support import HeldOut
from fedcueguard.paths import compact_report_path
from fedcueguard.protocol.donor import Proxy
from fedcueguard.types import (
    Accounting,
    Architecture,
    ByteCount,
    DataIntegrityError,
    GroupRule,
    LogEvent,
    OperatingPoint,
    Repetition,
    SplitRole,
    Switch,
)
from tests.support.tables import write_signed_tables
from tests.support.workspace import reload_configuration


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
    flat = Proxy(np.zeros(len(context.sites.panels[0].lengths)), Switch(0), ByteCount(0))
    fitted = fit_proxies(context, data, (flat,), Accounting.EXPOSURE)
    assert not np.any(fitted.detector.levels.values())
    assert OperatingPoint.RANKING in fitted.fit.metrics


def test_release_does_not_require_the_test_partition(monkeypatch: pytest.MonkeyPatch) -> None:

    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    programs = load_programs()
    splits = reproduce_splits(programs)
    manifest = splits.manifests[0]
    roles = dict(manifest.roles)
    del roles[SplitRole.TEST]
    training = SplitManifest(rotation=manifest.rotation, roles=roles)
    screen = screen_senders(programs, splits)
    released = release_detector(programs, training, screen, Repetition(5))
    assert released.calibration_runs == len(roles[SplitRole.CALIBRATION])


def test_calibration_changes_invalidate_cached_compact_fits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    runner = CliRunner()
    assert runner.invoke(app, ["compact"]).exit_code == 0
    before = compact_report_path().read_bytes()
    path = study_config_path()
    _ = path.write_text(path.read_text().replace("alert_rate: 0.5", "alert_rate: 0.001"))
    reload_configuration()
    assert runner.invoke(app, ["compact"]).exit_code == 0
    assert compact_report_path().read_bytes() != before


def test_donor_selection_is_invariant_to_ablation_order(monkeypatch: pytest.MonkeyPatch) -> None:
    rules = study_config()
    reordered = rules.compact.model_copy(
        update={"variants": tuple(reversed(rules.compact.variants))}
    )
    changed = rules.model_copy(update={"compact": reordered})
    monkeypatch.setattr("fedcueguard.experiment.compact.study_config", lambda: changed)
    assert donor_variant() == rules.compact.released


def _adaptation_setup(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[CompactContext, LayoutData, tuple[Proxy, ...]]:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    programs = load_programs()
    manifest = reproduce_splits(programs).manifests[0]
    context = rotation_context(programs, manifest, frozenset())
    data = panel_layout(context.sites.panels, context.held, context.rotation.seed, Repetition(5))
    groups = tuple(
        Proxy(
            np.array([i % 2 for i in range(len(panel.lengths))], dtype=np.float64),
            Switch(1),
            ByteCount(0),
        )
        for panel in context.sites.panels
    )
    return context, data, groups


def _enable_local_adaptation() -> None:
    path = study_config_path()
    _ = path.write_text(
        path.read_text().replace("local_benign_weight: 0.0", "local_benign_weight: 0.5")
    )
    reload_configuration()


def _adapted_context() -> CompactContext:
    _enable_local_adaptation()
    programs = load_programs()
    manifest = reproduce_splits(programs).manifests[0]
    context = rotation_context(programs, manifest, frozenset())
    assert context.held.adaptation is not None
    assert set(manifest.roles[SplitRole.ADAPT]).isdisjoint(manifest.roles[SplitRole.CALIBRATION])
    return context


def test_local_benign_weight_adapts_compact_negative_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, data, groups = _adaptation_setup(monkeypatch)
    assert study_config().compact.local_benign_weight == 0.0
    baseline = fit_proxies(context, data, groups, Accounting.EXPOSURE)
    context = _adapted_context()
    data = layout_data(context, Repetition(5))
    adapted = fit_proxies(context, data, groups, Accounting.EXPOSURE)
    assert not np.array_equal(adapted.scores, baseline.scores)


def test_layout_uses_only_the_separate_adaptation_partition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, full_data, groups = _adaptation_setup(monkeypatch)
    cut = int(context.held.lengths.sum())
    empty_held = HeldOut(
        windows=context.held.windows[:cut],
        lengths=context.held.lengths,
        calibration=np.empty(0, dtype=np.int64),
        benign=context.held.benign,
        adaptation=None,
    )
    empty_data = panel_layout(
        context.sites.panels, empty_held, context.rotation.seed, Repetition(5)
    )
    assert empty_data.adaptation is None
    assert full_data.adaptation is None
    assert context.held.adaptation is None
    baseline = fit_proxies(context, full_data, groups, Accounting.EXPOSURE)
    context = _adapted_context()
    full_data = layout_data(context, Repetition(5))
    stripped = LayoutData(full_data.layout, full_data.coverage, full_data.scored, None)
    unadapted = fit_proxies(context, stripped, groups, Accounting.EXPOSURE)
    adapted = fit_proxies(context, full_data, groups, Accounting.EXPOSURE)
    np.testing.assert_array_equal(unadapted.scores, baseline.scores)
    assert not np.array_equal(adapted.scores, baseline.scores)


def test_privacy_dedup_and_peer_pooling_integrate_cleanly_in_compact_and_release(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context, data, groups = _adaptation_setup(monkeypatch)
    baseline = fit_proxies(context, data, groups, Accounting.EXPOSURE)

    path = study_config_path()
    text = path.read_text()
    text = text.replace("upload_epsilon: 0.0", "upload_epsilon: 4.0")
    text = text.replace("pool_peer_maxima: 0", "pool_peer_maxima: 1")
    text = text.replace("deduplicate_components: 0", "deduplicate_components: 1")
    _ = path.write_text(text)
    reload_configuration()

    private_fit = fit_proxies(context, data, groups, Accounting.EXPOSURE)
    assert not np.array_equal(private_fit.scores, baseline.scores)
    programs = load_programs()
    splits = reproduce_splits(programs)
    screen = screen_senders(programs, splits)
    released = release_detector(programs, splits.manifests[0], screen, Repetition(5))
    assert released.calibration_runs > 0
    assert released.detector.threshold is None

    rows = programs.rows_of(splits.manifests[0].roles[Architecture.MIPS])
    np.testing.assert_array_equal(site_cue(programs, rows), programs.cues[rows])
    _ = path.write_text(text.replace("mode: single_column", "mode: benign_deviation"))
    reload_configuration()
    deviations = site_cue(programs, rows)
    assert deviations.shape == (len(rows),)
    unknown = np.array(
        [r for r in rows.flat if programs.hashes[r] not in programs.benign], dtype=np.intp
    )
    with pytest.raises(DataIntegrityError, match="benign"):
        site_cue(programs, unknown)

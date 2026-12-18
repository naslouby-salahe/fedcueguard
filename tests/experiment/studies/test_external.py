import numpy as np
import pytest
from typer.testing import CliRunner

import fedcueguard.experiment.studies.extensions.external as external_mod
from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.metrics import available_mean
from fedcueguard.evaluation.studies.extensions.external import ExternalReport
from fedcueguard.paths import external_report_path
from fedcueguard.types import (
    ColumnName,
    CueMode,
    ExternalCohort,
    ExternalDataset,
    ExternalSite,
    ItemCount,
    LogEvent,
    Panels,
    Share,
    TrafficBucket,
)
from tests.support.tables import write_signed_tables


def _synthetic_cohort(dataset: ExternalDataset) -> ExternalCohort:
    rng = np.random.default_rng(7)
    cols = tuple(ColumnName(col) for col in study_config().contract.network_columns)
    n_cols = len(cols)
    n_ben = 12
    n_atk = 12
    win_per = 4
    buckets = tuple([TrafficBucket.BENIGN] * n_ben + [TrafficBucket.SYN_DOS] * n_atk)
    n_sites = study_config().external.site_count
    sites: list[ExternalSite] = []
    for _ in range(n_sites):
        ben_w = rng.uniform(0.0, 0.2, size=(n_ben * win_per, n_cols))
        ben_w[:, ::2] = 0.0
        atk_w = rng.uniform(1.0, 2.0, size=(n_atk * win_per, n_cols))
        windows = np.vstack([ben_w, atk_w])
        lengths = np.full(n_ben + n_atk, win_per, dtype=np.int64)
        hosts = (
            rng.integers(0, 2, size=(n_ben + n_atk, 8)).astype(np.float64)
            if dataset is ExternalDataset.TON_IOT
            else None
        )
        sites.append(ExternalSite(Panels(windows, lengths), buckets, hosts))
    cal = (
        Panels(
            rng.uniform(0.0, 0.2, size=(n_ben * win_per, n_cols)),
            np.full(n_ben, win_per, dtype=np.int64),
        )
        if dataset is ExternalDataset.CICIOMT_2024
        else None
    )
    return ExternalCohort(dataset, cols, tuple(sites), cal)


@pytest.mark.parametrize("dataset", list(ExternalDataset))
def test_external_study_runs_for_each_dataset(
    monkeypatch: pytest.MonkeyPatch, dataset: ExternalDataset
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    monkeypatch.setattr(external_mod, "load_external_dataset", _synthetic_cohort)
    result = CliRunner().invoke(app, ["external", dataset])
    assert result.exit_code == 0, result.output
    assert LogEvent.EXTERNAL_EVALUATED in result.output
    report = load_config(external_report_path(dataset), ExternalReport)
    assert report.dataset is dataset
    assert report.rows
    assert {row.cue for row in report.rows} == set(CueMode)


def test_cue_indices_and_missing_observations() -> None:
    cohort = _synthetic_cohort(ExternalDataset.CIC_IOT_2023)
    assert external_mod.cue_columns(cohort, CueMode.MULTICUE_MAXZ) == study_config().cue.columns
    assert available_mean([None, Share(0.5)]) == 0.5
    assert available_mean([None]) is None


def test_paired_transfer_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    monkeypatch.setattr(external_mod, "load_external_dataset", _synthetic_cohort)
    report = external_mod.evaluate_external(ExternalDataset.TON_IOT)
    assert {row.supervision for row in report.rows} == {"traffic", "guarded_host"}
    assert all(row.matched_sites == 4 for row in report.rows)
    assert len(report.splits) == 4
    assert all(len(split.accepted) == len(CueMode) for split in report.splits)


def test_insufficient_tail_support_remains_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.05})
    monkeypatch.setattr(external_mod, "load_external_dataset", _synthetic_cohort)
    report = external_mod.evaluate_external(ExternalDataset.CIC_IOT_2023)
    assert all(row.matched_sites == 4 and row.tail_sites == 0 for row in report.rows)
    assert all(row.tail_false_alerts is None and row.tail_coverage is None for row in report.rows)


def test_loso_site_flags_only_the_leading_benign_reference_episodes() -> None:
    cohort = _synthetic_cohort(ExternalDataset.CIC_IOT_2023)
    loso = external_mod.build_loso_site(cohort, ItemCount(0))
    cap = study_config().external.reference_cap
    assert len(loso.references) == len(loso.train_panels)
    for flags, ref, site in zip(loso.references, loso.ben_refs, loso.train_sites, strict=True):
        benign = np.array([bucket is TrafficBucket.BENIGN for bucket in site.buckets])
        flagged = int(np.count_nonzero(flags))
        assert flagged == min(cap, int(np.count_nonzero(benign)))
        assert int(np.count_nonzero(flags & ~benign)) == 0
        assert np.array_equal(
            flags[np.flatnonzero(benign)[:flagged]], np.ones(flagged, dtype=np.bool_)
        )
        assert len(ref) == flagged


def test_constant_sign_traffic_returns_neutral_scores(monkeypatch: pytest.MonkeyPatch) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    cohort = _synthetic_cohort(ExternalDataset.HITL)
    for site in cohort.sites:
        site.panels.windows[:] += 1

    def constant_sign(dataset: ExternalDataset) -> ExternalCohort:
        assert dataset is cohort.dataset
        return cohort

    monkeypatch.setattr(external_mod, "load_external_dataset", constant_sign)
    report = external_mod.evaluate_external(ExternalDataset.HITL)
    baseline = next(row for row in report.rows if row.model == "compact_three_cycle_float32")
    assert baseline.roc_auc == 0.5
    assert baseline.tail_false_alerts == 0.0
    assert baseline.tail_coverage == 0.0

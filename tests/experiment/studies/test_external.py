import numpy as np
import pytest
from typer.testing import CliRunner

import fedcueguard.experiment.studies.extensions.external as external_mod
from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.studies.extensions.external import ExternalReport
from fedcueguard.paths import external_report_path
from fedcueguard.types import (
    ColumnName,
    CueMode,
    ExternalCohort,
    ExternalDataset,
    ExternalSite,
    LogEvent,
    Panels,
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
    n_sites = 1 if dataset is ExternalDataset.CICIOMT_2024 else 4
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
    if dataset is not ExternalDataset.CICIOMT_2024:
        assert {row.cue for row in report.rows} == set(CueMode)

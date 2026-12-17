import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.studies.extensions.generalization import GeneralizationReport
from fedcueguard.experiment.studies.extensions.generalization import SubsetSplit, independent_split
from fedcueguard.paths import generalization_report_path
from fedcueguard.types import Architecture, CorruptionKind, ItemCount, LogEvent
from tests.support.tables import write_signed_tables


def test_generalization_study_evaluates_lofo_cluster_cv_and_fault_modes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    result = CliRunner().invoke(app, ["generalization"])
    assert result.exit_code == 0, result.output
    assert LogEvent.GENERALIZATION_EVALUATED in result.output
    report = load_config(generalization_report_path(), GeneralizationReport)
    assert report.lofo_rows
    assert len(report.cluster_rows) <= study_config().generalization.cluster_folds * len(
        Architecture
    )
    assert report.cluster_rows
    assert {row.kind for row in report.fault_rows} == set(CorruptionKind)


def test_disjoint_components_across_roles() -> None:

    idx = tuple(ItemCount(i) for i in range(10))
    split = SubsetSplit(Architecture.ARM, (idx[:3], idx[3:5], idx[5:6]), idx[6:8], idx[8:])
    result = independent_split(split, [idx[i] for i in [0, 1, 2, 3, 4, 5, 6, 6, 1, 6]])
    roles = [*result.train_indices, result.cal_indices, result.test_indices]
    groups = [(0, 1, 2, 3, 4, 5, 6, 6, 1, 6)[idx] for role in roles for idx in role]
    assert len(groups) == len(set(groups))
    assert result.test_indices == (8, 9)

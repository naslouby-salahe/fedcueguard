import csv
from collections import Counter

import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.paths import result_path
from fedcueguard.types import ArtifactName, CostQuantity, LogEvent, ResultStudy, RowField
from tests.support.tables import write_signed_tables


def test_results_hold_every_study_rotation_and_the_summary_tables_and_reruns_reuse_the_studies(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5}, 480)
    first = CliRunner().invoke(app, ["diagnostics"])
    assert first.exit_code == 0, first.output
    second = CliRunner().invoke(app, ["diagnostics"])
    assert second.exit_code == 0, second.output
    assert LogEvent.RESULTS_WRITTEN in first.output
    assert LogEvent.RESULT_REUSED in second.output
    with result_path(ArtifactName.ROTATION_METRICS).open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert set(rows[0]) >= {field.value for field in RowField}
    assert set(Counter(row[RowField.STUDY] for row in rows)) == set(ResultStudy)
    assert len({(row[RowField.SEED], row[RowField.RECIPIENT]) for row in rows}) == 4
    with result_path(ArtifactName.VARIANT_MEANS).open(encoding="utf-8") as handle:
        means = list(csv.DictReader(handle))
    assert {row[RowField.STUDY] for row in means} == set(ResultStudy)
    with result_path(ArtifactName.COST_TABLE).open(encoding="utf-8") as handle:
        costs = list(csv.DictReader(handle))
    assert [row["quantity"] for row in costs] == [quantity.value for quantity in CostQuantity]
    for name in (ArtifactName.CONTRASTS, ArtifactName.UNCERTAINTY_INTERVALS):
        assert len(result_path(name).read_text(encoding="utf-8").splitlines()) > 1

import numpy as np
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.datasets.programs import load_programs, source_order
from fedcueguard.datasets.splits import build_components
from fedcueguard.evaluation.studies.uncertainty import UncertaintyReport
from fedcueguard.experiment.studies.uncertainty import component_labels
from fedcueguard.paths import uncertainty_report_path
from fedcueguard.types import LogEvent, ProviderGroup
from tests.support.tables import write_signed_tables


def test_every_comparator_gets_a_reweighted_range_for_each_provider_group_and_reruns_reuse_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    first = CliRunner().invoke(app, ["uncertainty"])
    assert first.exit_code == 0, first.output
    second = CliRunner().invoke(app, ["uncertainty"])
    assert LogEvent.UNCERTAINTY_EVALUATED in first.output
    assert LogEvent.RESULT_REUSED in second.output
    report = load_config(uncertainty_report_path(), UncertaintyReport)
    assert report.draws == study_config().uncertainty.draws
    assert [(row.group, row.rule) for row in report.rows] == [
        (group, rule) for group in ProviderGroup for rule in study_config().uncertainty.comparators
    ]
    counts = {(row.group, row.rule): row.fits for row in report.rows}
    for rule in study_config().uncertainty.comparators:
        assert (
            counts[(ProviderGroup.ARM, rule)] + counts[(ProviderGroup.OTHERS, rule)]
            == counts[(ProviderGroup.ALL, rule)]
        )
    for row in report.rows:
        assert row.fits > 0
        assert row.lower <= row.upper


def test_component_labels_follow_the_smallest_position_in_the_source_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    programs = load_programs()
    labels = component_labels(programs)
    components = build_components(programs)
    origin = source_order()
    assert labels.shape == (len(programs.hashes),)
    assert labels.max() + 1 == len(components)
    for members in components:
        assert np.unique(labels[list(members)]).size == 1
    firsts = np.array([origin[list(members)].min() for members in components])
    heads = np.asarray(labels.take([members[0] for members in components]), dtype=np.int64)
    assert np.array_equal(np.argsort(firsts), np.argsort(heads))

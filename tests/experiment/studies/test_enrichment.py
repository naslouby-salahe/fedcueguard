import numpy as np
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.studies.sources.enrichment import EnrichmentReport
from fedcueguard.experiment.studies.sources.mixes import chosen_programs
from fedcueguard.paths import enrichment_report_path
from fedcueguard.types import (
    Architecture,
    DataIntegrityError,
    EnrichmentArm,
    EnrichmentSeries,
    ItemCount,
    LogEvent,
    Seed,
)
from tests.support.tables import write_signed_tables


def test_more_negatives_extend_the_same_negatives_and_the_same_stream_is_stable() -> None:
    positive = np.asarray(np.repeat([False, True], [30, 50]), dtype=np.bool_)
    stream = [Seed(9), Seed(2), Seed(1), Seed(921), Seed(0)]
    few = chosen_programs(positive, ItemCount(10), ItemCount(20), stream)
    more = chosen_programs(positive, ItemCount(20), ItemCount(20), stream)
    assert np.count_nonzero(positive[few]) == 20
    assert few.size == 30
    assert np.all(np.diff(few) > 0)
    assert set(few[~positive[few]].flat) <= set(more[~positive[more]].flat)
    np.testing.assert_array_equal(
        few, chosen_programs(positive, ItemCount(10), ItemCount(20), stream)
    )
    with pytest.raises(DataIntegrityError):
        chosen_programs(positive, ItemCount(31), ItemCount(20), stream)


def test_every_arm_is_fitted_on_a_fixed_mix_for_each_non_arm_provider_and_reruns_reuse_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5}, 480)
    assert CliRunner().invoke(app, ["screen"]).exit_code == 0
    first = CliRunner().invoke(app, ["enrichment"])
    assert first.exit_code == 0, first.output
    second = CliRunner().invoke(app, ["enrichment"])
    assert LogEvent.ENRICHMENT_EVALUATED in first.output
    assert LogEvent.RESULT_REUSED in second.output
    report = load_config(enrichment_report_path(), EnrichmentReport)
    rules = study_config().enrichment
    expected = [
        (series, positives, arm)
        for series in EnrichmentSeries
        for positives in rules.positives
        for arm in EnrichmentArm
    ]
    assert [
        (summary.variant.series, summary.variant.positives, summary.variant.arm)
        for summary in report.variants
    ] == expected
    for result in (result for result in report.results if result.supported):
        assert len(result.results) == len(expected)
        for item in result.results:
            assert all(provider.lab is not Architecture.ARM for provider in item.providers)
            assert all(len(provider.fits) == rules.repetitions for provider in item.providers)
            assert all(0 <= error <= 1 for provider in item.providers for error in provider.errors)
    assert len(report.contrasts) == len(EnrichmentSeries) * len(rules.positives)

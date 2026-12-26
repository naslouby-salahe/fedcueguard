import numpy as np
import pytest

from fedcueguard.evaluation.metrics import fit_metrics
from fedcueguard.evaluation.reweighting import reweighted_coverage
from fedcueguard.types import (
    BoolVector,
    FloatMatrix,
    FloatVector,
    IntVector,
    Metric,
    OperatingPoint,
)
from tests.support.panels import scored_runs

NO_THRESHOLDS = {OperatingPoint.MARGINAL: None, OperatingPoint.POPULATION_TAIL: None}


def _panel(seed: int) -> tuple[FloatVector, IntVector, BoolVector]:
    return scored_runs(seed, runs=70, longest=7, lift=0.4)


def _plain(scores: FloatVector, lengths: IntVector, benign: BoolVector) -> float | None:
    found = fit_metrics(scores, lengths, benign, NO_THRESHOLDS)
    return found[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE]


def _draw(weights: FloatMatrix, panel: tuple[FloatVector, IntVector, BoolVector]) -> FloatVector:
    return reweighted_coverage(*panel, weights)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_unit_weights_reproduce_the_matched_coverage_of_the_metric_module(seed: int) -> None:
    panel = _panel(seed)
    found = _draw(np.ones((1, len(panel[1]))), panel)
    assert found[0] == pytest.approx(_plain(*panel))


def test_a_common_scale_on_every_run_changes_nothing() -> None:
    panel = _panel(4)
    weights = np.random.default_rng(0).exponential(size=(3, len(panel[1])))
    np.testing.assert_allclose(_draw(weights, panel), _draw(5 * weights, panel))


def test_a_run_with_zero_weight_behaves_like_a_run_that_was_never_scored() -> None:
    scores, lengths, benign = _panel(5)
    dropped = 7
    weights = np.ones((1, len(lengths)))
    weights[0, dropped] = 0
    starts = np.cumsum(lengths) - lengths
    keep = np.ones(len(scores), dtype=np.bool_)
    keep[starts[dropped] : starts[dropped] + lengths[dropped]] = False
    expected = _plain(scores[keep], np.delete(lengths, dropped), np.delete(benign, dropped))
    assert _draw(weights, (scores, lengths, benign))[0] == pytest.approx(expected)


def test_every_draw_gets_its_own_weighted_coverage() -> None:
    panel = _panel(6)
    weights = np.random.default_rng(1).exponential(size=(40, len(panel[1])))
    found = _draw(weights, panel)
    assert found.shape == (40,)
    assert np.unique(np.round(found, 9)).size > 1
    assert ((found >= 0) & (found <= 1)).all()

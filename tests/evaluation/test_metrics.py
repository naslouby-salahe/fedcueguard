import numpy as np
import pytest

from fedcueguard.evaluation.metrics import fit_metrics
from fedcueguard.types import BoolVector, FloatVector, IntVector, Metric, OperatingPoint, ScoreValue

NO_THRESHOLDS = {OperatingPoint.MARGINAL: None, OperatingPoint.POPULATION_TAIL: None}


def _matched(scores: FloatVector, lengths: IntVector, benign: BoolVector) -> float | None:
    found = fit_metrics(scores, lengths, benign, NO_THRESHOLDS)
    return found[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE]


@pytest.mark.parametrize(("second_window", "expected"), [(4.0, 0.3), (2.5, 0.25)])
def test_coverage_is_interpolated_between_adjacent_points_of_the_curve(
    second_window: float, expected: float
) -> None:
    scores = np.array([1.0, 2.0, 3.0, 4.0, 5.0, second_window, 0.5, 3.5])
    lengths = np.array([1, 1, 1, 1, 2, 2])
    benign = np.array([True, True, True, True, False, False])
    assert _matched(scores, lengths, benign) == pytest.approx(expected)


def test_a_false_alert_rate_that_is_exactly_reached_takes_its_highest_coverage() -> None:
    scores = np.append(np.arange(1.0, 21.0), [19.5, 25.0])
    benign = np.append(np.full(20, fill_value=True), [False, False])
    assert _matched(scores, np.ones(22, dtype=np.int64), benign) == pytest.approx(1)


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_ranking_metrics_equal_the_reference_curves(seed: int) -> None:
    from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve

    generator = np.random.default_rng(seed)
    lengths = generator.integers(1, 9, size=60).astype(np.int64)
    benign = generator.random(lengths.size) < 0.6
    total = lengths.sum(dtype=np.int64).item()
    scores = np.round(generator.random(total) + np.repeat(~benign, lengths) * 0.3, 1)
    peaks = np.maximum.reduceat(scores, np.cumsum(lengths) - lengths)
    truth = np.repeat(~benign, lengths)
    weights = np.repeat(1 / lengths, lengths)
    found = fit_metrics(scores, lengths, benign, NO_THRESHOLDS)[OperatingPoint.RANKING]
    expected = {
        Metric.MATCHED_COVERAGE: roc_curve(
            truth,
            np.where(truth, scores, np.repeat(peaks, lengths)),
            sample_weight=weights,
            drop_intermediate=False,
        ),
        Metric.MATCHED_ANY_HIT: roc_curve(
            ~benign, peaks, sample_weight=np.ones(lengths.size), drop_intermediate=False
        ),
        Metric.WINDOW_COVERAGE: roc_curve(
            truth, scores, sample_weight=np.ones(total), drop_intermediate=False
        ),
    }
    for metric, (false, reached, _) in expected.items():
        assert found[metric] == pytest.approx(np.interp(0.05, false, reached).item()), metric
    assert found[Metric.ROC_AUC] == pytest.approx(roc_auc_score(truth, scores))
    assert found[Metric.AVERAGE_PRECISION] == pytest.approx(average_precision_score(truth, scores))


@pytest.mark.parametrize(
    ("threshold", "alerts", "coverage", "any_hit"), [(2.0, 1 / 3, 0.5, 1.0), (3.0, 0, 0.25, 0.5)]
)
def test_a_calibrated_alert_needs_a_score_strictly_above_the_threshold(
    threshold: float, alerts: float, coverage: float, any_hit: float
) -> None:
    scores = np.array([1.0, 2.0, 3.0, 5.0, 2.0, 2.5, 1.0])
    lengths = np.array([1, 1, 1, 2, 2])
    benign = np.array([True, True, True, False, False])
    thresholds = {OperatingPoint.MARGINAL: ScoreValue(threshold)}
    found = fit_metrics(scores, lengths, benign, thresholds)[OperatingPoint.MARGINAL]
    assert [found[Metric.FALSE_ALERTS], found[Metric.COVERAGE], found[Metric.ANY_HIT]] == (
        pytest.approx([alerts, coverage, any_hit])
    )


def test_a_missing_threshold_is_reported_as_unavailable_not_as_silence() -> None:
    scores, lengths = np.array([1.0, 2.0]), np.array([1, 1])
    found = fit_metrics(scores, lengths, np.array([True, False]), NO_THRESHOLDS)
    assert set(found[OperatingPoint.MARGINAL].values()) == {None}


@pytest.mark.parametrize("benign", [True, False])
def test_metrics_need_both_benign_and_positive_runs(*, benign: bool) -> None:
    thresholds = {OperatingPoint.MARGINAL: ScoreValue(0)}
    found = fit_metrics(np.array([1.0, 2.0]), np.array([1, 1]), np.full(2, benign), thresholds)
    assert {value for metrics in found.values() for value in metrics.values()} == {None}

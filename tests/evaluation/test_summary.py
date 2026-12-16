import pytest

from fedcueguard.evaluation.summary import FitEvaluation, summarize
from fedcueguard.types import (
    Architecture,
    ComparisonRule,
    DataIntegrityError,
    FitMetrics,
    ItemCount,
    Metric,
    OperatingPoint,
    Rotation,
    RotationLab,
    Seed,
    Share,
    Switch,
)


def _metrics(coverage: float) -> FitMetrics:
    return {
        OperatingPoint.RANKING: {Metric.MATCHED_COVERAGE: Share(coverage)},
        OperatingPoint.MARGINAL: {Metric.FALSE_ALERTS: Share(coverage / 10)},
        OperatingPoint.POPULATION_TAIL: {Metric.FALSE_ALERTS: None},
    }


def _rotation(
    recipient: Architecture, pairs: list[tuple[float, float]], *, supported: bool = True
) -> list[FitEvaluation]:
    labs = [lab for lab in Architecture if lab is not recipient]
    return [
        FitEvaluation(
            provider=RotationLab(rotation=Rotation(seed=Seed(41), recipient=recipient), lab=lab),
            calibration_runs=ItemCount(30),
            benign_runs=ItemCount(30),
            positive_runs=ItemCount(30),
            supported=Switch(supported),
            metrics={
                ComparisonRule.FEDCUEGUARD: _metrics(ours),
                ComparisonRule.SHARED_ENSEMBLE: _metrics(theirs),
            },
        )
        for lab, (ours, theirs) in zip(labs, pairs, strict=True)
    ]


def test_only_supported_rotations_are_averaged_and_compared_fit_by_fit() -> None:
    results = [
        *_rotation(Architecture.MIPS, [(0.9, 0.8), (0.8, 0.8), (0.7, 0.9)]),
        *_rotation(Architecture.X86, [(0.6, 0.5), (0.6, 0.4), (0.6, 0.6)]),
        *_rotation(Architecture.ARM, [(0.1, 0.9)] * 3, supported=False),
    ]
    report = summarize(tuple(results))
    assert report.supported_fits == 6
    ours = report.rules[ComparisonRule.FEDCUEGUARD]
    mean = ours.means[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE]
    assert (mean, ours.weakest_provider_coverage) == pytest.approx((0.7, 0.65))
    assert set(report.gains) == {ComparisonRule.SHARED_ENSEMBLE}
    gain = report.gains[ComparisonRule.SHARED_ENSEMBLE]
    assert (gain.mean_difference, gain.median_difference) == pytest.approx((0.2 / 6, 0.05))
    assert (gain.wins, gain.losses, gain.ties) == (3, 1, 2)
    weak = report.gains_by_provider[Architecture.ARM][ComparisonRule.SHARED_ENSEMBLE]
    assert (weak.wins, weak.losses, weak.ties) == (2, 0, 0)


def test_no_supported_rotation_means_no_averages() -> None:
    report = summarize(tuple(_rotation(Architecture.ARM, [(0.5, 0.5)] * 3, supported=False)))
    assert (report.supported_fits, report.rules, report.gains) == (0, {}, {})
    assert len(report.results) == 3


def test_calibration_is_averaged_counted_and_left_out_when_unavailable() -> None:
    results = [
        *_rotation(Architecture.MIPS, [(0.9, 0.8), (0.4, 0.8), (0.5, 0.9)]),
        *_rotation(Architecture.ARM, [(0.2, 0.3)] * 3, supported=False),
    ]
    report = summarize(tuple(results))
    ours = report.rules[ComparisonRule.FEDCUEGUARD]
    assert ours.means[OperatingPoint.MARGINAL][Metric.FALSE_ALERTS] == pytest.approx(0.06)
    assert ours.means[OperatingPoint.POPULATION_TAIL] == {}
    assert ours.above_alert_rate[OperatingPoint.MARGINAL] == 1
    recipient = report.recipients[Architecture.ARM][ComparisonRule.FEDCUEGUARD]
    assert recipient[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE] == pytest.approx(0.2)
    provider = report.providers[Architecture.ARM][ComparisonRule.FEDCUEGUARD]
    assert provider[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE] == pytest.approx(0.9)


def test_a_supported_fit_without_coverage_is_refused() -> None:
    fits = _rotation(Architecture.ARM, [(0.5, 0.5)] * 3)
    empty = {OperatingPoint.RANKING: {Metric.MATCHED_COVERAGE: None}}
    fits[0] = fits[0].model_copy(update={"metrics": dict.fromkeys(fits[0].metrics, empty)})
    with pytest.raises(DataIntegrityError, match="no coverage"):
        _ = summarize(tuple(fits))

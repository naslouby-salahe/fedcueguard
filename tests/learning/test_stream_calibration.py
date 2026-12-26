import numpy as np
import pytest

from fedcueguard.learning.stream_calibration import (
    ScoredRuns,
    StreamPolicySpec,
    evaluate_stream_policy,
    weighted_quantile,
)
from fedcueguard.types import (
    CalibrationPolicy,
    DecayFactor,
    ItemCount,
    ScoreValue,
    Share,
)
from tests.support.tables import population, settings, unknown_manifests, write_tables


def test_weighted_quantile_returns_monotone_order_statistic() -> None:
    values = np.array([10.0, 30.0, 20.0, 40.0])
    weights = np.array([1.0, 1.0, 1.0, 1.0])
    assert weighted_quantile(values, weights, Share(0.25)) == 10.0
    assert weighted_quantile(values, weights, Share(0.75)) == 30.0


@pytest.mark.parametrize(
    "policy",
    [
        CalibrationPolicy.STATIC,
        CalibrationPolicy.SLIDING_WINDOW,
        CalibrationPolicy.EXPONENTIAL_DECAY,
        CalibrationPolicy.ADAPTIVE_CONFORMAL,
    ],
)
def test_stream_policies_recalibrate_chronologically_and_aci_lowers_drift_fpr(
    policy: CalibrationPolicy,
) -> None:
    programs = population()
    write_tables(programs, settings(programs, unknown_manifests()))
    calibration = np.random.default_rng(1).normal(0.0, 0.1, size=70)
    benign_shifted = np.random.default_rng(2).normal(2.0, 0.1, size=100)
    attack_peaks = np.random.default_rng(3).normal(5.0, 0.1, size=60)
    stream_peaks = np.concatenate([benign_shifted, attack_peaks])
    stream_benign = np.concatenate([np.ones(100, dtype=np.bool_), np.zeros(60, dtype=np.bool_)])
    spec = StreamPolicySpec(
        policy=policy,
        window=ItemCount(40),
        decay=DecayFactor(0.95),
        step=Share(0.05),
    )
    outcome = evaluate_stream_policy(spec, calibration, stream_peaks, stream_benign)
    assert len(outcome.thresholds) == len(stream_peaks)
    assert outcome.false_alerts >= 0.0
    assert outcome.coverage > 0.0
    if policy is not CalibrationPolicy.STATIC:
        static_spec = StreamPolicySpec(
            policy=CalibrationPolicy.STATIC,
            window=ItemCount(40),
            decay=DecayFactor(0.95),
            step=Share(0.05),
        )
        baseline = evaluate_stream_policy(static_spec, calibration, stream_peaks, stream_benign)
        assert outcome.false_alerts < baseline.false_alerts
    assert isinstance(outcome.thresholds[0], ScoreValue)


def test_window_weighted_stream() -> None:

    runs = ScoredRuns(np.array([0.0, 1.0, 0.0, 0.0]), np.array([2, 2]))
    spec = StreamPolicySpec(CalibrationPolicy.STATIC, ItemCount(60), DecayFactor(0.95), Share(0.05))
    result = evaluate_stream_policy(spec, np.zeros(100), runs, np.array([False, True]))
    assert result.coverage == 50
    assert result.any_hit == 100


@pytest.mark.parametrize(
    ("policy", "param"),
    [
        (CalibrationPolicy.EXPONENTIAL_DECAY, 0.97),
        (CalibrationPolicy.ADAPTIVE_CONFORMAL, 0.05),
    ],
)
def test_finite_sample_stream_policies_control_stationary_false_alerts(
    policy: CalibrationPolicy, param: float
) -> None:
    programs = population()
    write_tables(programs, settings(programs, unknown_manifests()))
    rng = np.random.default_rng(77)
    calibration = rng.normal(0.0, 1.0, size=90)
    benign_stream = rng.normal(0.0, 1.0, size=120)
    attack_stream = rng.normal(5.0, 0.5, size=60)
    stream_peaks = np.concatenate([benign_stream, attack_stream])
    stream_benign = np.concatenate([np.ones(120, dtype=np.bool_), np.zeros(60, dtype=np.bool_)])
    spec = StreamPolicySpec(
        policy=policy,
        window=ItemCount(100),
        decay=DecayFactor(param if policy is CalibrationPolicy.EXPONENTIAL_DECAY else 0.97),
        step=Share(param if policy is CalibrationPolicy.ADAPTIVE_CONFORMAL else 0.05),
    )
    outcome = evaluate_stream_policy(spec, calibration, stream_peaks, stream_benign)
    assert outcome.false_alerts <= 6.0
    assert outcome.coverage >= 90.0

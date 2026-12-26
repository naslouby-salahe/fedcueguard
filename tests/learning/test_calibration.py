from math import comb
from math import pow as float_pow

import numpy as np
import pytest

from fedcueguard.learning.calibration import (
    AdaptiveState,
    aci_step,
    aci_threshold,
    adaptive_verdicts,
    calibration_rank,
    calibration_threshold,
    effective_alert_rate,
    pooled_calibration_thresholds,
    run_maxima,
)
from fedcueguard.learning.stream_calibration import StreamPolicySpec, evaluate_stream_policy
from fedcueguard.types import (
    CalibrationPolicy,
    DecayFactor,
    ItemCount,
    OperatingPoint,
    ScoreValue,
    Share,
    Switch,
    Verdict,
)
from tests.support.tables import population, settings, unknown_manifests, with_rules, write_tables


def test_the_marginal_rank_is_the_ceiling_of_95_percent_of_one_more_run() -> None:
    for count in range(1, 1001):
        rank = -(-95 * (count + 1) // 100)
        expected = rank if rank <= count else None
        assert calibration_rank(ItemCount(count), OperatingPoint.MARGINAL) == expected, count


def test_the_tail_rank_is_the_smallest_the_binomial_bound_allows() -> None:
    for count in range(1, 151):
        tail = [0] * (count + 2)
        for rank in range(count, -1, -1):
            tail[rank] = tail[rank + 1] + comb(count, rank) * 95**rank * 5 ** (count - rank)
        allowed = [rank for rank in range(count + 1) if tail[rank] * 100 <= 5 * 100**count]
        expected = allowed[0] if allowed else None
        assert calibration_rank(ItemCount(count), OperatingPoint.POPULATION_TAIL) == expected, count


@pytest.mark.parametrize(
    ("count", "point", "expected"),
    [
        (90, OperatingPoint.MARGINAL, 87),
        (90, OperatingPoint.POPULATION_TAIL, 90),
        (58, OperatingPoint.POPULATION_TAIL, None),
        (59, OperatingPoint.POPULATION_TAIL, 59),
        (18, OperatingPoint.MARGINAL, None),
    ],
)
def test_the_threshold_is_that_order_statistic_of_the_run_maxima(
    count: int, point: OperatingPoint, expected: int | None
) -> None:
    maxima = np.random.default_rng(1).permutation(np.arange(1.0, count + 1))
    assert calibration_threshold(maxima, point) == expected


def test_effective_alert_rate_gives_exact_finite_sample_tail_guarantee() -> None:
    assert effective_alert_rate(ItemCount(0)) is None
    below = effective_alert_rate(ItemCount(58))
    at_boundary = effective_alert_rate(ItemCount(59))
    small = effective_alert_rate(ItemCount(20))
    assert below is not None
    assert below > 0.05
    assert at_boundary is not None
    assert at_boundary <= 0.05
    assert small == pytest.approx(1 - float_pow(0.05, 1 / 20))


def test_pooled_calibration_thresholds_combines_peer_maxima_when_enabled() -> None:
    programs = population()
    write_tables(programs, settings(programs, unknown_manifests()))
    local = run_maxima(np.arange(1.0, 26.0), np.ones(25, dtype=np.int64))
    peers = [
        np.arange(101.0, 126.0),
        np.arange(201.0, 226.0),
    ]
    unpooled = pooled_calibration_thresholds(local, peers)
    assert unpooled[OperatingPoint.POPULATION_TAIL] is None

    document = with_rules(
        settings(programs, unknown_manifests()), "calibration", {"pool_peer_maxima": 1}
    )
    write_tables(programs, document)
    pooled = pooled_calibration_thresholds(local, peers)
    assert pooled[OperatingPoint.POPULATION_TAIL] is None
    assert pooled[OperatingPoint.MARGINAL] == 223.0
    strict_local = np.arange(100.0, 200.0)
    strict = pooled_calibration_thresholds(strict_local, [np.zeros(1000)])
    assert strict[OperatingPoint.POPULATION_TAIL] == 198.0


def test_adaptive_conformal_inference_adjusts_threshold_under_drift() -> None:
    programs = population()
    document = with_rules(
        settings(programs, unknown_manifests()), "calibration", {"aci_step": 0.05}
    )
    write_tables(programs, document)
    state = AdaptiveState(
        alpha=Share(0.05),
        buffer=tuple(ScoreValue(float(i)) for i in range(1, 21)),
    )
    high = aci_threshold(aci_step(state, ScoreValue(25.0), Switch(1)))
    low = aci_threshold(aci_step(state, ScoreValue(1.0), Switch(0)))
    assert high >= aci_threshold(state)
    assert low <= aci_threshold(state)

    assert effective_alert_rate(ItemCount(100), ItemCount(96)) == pytest.approx(0.08919625)
    generator = np.random.default_rng(7)
    baseline = generator.normal(0.5, 0.1, size=20)
    shifted = generator.normal(5.0, 0.1, size=80)
    stream = np.concatenate([baseline, shifted])
    start = tuple(ScoreValue(x.item()) for x in baseline.flat)
    scores = np.full(10, 2.0)
    assert set(adaptive_verdicts(scores, start, ())) == {Verdict.ALERT}
    confirmed = tuple(ScoreValue(x.item()) for x in stream[20:].flat)
    assert set(adaptive_verdicts(scores, start, confirmed)) == {Verdict.CLEAR}


def test_feedback_uses_the_finite_tail_rank() -> None:
    history = tuple(ScoreValue(float(i)) for i in range(1, 121))
    assert aci_threshold(AdaptiveState(Share(0.05), history)) == 119
    assert adaptive_verdicts(np.array([115.0, 119.0, 120.0]), history, ()) == (
        Verdict.CLEAR,
        Verdict.CLEAR,
        Verdict.ALERT,
    )


def test_feedback_and_stream_agree_after_each_verified_observation() -> None:
    programs = population()
    document = with_rules(
        settings(programs, unknown_manifests()), "calibration", {"aci_step": 0.02}
    )
    write_tables(programs, document)
    spec = StreamPolicySpec(
        CalibrationPolicy.ADAPTIVE_CONFORMAL, ItemCount(120), DecayFactor(0.95), Share(0.02)
    )
    initial = np.arange(1, 131, dtype=np.float64)
    incoming = (128.0, 131.0, 214.0, 120.0, 133.0, 125.0, 129.0)
    stream = np.array(incoming, dtype=np.float64)
    benign = np.array([True, True, False, True, True, True, True])
    outcome = evaluate_stream_policy(spec, initial, stream, benign)
    trusted = tuple(ScoreValue(value.item()) for value in initial.flat)
    history: list[ScoreValue] = []
    for index, threshold in enumerate(outcome.thresholds):
        scores = np.array([threshold, np.nextafter(threshold, np.inf)])
        assert adaptive_verdicts(scores, trusted, tuple(history)) == (Verdict.CLEAR, Verdict.ALERT)
        if benign[index]:
            history.append(ScoreValue(incoming[index]))

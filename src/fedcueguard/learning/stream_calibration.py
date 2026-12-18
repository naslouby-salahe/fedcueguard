import math
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.learning.calibration import (
    binomial_tail_rank,
    calibration_rank,
    calibration_threshold,
)
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    BoolVector,
    CalibrationPolicy,
    DecayFactor,
    FloatVector,
    IntVector,
    ItemCount,
    OperatingPoint,
    Percent,
    ScoreValue,
    Share,
    Switch,
    Unit,
)


@dataclass(frozen=True, slots=True)
class ScoredRuns:
    scores: FloatVector
    lengths: IntVector


@dataclass(frozen=True, slots=True)
class StreamPolicySpec:
    policy: CalibrationPolicy
    window: ItemCount
    decay: DecayFactor
    step: Share


@dataclass(frozen=True, slots=True)
class StreamOutcome:
    thresholds: tuple[ScoreValue, ...]
    false_alerts: Percent
    coverage: Percent
    any_hit: Percent


def weighted_quantile(values: FloatVector, weights: FloatVector, level: Share) -> ScoreValue:
    order = np.argsort(values)
    sorted_values = values[order]
    sorted_weights = weights[order]
    cdf = np.cumsum(sorted_weights, dtype=np.float64) / sorted_weights.sum()
    position = np.searchsorted(cdf, level).item()
    clamped = min(max(position, 0), len(sorted_values) - 1)
    return ScoreValue(sorted_values.item(clamped))


def _tail_or_quantile(values: FloatVector, level: Share) -> ScoreValue:
    found = calibration_threshold(values, OperatingPoint.POPULATION_TAIL)
    if found is not None:
        return found
    return ScoreValue(np.quantile(values, level).item())


def _decay_threshold(values: FloatVector, decay: DecayFactor) -> ScoreValue:
    exponents: FloatVector = np.arange(len(values) - 1, -1, -1, dtype=np.float64)
    weights: FloatVector = np.asarray(np.power(decay, exponents), dtype=np.float64)
    norm_floor = study_config().split.norm_floor
    total_w = np.asarray(np.sum(weights), dtype=np.float64).item(0)
    sq_w = np.asarray(np.sum(weights * weights), dtype=np.float64).item(0)
    eff_samples = (total_w * total_w) / max(norm_floor, sq_w)
    eff_count = ItemCount(max(1, math.floor(eff_samples)))
    rank = calibration_rank(eff_count, OperatingPoint.POPULATION_TAIL)
    level = Share(rank / eff_count) if rank is not None else Share(1)
    return weighted_quantile(values, weights, level)


def _finite_aci_threshold(values: FloatVector, rate: Share) -> ScoreValue:
    ordered = np.sort(values)
    rank = binomial_tail_rank(
        ItemCount(len(ordered)),
        rate,
        study_config().calibration.excess_probability,
    )
    index = rank - 1 if rank is not None else len(ordered) - 1
    return ScoreValue(ordered.item(index))


def _policy_threshold(
    spec: StreamPolicySpec, buffer: list[ScoreValue], alpha: Share, static: ScoreValue
) -> ScoreValue:
    rules = study_config()
    level = Share(1 - rules.calibration.alert_rate)
    match spec.policy:
        case CalibrationPolicy.STATIC:
            return static
        case CalibrationPolicy.SLIDING_WINDOW:
            return _tail_or_quantile(np.asarray(buffer[-spec.window :], dtype=np.float64), level)
        case CalibrationPolicy.EXPONENTIAL_DECAY:
            tail = np.asarray(buffer[-rules.drift.decay_buffer :], dtype=np.float64)
            return _decay_threshold(tail, spec.decay)
        case CalibrationPolicy.ADAPTIVE_CONFORMAL:
            tail = np.asarray(buffer[-rules.calibration.aci_window :], dtype=np.float64)
            return _finite_aci_threshold(tail, alpha)


def _step_alpha(alpha: Share, step_size: Share, alerted: Switch) -> Share:
    rules = study_config().calibration
    next_alpha = alpha + step_size * (rules.alert_rate - alerted)
    return Share(min(rules.aci_max_rate, max(rules.aci_min_rate, next_alpha)))


@step
def evaluate_stream_policy(
    spec: StreamPolicySpec,
    calibration: FloatVector,
    stream_peaks: FloatVector | ScoredRuns,
    stream_benign: BoolVector,
) -> StreamOutcome:
    runs = (
        stream_peaks
        if isinstance(stream_peaks, ScoredRuns)
        else ScoredRuns(stream_peaks, np.ones(len(stream_peaks), dtype=np.int64))
    )
    offsets = np.cumsum(runs.lengths) - runs.lengths
    peaks: FloatVector = np.maximum.reduceat(runs.scores, offsets)
    static = _tail_or_quantile(calibration, Share(1 - study_config().calibration.alert_rate))
    buffer = [ScoreValue(value.item()) for value in calibration.flat]
    alpha = study_config().calibration.alert_rate
    thresholds: list[ScoreValue] = []
    benign_alerts: list[Switch] = []
    positive_alerts: list[Switch] = []
    for index in range(len(peaks)):
        threshold = _policy_threshold(spec, buffer, alpha, static)
        score = ScoreValue(peaks.item(index))
        alerted = Switch(score > threshold)
        thresholds.append(threshold)
        if stream_benign.item(index):
            benign_alerts.append(alerted)
            buffer.append(score)
            if spec.policy is CalibrationPolicy.ADAPTIVE_CONFORMAL:
                alpha = _step_alpha(alpha, spec.step, alerted)
        else:
            positive_alerts.append(alerted)
    fpr = Percent(Unit.PERCENT * sum(benign_alerts) / max(1, len(benign_alerts)))
    any_hit = Percent(Unit.PERCENT * sum(positive_alerts) / max(1, len(positive_alerts)))
    hits = runs.scores > np.repeat(thresholds, runs.lengths)
    fractions = np.add.reduceat(hits, offsets) / runs.lengths
    cov = Percent(
        Unit.PERCENT * fractions[~stream_benign].sum().item() / max(1, len(positive_alerts))
    )
    return StreamOutcome(tuple(thresholds), fpr, cov, any_hit)

import math
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.learning.calibration import (
    calibration_rank,
    calibration_threshold,
    finite_aci_threshold,
    run_maxima,
)
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    BoolVector,
    CalibrationPolicy,
    DataIntegrityError,
    DecayFactor,
    EvidenceHorizon,
    FloatVector,
    HorizonLimit,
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
            return finite_aci_threshold(tail, alpha)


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


@dataclass(frozen=True, slots=True)
class AccumulatorSpec:
    k_slow: EvidenceHorizon
    alpha_fast: Share
    reset_up: ScoreValue
    reset_down: ScoreValue
    floor_fast: ScoreValue
    horizon_cap: HorizonLimit
    reset_seed_steps: HorizonLimit
    fast_penalty: EvidenceHorizon


@dataclass(frozen=True, slots=True)
class ResettableState:
    fast_ema: ScoreValue
    slow_sum: ScoreValue
    slow_count: EvidenceHorizon


def default_accumulator_spec() -> AccumulatorSpec:
    rules = study_config().residual
    return AccumulatorSpec(
        k_slow=rules.reset_k_slow,
        alpha_fast=rules.reset_alpha_fast,
        reset_up=rules.reset_up,
        reset_down=rules.reset_down,
        floor_fast=rules.reset_floor,
        horizon_cap=rules.reset_horizon_cap,
        reset_seed_steps=rules.reset_seed_steps,
        fast_penalty=rules.reset_fast_penalty,
    )


def zero_accumulator_state() -> ResettableState:
    return ResettableState(ScoreValue(0), ScoreValue(0), EvidenceHorizon(0))


def step_accumulator(
    state: ResettableState, value: ScoreValue, spec: AccumulatorSpec
) -> tuple[ResettableState, ScoreValue]:
    fast = max(spec.floor_fast, (1 - spec.alpha_fast) * state.fast_ema + spec.alpha_fast * value)
    denom_prev = state.slow_count + spec.k_slow
    slow_prev = state.slow_sum / denom_prev if denom_prev > 0 else 0
    if (fast > spec.reset_up and slow_prev < 0) or (fast < spec.reset_down and slow_prev > 0):
        slow_count = spec.reset_seed_steps
        slow_sum = fast * spec.reset_seed_steps
    elif state.slow_count >= spec.horizon_cap:
        decay = (spec.horizon_cap - 1) / spec.horizon_cap
        slow_sum = state.slow_sum * decay + value
        slow_count = spec.horizon_cap
    else:
        slow_sum = state.slow_sum + value
        slow_count = state.slow_count + 1
    denom = slow_count + spec.k_slow
    slow_val = slow_sum / denom if denom > 0 else 0
    next_state = ResettableState(
        ScoreValue(fast), ScoreValue(slow_sum), EvidenceHorizon(slow_count)
    )
    return next_state, ScoreValue(max(fast - spec.fast_penalty, slow_val))


@step
def resettable_stream_scores(
    scores: FloatVector,
    spec: AccumulatorSpec,
    lengths: IntVector | None,
) -> FloatVector:
    if spec.alpha_fast <= 0:
        raise DataIntegrityError("Accumulator alpha_fast must be positive")
    if lengths is not None and (
        np.any(lengths <= 0) or np.sum(lengths, dtype=np.int64).item() != scores.size
    ):
        raise DataIntegrityError("Invalid episode lengths for resettable accumulator")
    out = np.empty(scores.size, dtype=np.float64)
    state = zero_accumulator_state()
    if lengths is None:
        for index in range(scores.size):
            state, value = step_accumulator(state, ScoreValue(scores.item(index)), spec)
            out[index] = value
        return out
    start = 0
    for raw_length in lengths.flat:
        length = raw_length.item()
        state = zero_accumulator_state()
        for offset in range(length):
            idx = start + offset
            state, value = step_accumulator(state, ScoreValue(scores.item(idx)), spec)
            out[idx] = value
        start += length
    return out


@step
def restart_aware_threshold(calibration: ScoredRuns, spec: AccumulatorSpec) -> ScoreValue | None:
    if not calibration.lengths.size:
        if calibration.scores.size:
            raise DataIntegrityError("Calibration scores require run boundaries")
        return None
    restarted = resettable_stream_scores(calibration.scores, spec, calibration.lengths)
    continuous = resettable_stream_scores(calibration.scores, spec, None)
    point = OperatingPoint.POPULATION_TAIL
    cold = calibration_threshold(run_maxima(restarted, calibration.lengths), point)
    warm = calibration_threshold(run_maxima(continuous, calibration.lengths), point)
    if cold is None or warm is None:
        return None
    return max(cold, warm)

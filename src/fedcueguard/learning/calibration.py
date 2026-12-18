import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    FloatVector,
    IntVector,
    ItemCount,
    OperatingPoint,
    ScoreValue,
    Share,
    Switch,
    Thresholds,
    Verdict,
)


@dataclass(frozen=True, slots=True)
class AdaptiveState:
    alpha: Share
    buffer: tuple[ScoreValue, ...]


def binomial_tail_rank(count: ItemCount, rate: Share, excess: Share) -> ItemCount | None:
    if count < 1:
        return None
    if rate <= 0:
        return ItemCount(1)
    if rate >= 1:
        return None
    ranks = np.arange(count + 1)
    choices = np.zeros(count + 1)
    choices[1:] = np.cumsum(np.log((count - ranks[1:] + 1) / ranks[1:]), dtype=np.float64)
    terms = ranks * math.log1p(-rate) + (count - ranks) * math.log(rate)
    mass = np.exp(choices + terms)
    tail = np.cumsum(mass[::-1], dtype=np.float64)[::-1]
    allowed = np.flatnonzero(tail <= excess).size
    return ItemCount(count + 1 - allowed) if allowed else None


@step
def calibration_rank(count: ItemCount, point: OperatingPoint) -> ItemCount | None:
    rules = study_config().calibration
    if point is OperatingPoint.MARGINAL:
        rank = count + 1 - math.floor(rules.alert_rate * (count + 1))
        return ItemCount(rank) if rank <= count else None
    return binomial_tail_rank(count, rules.alert_rate, rules.excess_probability)


@step
def calibration_threshold(maxima: FloatVector, point: OperatingPoint) -> ScoreValue | None:
    rank = calibration_rank(ItemCount(maxima.size), point)
    if rank is None:
        return None
    return ScoreValue(np.sort(maxima)[rank - 1 : rank].item())


def run_maxima(scores: FloatVector, lengths: IntVector) -> FloatVector:
    return np.maximum.reduceat(scores, np.cumsum(lengths) - lengths)


def _thresholds(maxima: FloatVector) -> Thresholds:
    points = (OperatingPoint.MARGINAL, OperatingPoint.POPULATION_TAIL)
    return {point: calibration_threshold(maxima, point) for point in points}


@step
def calibration_thresholds(scores: FloatVector, lengths: IntVector) -> Thresholds:
    return _thresholds(run_maxima(scores, lengths))


@step
def pooled_calibration_thresholds(
    local_maxima: FloatVector, peer_maxima: Sequence[FloatVector]
) -> Thresholds:
    rules = study_config().calibration
    local = _thresholds(local_maxima)
    if not rules.pool_peer_maxima or not peer_maxima:
        return local
    pooled = _thresholds(np.concatenate([local_maxima, *peer_maxima]))
    thresholds = dict(local)
    for point, bound in local.items():
        candidate = pooled[point]
        if bound is not None and candidate is not None:
            thresholds[point] = max(bound, candidate)
    return thresholds


def finite_aci_threshold(values: FloatVector, rate: Share) -> ScoreValue:
    ordered = np.sort(values)
    rank = binomial_tail_rank(
        ItemCount(len(ordered)),
        rate,
        study_config().calibration.excess_probability,
    )
    index = rank - 1 if rank is not None else len(ordered) - 1
    return ScoreValue(ordered.item(index))


def aci_threshold(state: AdaptiveState) -> ScoreValue:
    return finite_aci_threshold(np.asarray(state.buffer, dtype=np.float64), state.alpha)


def aci_step(state: AdaptiveState, score: ScoreValue, alerted: Switch) -> AdaptiveState:
    rules = study_config().calibration
    next_alpha = state.alpha + rules.aci_step * (rules.alert_rate - alerted)
    bounded = Share(min(rules.aci_max_rate, max(rules.aci_min_rate, next_alpha)))
    return AdaptiveState(bounded, (*state.buffer, score)[-rules.aci_window :])


@step
def adaptive_verdicts(
    scores: FloatVector, calibration: tuple[ScoreValue, ...], verified: tuple[ScoreValue, ...]
) -> tuple[Verdict, ...]:
    rules = study_config().calibration
    state = AdaptiveState(rules.alert_rate, calibration[-rules.aci_window :])
    for maximum in verified:
        state = aci_step(state, maximum, Switch(maximum > aci_threshold(state)))
    threshold = aci_threshold(state)
    return tuple(Verdict.ALERT if score > threshold else Verdict.CLEAR for score in scores.flat)


@step
def effective_alert_rate(count: ItemCount, rank: ItemCount | None = None) -> Share | None:
    from scipy.special import betaincinv

    if count <= 0:
        return None
    excess = study_config().calibration.excess_probability
    if rank is None or rank == count:
        return Share(1 - math.pow(excess, 1 / count))
    return Share(betaincinv(count + 1 - rank, rank, 1 - excess))

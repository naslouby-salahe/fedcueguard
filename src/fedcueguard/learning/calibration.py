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


@step
def calibration_rank(count: ItemCount, point: OperatingPoint) -> ItemCount | None:
    rules = study_config().calibration
    if point is OperatingPoint.MARGINAL:
        rank = count + 1 - math.floor(rules.alert_rate * (count + 1))
        return ItemCount(rank) if rank <= count else None
    ranks = np.arange(count + 1)
    choices = np.zeros(count + 1)
    choices[1:] = np.cumsum(np.log((count - ranks[1:] + 1) / ranks[1:]), dtype=np.float64)
    terms = ranks * math.log1p(-rules.alert_rate) + (count - ranks) * math.log(rules.alert_rate)
    mass = np.exp(choices + terms)
    tail = np.cumsum(mass[::-1], dtype=np.float64)[::-1]
    allowed = np.flatnonzero(tail <= rules.excess_probability).size
    return ItemCount(count + 1 - allowed) if allowed else None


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
    sources = (
        [local_maxima, *peer_maxima] if rules.pool_peer_maxima and peer_maxima else [local_maxima]
    )
    return _thresholds(np.concatenate(sources))


def aci_threshold(state: AdaptiveState) -> ScoreValue:
    return ScoreValue(
        np.quantile(np.asarray(state.buffer, dtype=np.float64), 1 - state.alpha).item()
    )


def aci_step(state: AdaptiveState, score: ScoreValue, alerted: Switch) -> AdaptiveState:
    rules = study_config().calibration
    next_alpha = state.alpha + rules.aci_step * (rules.alert_rate - alerted)
    bounded = Share(min(rules.aci_max_rate, max(rules.aci_min_rate, next_alpha)))
    return AdaptiveState(bounded, (*state.buffer, score)[-rules.aci_window :])


@step
def adaptive_verdicts(scores: FloatVector, initial: ScoreValue) -> tuple[Verdict, ...]:
    state = AdaptiveState(study_config().calibration.alert_rate, (initial,))
    verdicts: list[Verdict] = []
    for index in range(len(scores)):
        threshold = aci_threshold(state)
        score = ScoreValue(scores.item(index))
        alerted = Switch(score > threshold)
        verdicts.append(Verdict.ALERT if alerted else Verdict.CLEAR)
        state = aci_step(state, score, alerted)
    return tuple(verdicts)


@step
def effective_alert_rate(count: ItemCount) -> Share | None:
    if count <= 0:
        return None
    excess = study_config().calibration.excess_probability
    return Share(1 - math.pow(excess, 1 / count))

import math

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
    Thresholds,
)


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


@step
def calibration_thresholds(scores: FloatVector, lengths: IntVector) -> Thresholds:
    maxima = np.maximum.reduceat(scores, np.cumsum(lengths) - lengths)
    points = (OperatingPoint.MARGINAL, OperatingPoint.POPULATION_TAIL)
    return {point: calibration_threshold(maxima, point) for point in points}


@step
def effective_alert_rate(count: ItemCount) -> Share | None:
    if count <= 0:
        return None
    excess = study_config().calibration.excess_probability
    return Share(1 - math.pow(excess, 1 / count))

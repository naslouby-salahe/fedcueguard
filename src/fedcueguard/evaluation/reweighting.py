import numpy as np

from fedcueguard.config import study_config
from fedcueguard.runtime.logs import step
from fedcueguard.types import BoolVector, FloatMatrix, FloatVector, IntVector, Share


def _crossing(negative: FloatMatrix, rate: Share) -> IntVector:
    stop = negative.sum(axis=1) * rate
    return np.asarray(
        (negative.cumsum(axis=1) > stop[:, np.newaxis]).argmax(axis=1), dtype=np.int64
    )


@step
def reweighted_coverage(
    scores: FloatVector, lengths: IntVector, benign: BoolVector, run_weights: FloatMatrix
) -> FloatVector:
    rate = study_config().evaluation.false_alert_rate
    runs = np.repeat(np.arange(len(lengths)), lengths)
    peaks = np.maximum.reduceat(scores, np.cumsum(lengths) - lengths)
    positive = ~benign[runs]
    adjusted = np.where(positive, scores, peaks[runs])
    order = np.argsort(-adjusted, kind="stable")
    ties = np.concatenate([[0], np.flatnonzero(np.diff(adjusted[order])) + 1])
    weights = run_weights[:, runs[order]] / lengths[runs[order]]
    hits = np.add.reduceat(weights * positive[order], ties, axis=1)
    misses = np.add.reduceat(weights * ~positive[order], ties, axis=1)
    crossing = _crossing(misses, rate)
    rows = np.arange(len(weights))
    stop = misses.sum(axis=1) * rate
    excess = misses.cumsum(axis=1)[rows, crossing] - stop
    share = 1 - excess / misses[rows, crossing]
    reached = hits.cumsum(axis=1)[rows, crossing] - (1 - share) * hits[rows, crossing]
    return np.asarray(reached / hits.sum(axis=1), dtype=np.float64)

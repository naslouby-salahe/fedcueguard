import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.cue import mean_ranks, standardize
from fedcueguard.types import (
    DataIntegrityError,
    FloatVector,
    IntVector,
    ItemCount,
    Membership,
)


def trimmed_count(runs: ItemCount) -> ItemCount:
    return ItemCount(-(-runs // study_config().teacher.trim_divisor))


def gap_cut(scores: IntVector) -> FloatVector:
    trim = trimmed_count(ItemCount(scores.size))
    ordered = np.sort(scores, kind="stable")
    gaps = np.diff(ordered)[trim - 1 : scores.size - trim]
    if not gaps.size or gaps.max() <= 0:
        return np.full(scores.size, Membership.UNDECIDED, dtype=np.float64)
    upper = ordered[trim + np.argmax(gaps) :][:1]
    return (scores >= upper).astype(np.float64)


def traffic_groups(cue: FloatVector) -> FloatVector:
    unit = standardize(cue)
    ordered = np.sort(unit)
    if not np.ptp(ordered):
        raise DataIntegrityError("A constant traffic cue has no direction to split on")
    below = np.arange(1, ordered.size)
    gain = np.cumsum(ordered)[:-1] ** 2 / (below * (ordered.size - below))
    best = np.argmax(np.where(np.diff(ordered) > 0, gain, -1))
    return np.greater(unit, ordered.item(best)).astype(np.float64)


def above_mean_groups(cue: FloatVector) -> FloatVector:
    return (standardize(cue) > 0).astype(np.float64)


def above_median_groups(cue: FloatVector) -> FloatVector:
    return (mean_ranks(standardize(cue)) > cue.size / 2).astype(np.float64)


def _centered(scores: IntVector, groups: FloatVector) -> FloatVector:
    centered = np.zeros(scores.size, dtype=np.float64)
    half = 1 / 2
    labels = np.unique(groups)
    for position in range(labels.size):
        members = np.equal(groups, labels.item(position))
        ranks = mean_ranks(scores[members].astype(np.float64))
        centered[members] = (ranks - half) / np.count_nonzero(members) - half
    return centered


def peer_agreement(first: IntVector, second: IntVector) -> FloatVector:
    groups = gap_cut(first + second)
    one, two = _centered(first, groups), _centered(second, groups)
    shared = np.sign(one) * np.minimum(np.abs(one), np.abs(two))
    return groups + np.where(one * two > 0, shared, 0.0)

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.types import FloatVector


def standardize(values: FloatVector) -> FloatVector:
    if not values.size:
        return values
    spread = np.std(values, dtype=np.float64)
    if spread <= study_config().cue.spread_floor:
        return np.zeros_like(values)
    return (values - np.mean(values, dtype=np.float64)) / spread


def mean_ranks(values: FloatVector) -> FloatVector:
    order = np.sort(values)
    below = np.searchsorted(order, values, side="left")
    through = np.searchsorted(order, values, side="right")
    return (below + through + 1) / 2

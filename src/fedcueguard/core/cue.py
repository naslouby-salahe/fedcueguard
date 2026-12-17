import numpy as np

from fedcueguard.config import study_config
from fedcueguard.types import CueMode, FloatMatrix, FloatVector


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


def _standardized_deviation(run_means: FloatMatrix, reference_means: FloatMatrix) -> FloatMatrix:
    rules = study_config().cue
    mu = reference_means.mean(axis=0)
    sd = np.maximum(reference_means.std(axis=0), rules.deviation_floor)
    return np.clip(np.abs(run_means - mu) / sd, 0, rules.z_clip)


def extract_cue(run_means: FloatMatrix, reference_means: FloatMatrix) -> FloatVector:
    rules = study_config().cue
    match rules.mode:
        case CueMode.SINGLE_COLUMN:
            return np.asarray(run_means[:, rules.column], dtype=np.float64)
        case CueMode.BENIGN_DEVIATION:
            z = _standardized_deviation(run_means, reference_means)
            return np.sqrt(np.mean(z * z, axis=1))
        case CueMode.MULTICUE_MAXZ:
            z = _standardized_deviation(run_means, reference_means)
            return np.asarray(z[:, list(rules.columns)].max(axis=1), dtype=np.float64)

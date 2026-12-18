from collections.abc import Sequence

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.types import ColumnIndex, CueMode, FloatMatrix, FloatVector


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


def _signed_log(values: FloatMatrix) -> FloatMatrix:
    return np.asarray(np.sign(values) * np.log1p(np.abs(values)), dtype=np.float64)


def _robust_deviation(run_means: FloatMatrix, reference_means: FloatMatrix) -> FloatVector:
    rules = study_config().cue
    ref_log = _signed_log(reference_means)
    run_log = _signed_log(run_means)
    median = np.median(ref_log, axis=0)
    iqr = np.quantile(ref_log, rules.upper_quartile, axis=0) - np.quantile(
        ref_log, rules.lower_quartile, axis=0
    )
    mad = np.median(np.abs(ref_log - median), axis=0) * rules.mad_scale
    scale = np.maximum(np.maximum(iqr, mad), rules.robust_floor)
    scaled: FloatMatrix = np.asarray(
        np.clip(np.abs(run_log - median) / scale, 0, rules.z_clip), dtype=np.float64
    )
    topk = max(rules.min_topk, len(scaled.T) // rules.topk_divisor)
    tail: FloatMatrix = np.sort(scaled, axis=1)[:, -topk:]
    return np.sqrt(np.mean(tail * tail, axis=1))


def extract_cue_mode(
    run_means: FloatMatrix,
    reference_means: FloatMatrix,
    mode: CueMode,
    columns: Sequence[ColumnIndex],
) -> FloatVector:
    match mode:
        case CueMode.SINGLE_COLUMN:
            return np.asarray(run_means[:, columns[0]], dtype=np.float64)
        case CueMode.BENIGN_DEVIATION:
            z = _standardized_deviation(run_means, reference_means)
            return np.sqrt(np.mean(z * z, axis=1))
        case CueMode.MULTICUE_MAXZ:
            z = _standardized_deviation(run_means, reference_means)
            return np.asarray(z[:, list(columns)].max(axis=1), dtype=np.float64)
        case CueMode.ROBUST_DEVIATION:
            return _robust_deviation(run_means, reference_means)


def extract_cue(run_means: FloatMatrix, reference_means: FloatMatrix) -> FloatVector:
    rules = study_config().cue
    cols = [rules.column] if rules.mode is CueMode.SINGLE_COLUMN else list(rules.columns)
    return extract_cue_mode(run_means, reference_means, rules.mode, cols)

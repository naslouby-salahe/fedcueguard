import numpy as np

from fedcueguard.config import study_config
from fedcueguard.types import FloatVector, IntVector, Membership


def gap_cut(scores: IntVector) -> FloatVector:
    trim = -(-scores.size // study_config().teacher.trim_divisor)
    ordered = np.sort(scores, kind="stable")
    gaps = np.diff(ordered)[trim - 1 : scores.size - trim]
    if not gaps.size or gaps.max() <= 0:
        return np.full(scores.size, Membership.UNDECIDED, dtype=np.float64)
    upper = ordered[trim + np.argmax(gaps) :][:1]
    return (scores >= upper).astype(np.float64)

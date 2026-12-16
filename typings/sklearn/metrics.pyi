import numpy as np
from numpy.typing import NDArray

def roc_curve(
    y_true: NDArray[np.bool_],
    y_score: NDArray[np.float64],
    *,
    sample_weight: NDArray[np.float64],
    drop_intermediate: bool,
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]: ...
def roc_auc_score(y_true: NDArray[np.bool_], y_score: NDArray[np.float64]) -> float: ...
def average_precision_score(y_true: NDArray[np.bool_], y_score: NDArray[np.float64]) -> float: ...

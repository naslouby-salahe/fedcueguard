import numpy as np
from numpy.typing import NDArray

class LogisticRegression:
    def __init__(
        self,
        *,
        C: float = 1.0,  # noqa: N803
        max_iter: int = 100,
        class_weight: str | None = None,
    ) -> None: ...
    def fit(self, x: NDArray[np.float64], y: NDArray[np.int64]) -> LogisticRegression: ...
    def predict_proba(self, x: NDArray[np.float64]) -> NDArray[np.float64]: ...

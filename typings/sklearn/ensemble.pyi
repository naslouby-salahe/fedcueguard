from typing import Self

import numpy as np
from numpy.typing import NDArray

class _Tree:
    def predict(self, samples: NDArray[np.float64]) -> NDArray[np.float64]: ...

class ExtraTreesRegressor:
    estimators_: list[_Tree]
    def __init__(
        self, *, n_estimators: int, max_features: str, min_samples_leaf: int, random_state: int
    ) -> None: ...
    def fit(
        self,
        samples: NDArray[np.float64],
        targets: NDArray[np.float64],
        sample_weight: NDArray[np.float64] | None = None,
    ) -> Self: ...
    def predict(self, samples: NDArray[np.float64]) -> NDArray[np.float64]: ...

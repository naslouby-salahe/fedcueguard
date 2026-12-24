from typing import Self

import numpy as np
from numpy.typing import NDArray

class _Structure:
    def __getstate__(self) -> dict[str, NDArray[np.float64]]: ...
    node_count: int
    children_left: NDArray[np.intp]
    children_right: NDArray[np.intp]
    feature: NDArray[np.intp]
    threshold: NDArray[np.float64]

class _Tree:
    tree_: _Structure
    def predict(self, samples: NDArray[np.float64]) -> NDArray[np.float64]: ...

class ExtraTreesRegressor:
    estimators_: list[_Tree]
    def __init__(
        self,
        *,
        n_estimators: int,
        max_features: str,
        min_samples_leaf: int,
        random_state: int,
        max_leaf_nodes: int | None = None,
    ) -> None: ...
    def fit(
        self,
        samples: NDArray[np.float64],
        targets: NDArray[np.float64],
        sample_weight: NDArray[np.float64] | None = None,
    ) -> Self: ...
    def predict(self, samples: NDArray[np.float64]) -> NDArray[np.float64]: ...

class RandomForestClassifier:
    estimators_: list[_Tree]
    classes_: NDArray[np.int64]
    def __init__(
        self, *, n_estimators: int, max_depth: int, class_weight: str, random_state: int
    ) -> None: ...
    def fit(self, samples: NDArray[np.float32], targets: NDArray[np.int64]) -> Self: ...
    def predict_proba(self, samples: NDArray[np.float32]) -> NDArray[np.float64]: ...

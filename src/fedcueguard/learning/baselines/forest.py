from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.learning.baselines.neural import Prediction, Samples
from fedcueguard.types import ByteCount, FloatVector, ForestSize, Seed, TreeState

if TYPE_CHECKING:
    from torch import Tensor


def local_forests(
    data: list[Samples], test: Tensor, seed: Seed, size: ForestSize | None = None
) -> Prediction:
    from sklearn.ensemble import RandomForestClassifier

    rules = study_config().baselines
    shape = ForestSize(trees=rules.trees, depth=rules.depth) if size is None else size
    scores: list[FloatVector] = []
    total = 0
    for i, site in enumerate(data):
        model = RandomForestClassifier(
            n_estimators=shape.trees,
            max_depth=shape.depth,
            class_weight="balanced",
            random_state=seed + i,
        )
        model.fit(site.features.numpy(), site.targets.numpy())
        probabilities = model.predict_proba(test.numpy())
        scores.append(probabilities @ model.classes_)
        for tree in model.estimators_:
            state = tree.tree_.__getstate__()
            total += state[TreeState.NODES].nbytes + state[TreeState.LEAF_VALUES].nbytes
    return Prediction(
        np.mean(scores, axis=0), ByteCount(total + np.dtype(np.float64).itemsize), ByteCount(total)
    )

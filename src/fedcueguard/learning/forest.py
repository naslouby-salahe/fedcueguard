from collections.abc import Mapping

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Architecture,
    FloatMatrix,
    FloatVector,
    ItemCount,
    Panels,
    RotationLab,
    Seed,
)


def _random_state(provider: RotationLab) -> Seed:
    rules = study_config().forest
    return Seed(
        rules.seed_per_rotation * provider.rotation.seed
        + rules.seed_per_recipient * provider.recipient_position()
        + provider.lab_position()
    )


def _shared_trees(provider: RotationLab) -> ItemCount:
    trees = np.arange(study_config().forest.trees)
    return ItemCount(np.array_split(trees, len(Architecture) - 1)[provider.lab_position()].size)


@step
def forest_scores(
    training: Panels, target: FloatVector, scored: FloatMatrix, provider: RotationLab
) -> FloatMatrix:
    from sklearn.ensemble import ExtraTreesRegressor

    rules = study_config().forest
    model = ExtraTreesRegressor(
        n_estimators=rules.trees,
        max_features=rules.features_per_split,
        min_samples_leaf=rules.leaf_windows,
        random_state=_random_state(provider),
    )
    fitted = model.fit(
        training.windows,
        np.repeat(target, training.lengths),
        sample_weight=np.repeat(1 / training.lengths, training.lengths),
    )
    leading = [tree.predict(scored) for tree in fitted.estimators_[: _shared_trees(provider)]]
    shared: FloatVector = np.mean(leading, axis=0, dtype=np.float64)
    return np.stack([fitted.predict(scored), shared])


@step
def shared_ensemble(fits: Mapping[RotationLab, FloatMatrix]) -> FloatVector:
    total = sum(_shared_trees(provider) for provider in fits)
    parts = [_shared_trees(provider) * matrix[1] for provider, matrix in fits.items()]
    combined: FloatVector = np.sum(parts, axis=0, dtype=np.float64)
    return combined / total


@step
def cross_fitted_scores(
    features: FloatMatrix, cue: FloatVector, provider: RotationLab
) -> FloatVector:
    from sklearn.ensemble import ExtraTreesRegressor

    rules = study_config().forest
    seed = _random_state(provider)
    order = np.random.default_rng(seed).permutation(cue.size)
    predicted = np.zeros_like(cue)
    for fold, held in enumerate(np.array_split(order, study_config().compact.teacher_folds)):
        kept = np.setdiff1d(np.arange(cue.size), held)
        model = ExtraTreesRegressor(
            n_estimators=rules.trees,
            max_features=rules.features_per_split,
            min_samples_leaf=rules.leaf_windows,
            random_state=seed + fold,
        )
        predicted[held] = model.fit(features[kept], cue[kept]).predict(features[held])
    return predicted

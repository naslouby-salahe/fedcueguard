from collections.abc import Mapping, Sequence

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Architecture,
    FloatMatrix,
    FloatVector,
    ItemCount,
    Panels,
    Pooling,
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
def tree_scores(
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
    return np.stack([tree.predict(scored) for tree in fitted.estimators_])


@step
def forest_scores(
    training: Panels, target: FloatVector, scored: FloatMatrix, provider: RotationLab
) -> FloatMatrix:
    trees = tree_scores(training, target, scored, provider)
    shared: FloatVector = np.mean(trees[: _shared_trees(provider)], axis=0, dtype=np.float64)
    return np.stack([np.sum(trees, axis=0) / len(trees), shared])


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


def _blend(sites: Sequence[FloatMatrix], sizes: Sequence[ItemCount]) -> FloatVector:
    parts = [
        np.mean(trees[:size], axis=0, dtype=np.float64)
        for trees, size in zip(sites, sizes, strict=True)
    ]
    return np.asarray(np.average(parts, axis=0, weights=sizes), dtype=np.float64)


def _personalized(sites: Sequence[FloatMatrix]) -> tuple[FloatVector, ...]:
    study = study_config().forest_study
    return tuple(
        _blend(
            sites,
            [
                ItemCount(study.own_trees if site == lab else study.other_trees)
                for site in range(len(sites))
            ],
        )
        for lab in range(len(sites))
    )


def _leading(sites: Sequence[FloatMatrix]) -> list[ItemCount]:
    parts = np.array_split(np.arange(study_config().forest.trees), len(sites))
    return [ItemCount(part.size) for part in parts]


@step
def pool_trees(sites: Sequence[FloatMatrix], pooling: Pooling) -> tuple[FloatVector, ...]:
    means = [np.mean(trees, axis=0, dtype=np.float64) for trees in sites]
    match pooling:
        case Pooling.INDIVIDUAL:
            return tuple(means)
        case Pooling.SHARED:
            return (_blend(sites, _leading(sites)),)
        case Pooling.PERSONALIZED:
            return _personalized(sites)
        case Pooling.POOLED:
            return (np.mean(means, axis=0),)

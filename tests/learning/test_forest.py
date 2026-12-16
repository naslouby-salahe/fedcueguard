from dataclasses import dataclass

import numpy as np

from fedcueguard.learning.forest import (
    cross_fitted_scores,
    deployed_forest,
    forest_scores,
    pool_trees,
    tree_scores,
)
from fedcueguard.types import (
    Architecture,
    LeafCap,
    Lesson,
    Panels,
    Pooling,
    Rotation,
    RotationLab,
    Seed,
)

PROVIDER = RotationLab(
    rotation=Rotation(seed=Seed(42), recipient=Architecture.MIPS), lab=Architecture.X86
)


@dataclass(frozen=True, slots=True)
class _Reference:
    training: Panels
    target: np.ndarray
    scored: np.ndarray
    trees: np.ndarray
    mean: np.ndarray
    nodes: list[int]


def _reference(trees: int = 16, leaves: int | None = None) -> _Reference:
    from sklearn.ensemble import ExtraTreesRegressor

    generator = np.random.default_rng(3)
    lengths = generator.integers(1, 6, size=30).astype(np.int64)
    windows = (
        generator.random((lengths.sum(dtype=np.int64).item(), 5))
        .astype(np.float32)
        .astype(np.float64)
    )
    target = generator.random(lengths.size)
    forest = ExtraTreesRegressor(
        n_estimators=trees,
        max_features="sqrt",
        max_leaf_nodes=leaves,
        min_samples_leaf=2,
        random_state=100 * 42 + 3 * 1 + 2,
    ).fit(windows, np.repeat(target, lengths), np.repeat(1 / lengths, lengths))
    scored = generator.random((40, 5)).astype(np.float32).astype(np.float64)
    predicted = np.stack([tree.predict(scored) for tree in forest.estimators_])
    sizes = [tree.tree_.node_count for tree in forest.estimators_]
    return _Reference(
        Panels(windows.astype(np.float64), lengths),
        target,
        scored,
        predicted,
        forest.predict(scored),
        sizes,
    )


def test_the_detector_is_the_forest_the_design_specifies_with_run_balanced_weights() -> None:
    case = _reference()
    found = forest_scores(case.training, case.target, case.scored, PROVIDER)
    shared: np.ndarray = np.mean(case.trees[:5], axis=0, dtype=np.float64)
    assert np.array_equal(found, np.stack([case.mean, shared]))


def test_the_teacher_predicts_every_program_from_models_that_never_saw_it() -> None:
    from sklearn.ensemble import ExtraTreesRegressor

    generator = np.random.default_rng(8)
    features = generator.integers(0, 2, size=(40, 6)).astype(np.float64)
    cue = features[:, 0] + generator.random(40)
    seed = 100 * 42 + 3 * 1 + 2
    expected = np.zeros(40)
    for fold, held in enumerate(np.array_split(np.random.default_rng(seed).permutation(40), 4)):
        kept = np.setdiff1d(np.arange(40), held)
        model = ExtraTreesRegressor(
            n_estimators=16, max_features="sqrt", min_samples_leaf=2, random_state=seed + fold
        )
        expected[held] = model.fit(features[kept], cue[kept]).predict(features[held])
    np.testing.assert_array_equal(cross_fitted_scores(features, cue, PROVIDER), expected)


def test_every_tree_scores_the_windows_on_its_own_and_their_mean_is_the_forest() -> None:
    case = _reference()
    found = tree_scores(case.training, case.target, case.scored, PROVIDER)
    assert found.shape == (16, 40)
    np.testing.assert_array_equal(found, case.trees)
    np.testing.assert_allclose(found.mean(axis=0), case.mean, atol=1e-15)


def _sites() -> list[np.ndarray]:
    generator = np.random.default_rng(12)
    return [generator.random((16, 9)) for _ in range(3)]


def test_individual_pooling_scores_each_site_with_all_of_its_own_trees() -> None:
    sites = _sites()
    found = pool_trees(sites, Pooling.INDIVIDUAL)
    assert len(found) == 3
    for site, scores in zip(sites, found, strict=True):
        np.testing.assert_allclose(scores, site.mean(axis=0), atol=1e-15)


def test_shared_pooling_averages_the_leading_trees_of_each_site_weighted_by_their_number() -> None:
    sites = _sites()
    (found,) = pool_trees(sites, Pooling.SHARED)
    expected = (6 * sites[0][:6].mean(0) + 5 * sites[1][:5].mean(0) + 5 * sites[2][:5].mean(0)) / 16
    np.testing.assert_allclose(found, expected, atol=1e-15)


def test_personalized_pooling_takes_eight_own_trees_and_four_from_each_other_site() -> None:
    sites = _sites()
    found = pool_trees(sites, Pooling.PERSONALIZED)
    assert len(found) == 3
    for own, scores in enumerate(found):
        sizes = [8 if site == own else 4 for site in range(3)]
        expected = sum(
            size * trees[:size].mean(0) for size, trees in zip(sizes, sites, strict=True)
        ) / sum(sizes)
        np.testing.assert_allclose(scores, expected, atol=1e-15)


def test_pooled_pooling_averages_the_site_forests_equally() -> None:
    sites = _sites()
    (found,) = pool_trees(sites, Pooling.POOLED)
    np.testing.assert_allclose(found, np.mean([site.mean(0) for site in sites], axis=0), atol=1e-15)


def test_a_deployed_forest_scores_with_its_encoded_trees_and_costs_what_they_take_to_write() -> (
    None
):
    case = _reference()
    found = deployed_forest(Lesson(case.training, case.target), case.scored, PROVIDER, None)
    assert found.scores.shape == (5, 40)
    np.testing.assert_array_equal(found.scores, case.trees[:5].astype(np.float32))
    assert found.size == 5 * sum(case.nodes[:5])


def test_a_leaf_cap_bounds_every_tree_and_the_encoding_stays_equivalent() -> None:
    case = _reference(5, 4)
    found = deployed_forest(Lesson(case.training, case.target), case.scored, PROVIDER, LeafCap(4))
    np.testing.assert_array_equal(found.scores, case.trees.astype(np.float32))
    assert found.size == 5 * sum(case.nodes)
    assert max(case.nodes) <= 2 * 4 - 1

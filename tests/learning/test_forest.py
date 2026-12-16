import numpy as np

from fedcueguard.learning.forest import forest_scores
from fedcueguard.types import Architecture, Panels, Rotation, RotationLab, Seed

PROVIDER = RotationLab(
    rotation=Rotation(seed=Seed(42), recipient=Architecture.MIPS), lab=Architecture.X86
)


def test_the_detector_is_the_forest_the_design_specifies_with_run_balanced_weights() -> None:
    from sklearn.ensemble import ExtraTreesRegressor

    generator = np.random.default_rng(3)
    lengths = generator.integers(1, 6, size=30).astype(np.int64)
    windows = generator.random((lengths.sum(dtype=np.int64).item(), 5))
    target = generator.random(lengths.size)
    scored = generator.random((40, 5))
    reference = ExtraTreesRegressor(
        n_estimators=16,
        max_features="sqrt",
        min_samples_leaf=2,
        random_state=100 * 42 + 3 * 1 + 2,
    ).fit(windows, np.repeat(target, lengths), np.repeat(1 / lengths, lengths))
    found = forest_scores(Panels(windows, lengths), target, scored, PROVIDER)
    leading = [tree.predict(scored) for tree in reference.estimators_[:5]]
    shared: np.ndarray = np.mean(leading, axis=0, dtype=np.float64)
    assert np.array_equal(found, np.stack([reference.predict(scored), shared]))

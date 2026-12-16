import numpy as np

from fedcueguard.types import BoolVector, FloatVector, IntVector


def scored_runs(
    seed: int, runs: int, longest: int, lift: float
) -> tuple[FloatVector, IntVector, BoolVector]:
    generator = np.random.default_rng(seed)
    lengths = generator.integers(1, longest, size=runs).astype(np.int64)
    benign = generator.random(runs) < 0.6
    total = lengths.sum(dtype=np.int64).item()
    scores = np.round(generator.random(total) + np.repeat(~benign, lengths) * lift, 1)
    return scores, lengths, benign

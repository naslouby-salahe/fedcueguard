import numpy as np

from fedcueguard.core.permutation import permuted_panel
from fedcueguard.types import Architecture, ExchangeSide, Rotation, RotationLab, Seed


def test_the_panel_is_the_observed_row_then_the_seeded_permutations_in_order() -> None:
    values = np.arange(50, dtype=np.float64)
    provider = RotationLab(
        rotation=Rotation(seed=Seed(41), recipient=Architecture.MIPS), lab=Architecture.X86
    )
    generator = np.random.default_rng([41, 1, 2, 500])
    later = [generator.permutation(values).astype(np.float64) for _ in range(999)]
    panel = permuted_panel(values, provider, ExchangeSide.RECEIVER)
    assert np.array_equal(panel, np.stack([values, *later]))

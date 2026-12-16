from itertools import product

import numpy as np
import pytest

from fedcueguard.core.certificate import certify
from fedcueguard.core.partition import gap_cut
from fedcueguard.types import FloatMatrix, IntVector
from tests.support.tables import population, settings, unknown_manifests, with_rules, write_tables


def _use(section: str, changes: dict[str, int]) -> None:
    document = settings(population(), unknown_manifests())
    write_tables(population(), with_rules(document, section, changes))


def _box(seed: int) -> tuple[FloatMatrix, IntVector, IntVector]:
    generator = np.random.default_rng(seed)
    hosts = (generator.random((8, 4)) < 0.5).astype(np.float64)
    center = generator.integers(-12, 13, size=4)
    radius = generator.integers(0, 3, size=4)
    return hosts, center, radius


def _memberships(hosts: FloatMatrix, center: IntVector, radius: IntVector) -> set[bytes]:
    offsets = np.arange(-radius.max(), radius.max() + 1)
    grid = np.array(list(product(offsets, repeat=center.size)), dtype=np.int64)
    completions = grid[np.all(np.abs(grid) <= radius, axis=1)] + center
    rows = hosts.astype(np.int64)
    singles = np.split(completions, len(completions))
    return {gap_cut(rows @ single.reshape(-1)).tobytes() for single in singles}


def test_the_design_example_is_certified_despite_the_lone_outlier() -> None:
    hosts = np.array([[1, 0]] + [[0, 0]] * 9 + [[0, 1]] * 11, dtype=np.float64)
    center, radius = np.array([-10, 4]), np.array([1, 1])
    assert certify(hosts, center, radius)
    assert len(_memberships(hosts, center, radius)) == 1


def test_every_certified_box_has_one_grouping_over_all_of_its_completions() -> None:
    _use("teacher", {"trim_divisor": 4})
    certified = 0
    for seed in range(600):
        hosts, center, radius = _box(seed)
        if certify(hosts, center, radius):
            certified += 1
            (only,) = _memberships(hosts, center, radius)
            assert only == gap_cut(hosts.astype(np.int64) @ center).tobytes(), seed
    assert certified > 100


def test_shared_uncertainty_certifies_everything_the_independent_bounds_do_and_more() -> None:
    _use("teacher", {"trim_divisor": 3})
    shared = [bool(certify(*_box(seed))) for seed in range(600)]
    document = with_rules(
        settings(population(), unknown_manifests()), "teacher", {"trim_divisor": 3}
    )
    write_tables(population(), with_rules(document, "protocol", {"refinement_limit": 0}))
    independent = [bool(certify(*_box(seed))) for seed in range(600)]
    assert all(found >= cheap for found, cheap in zip(shared, independent, strict=True))
    assert sum(shared) > sum(independent)


@pytest.mark.parametrize(
    ("center", "radius"),
    [([0, 0], [0, 0]), ([1, 0], [3, 3])],
)
def test_no_split_or_an_unordered_split_is_never_certified(
    center: list[int], radius: list[int]
) -> None:
    hosts = np.array([[1, 0]] * 10 + [[0, 1]] * 10, dtype=np.float64)
    assert not certify(hosts, np.array(center), np.array(radius))

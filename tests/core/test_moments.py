import numpy as np

from fedcueguard.core.cue import mean_ranks, standardize
from fedcueguard.core.moments import fixed_point_moment


def test_the_endpoints_saturate_where_the_design_says() -> None:
    cue = np.array([0.0, 1.0])
    hosts = np.array([[0.0, 1.0, 1.0], [1.0, 0.0, 1.0]])
    assert fixed_point_moment(cue, hosts).tolist() == [8_388_607, -8_388_608, 0]


def test_a_moment_is_the_scaled_rounded_covariance_with_the_cue() -> None:
    generator = np.random.default_rng(1)
    cue = generator.random(30)
    hosts = generator.integers(0, 2, size=(30, 5)).astype(np.float64)
    unit = (cue - np.mean(cue, dtype=np.float64)) / np.std(cue, dtype=np.float64)
    expected = np.rint(hosts.T @ unit / 30 * 2**24).astype(np.int64)
    assert fixed_point_moment(cue, hosts).tolist() == expected.tolist()


def test_ties_share_their_mean_rank() -> None:
    assert mean_ranks(np.array([3.0, 1.0, 3.0, 2.0])).tolist() == [3.5, 1.0, 3.5, 2.0]


def test_standardizing_nothing_returns_nothing() -> None:
    assert standardize(np.empty(0)).size == 0

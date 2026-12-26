import numpy as np
import pytest

from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.core.receiver import pooled_target, rank_target, receive
from fedcueguard.types import (
    Architecture,
    FloatMatrix,
    FloatVector,
    IntVector,
    ItemCount,
    Rotation,
    RotationLab,
    Seed,
    TargetSource,
)
from tests.support.tables import z_scores

PROVIDER = RotationLab(
    rotation=Rotation(seed=Seed(41), recipient=Architecture.MIPS), lab=Architecture.X86
)


def _lab(programs: int, strength: float, seed: int = 0) -> tuple[FloatVector, FloatMatrix]:
    generator = np.random.default_rng(seed)
    hosts = generator.integers(0, 2, size=(programs, 4)).astype(np.float64)
    cue = strength * hosts[:, 0] + generator.random(programs)
    return cue, hosts


def _peers(strength: float) -> list[IntVector]:
    return [fixed_point_moment(*_lab(80, strength, seed)) for seed in (1, 2)]


def test_agreeing_peers_give_a_grouping_that_the_provider_accepts() -> None:
    cue, hosts = _lab(60, strength=5)
    result = receive(cue, hosts, _peers(5), PROVIDER)
    assert (result.source, result.qualifying_rows) == (TargetSource.PARTITION, ItemCount(1))
    groups = np.array(result.groups)
    assert groups.tolist() == hosts[:, 0].tolist()
    expected = z_scores(z_scores(groups) + z_scores(cue))
    assert np.array(result.target) == pytest.approx(expected)


def test_without_an_accepted_peer_the_target_is_the_local_cue_ranks() -> None:
    cue, hosts = _lab(30, strength=1)
    result = receive(cue, hosts, [], PROVIDER)
    ranks = np.argsort(np.argsort(cue)).astype(np.float64) + 1
    assert (result.source, result.groups) == (TargetSource.NO_PEER, ())
    assert np.array(result.target) == pytest.approx(z_scores(ranks))


def test_a_grouping_the_local_cue_does_not_support_is_rejected() -> None:
    cue, hosts = _lab(60, strength=0)
    result = receive(cue, hosts, _peers(5), PROVIDER)
    assert result.source is TargetSource.REJECTED
    assert result.qualifying_rows > 50


def test_a_constant_grouping_is_rejected() -> None:
    cue, hosts = _lab(30, strength=1)
    result = receive(cue, np.ones_like(hosts), _peers(5), PROVIDER)
    assert (result.source, result.qualifying_rows) == (TargetSource.REJECTED, ItemCount(1000))


def test_provider_permutations_follow_the_seed_recipe_of_the_design() -> None:
    cue, hosts = _lab(40, strength=0.3)
    result = receive(cue, hosts, _peers(5), PROVIDER)
    generator = np.random.default_rng([41, 1, 2, 500])
    unit = z_scores(cue)
    panel = [unit, *[generator.permutation(unit).astype(np.float64) for _ in range(999)]]
    field = z_scores(np.array(result.groups))
    statistics = [np.sum(row * field, dtype=np.float64) for row in panel]
    expected = sum(value >= statistics[0] - 1e-10 for value in statistics)
    assert 1 < expected < 1000
    assert result.qualifying_rows == expected


def test_the_unchecked_target_is_the_accepted_target_without_the_alignment_test() -> None:
    cue, hosts = _lab(60, strength=5)
    accepted = receive(cue, hosts, _peers(5), PROVIDER)
    assert pooled_target(cue, hosts, _peers(5)) == accepted.target
    weak_cue, weak_hosts = _lab(60, strength=0)
    rejected = receive(weak_cue, weak_hosts, _peers(5), PROVIDER)
    assert rejected.source is TargetSource.REJECTED
    assert pooled_target(weak_cue, weak_hosts, _peers(5)) != rejected.target


def test_the_rank_target_is_what_a_provider_without_peers_receives() -> None:
    cue, hosts = _lab(30, strength=1)
    assert rank_target(cue) == receive(cue, hosts, [], PROVIDER).target

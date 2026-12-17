import numpy as np
import pytest

from fedcueguard.config import study_config
from fedcueguard.core.partition import gap_cut
from fedcueguard.protocol.session import (
    SenderSize,
    midpoint_exchange,
    payload_bytes,
    progressive_exchange,
)
from fedcueguard.types import (
    Architecture,
    ByteCount,
    ConfigurationError,
    FloatMatrix,
    IntVector,
    ItemCount,
    Membership,
)
from tests.support.tables import population, settings, unknown_manifests, with_rules, write_tables


def _lab(seed: int) -> tuple[FloatMatrix, dict[Architecture, IntVector]]:
    generator = np.random.default_rng(seed)
    hosts = (generator.random((30, 20)) < 0.4).astype(np.float64)
    moments = {
        lab: generator.integers(-(2**20), 2**20, size=20)
        for lab in (Architecture.ARM, Architecture.MIPS)
    }
    return hosts, moments


@pytest.mark.parametrize("seed", range(20))
def test_stopping_early_gives_the_grouping_of_the_full_precision_sum(seed: int) -> None:
    hosts, moments = _lab(seed)
    total = np.sum(list(moments.values()), axis=0, dtype=np.int64)
    found = progressive_exchange(hosts, moments, ItemCount(2))
    assert np.array_equal(found.groups, gap_cut(hosts.astype(np.int64) @ total))
    assert 4 <= found.planes <= 24
    assert found.rounds == found.planes - 3
    replies = min(found.planes, 23) - 3
    assert found.payload == 2 + 2 * (3 + found.planes * 3 + replies)


def test_one_shot_sends_all_its_planes_once_and_needs_no_reply() -> None:
    hosts, moments = _lab(0)
    found = midpoint_exchange(hosts, moments, ItemCount(2), ItemCount(8))
    assert (found.planes, found.rounds, found.payload) == (8, 1, 2 + 2 * (3 + 8 * 3))


def test_when_no_peer_passed_only_the_status_bytes_are_sent() -> None:
    hosts, _ = _lab(0)
    found = progressive_exchange(hosts, {}, ItemCount(2))
    assert (found.planes, found.rounds, found.payload, found.groups.size) == (0, 0, 2, 0)


@pytest.mark.parametrize(
    ("planes", "replies", "expected"), [(7, 4, 234), (24, 20, 708), (24, 0, 668)]
)
def test_the_byte_count_matches_the_worked_figures_of_the_design(
    planes: int, replies: int, expected: int
) -> None:
    sizes = (SenderSize(ByteCount(21), ByteCount(13)), SenderSize(ByteCount(21), ByteCount(13)))
    found = payload_bytes(ItemCount(2), sizes, ItemCount(planes), ItemCount(replies))
    assert found == expected


def test_more_planes_than_a_coefficient_has_are_refused_by_the_configuration() -> None:
    document = settings(population(), unknown_manifests())
    write_tables(population(), with_rules(document, "protocol", {"initial_planes": 25}))
    with pytest.raises(ConfigurationError, match="planes cannot exceed"):
        _ = study_config()


def test_progressive_exchange_returns_immediately_on_all_zero_moments() -> None:
    hosts, _ = _lab(0)
    zero_moments = {
        lab: np.zeros(len(hosts.T), dtype=np.int64) for lab in (Architecture.ARM, Architecture.MIPS)
    }
    found = progressive_exchange(hosts, zero_moments, ItemCount(2))
    assert (found.planes, found.rounds) == (0, 0)
    assert found.payload == 2 + 2 * 3
    np.testing.assert_array_equal(
        found.groups, np.full(len(hosts), Membership.UNDECIDED, dtype=np.float64)
    )

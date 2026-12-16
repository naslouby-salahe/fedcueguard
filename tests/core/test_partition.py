import numpy as np
import pytest

from fedcueguard.core.partition import (
    above_mean_groups,
    above_median_groups,
    gap_cut,
    kmeans_groups,
    peer_agreement,
    presence,
    program_means,
    signed_log,
    traffic_groups,
)
from fedcueguard.types import DataIntegrityError, FloatVector, Panels, Seed


def _cut(scores: list[int]) -> list[float]:
    return [value.item() for value in gap_cut(np.array(scores, dtype=np.int64)).flat]


def test_the_design_example_splits_ten_against_eleven_not_the_lone_outlier() -> None:
    scores = [-10, *[0] * 9, *[4] * 11]
    assert _cut(scores) == [0.0] * 10 + [1.0] * 11


@pytest.mark.parametrize(("runs", "outliers"), [(20, 1), (40, 2)])
def test_the_trim_grows_just_past_each_multiple_of_twenty(runs: int, outliers: int) -> None:
    allowed = [0] * (runs - outliers) + [9] * outliers
    refused = [0] * (runs + 1 - outliers) + [9] * outliers
    assert _cut(allowed) == [0.0] * (runs - outliers) + [1.0] * outliers
    assert _cut(refused) == [0.5] * (runs + 1)


def test_the_earliest_of_two_equal_gaps_wins() -> None:
    assert _cut([0, 5, 10]) == [0.0, 1.0, 1.0]


def test_membership_follows_the_row_whatever_order_the_rows_arrive_in() -> None:
    assert _cut([7, 0, 7, 0, 1]) == [1.0, 0.0, 1.0, 0.0, 0.0]


@pytest.mark.parametrize("scores", [[3], [], [2, 2, 2]])
def test_nothing_to_split_gives_every_row_one_half(scores: list[int]) -> None:
    assert _cut(scores) == [0.5] * len(scores)


def test_traffic_fallback_minimizes_within_group_error() -> None:
    np.testing.assert_array_equal(
        traffic_groups(np.array([0.0, 8.0, 1.0, 2.0, 9.0])), [0, 1, 0, 0, 1]
    )
    with pytest.raises(DataIntegrityError):
        traffic_groups(np.zeros(4))


def test_the_traffic_rules_split_at_the_mean_and_at_the_median_rank() -> None:
    cue = np.array([0.0, 1.0, 2.0, 3.0, 14.0])
    np.testing.assert_array_equal(above_mean_groups(cue), [0, 0, 0, 0, 1])
    np.testing.assert_array_equal(above_median_groups(cue), [0, 0, 1, 1, 1])
    np.testing.assert_array_equal(above_median_groups(np.array([1.0, 1.0, 2.0, 2.0])), [0, 0, 1, 1])


def test_peer_agreement_keeps_the_group_and_adds_the_rank_both_peers_share_inside_it() -> None:
    first = np.array([0, 1, 2, 3, 30, 31, 32, 33], dtype=np.int64)
    second = np.array([0, 1, 3, 2, 30, 32, 31, 33], dtype=np.int64)
    found = peer_agreement(first, second)
    groups = gap_cut(first + second)
    np.testing.assert_array_equal(groups, [0, 0, 0, 0, 1, 1, 1, 1])
    expected = [-0.375, -0.125, 0.125, 0.125, -0.375, 0.0, 0.0, 0.375]
    np.testing.assert_allclose(found - groups, expected, atol=1e-15)


def test_peer_agreement_is_zero_inside_a_group_where_the_peers_disagree_on_the_order() -> None:
    first = np.array([0, 1, 2, 3, 30, 31, 32, 33], dtype=np.int64)
    second = np.array([3, 2, 1, 0, 33, 32, 31, 30], dtype=np.int64)
    np.testing.assert_array_equal(peer_agreement(first, second), gap_cut(first + second))


def _panels() -> Panels:
    windows = np.array([[0.0, -3.0], [2.0, 1.0], [0.0, 0.0], [4.0, 7.0], [8.0, -1.0]])
    return Panels(windows, np.array([2, 1, 2], dtype=np.int64))


def test_program_means_average_the_windows_of_each_program_in_order() -> None:
    np.testing.assert_array_equal(program_means(_panels()), [[1.0, -1.0], [0.0, 0.0], [6.0, 3.0]])


def test_presence_marks_positive_values_and_keeps_the_program_lengths() -> None:
    found = presence(_panels())
    np.testing.assert_array_equal(found.windows, [[0, 0], [1, 1], [0, 0], [1, 1], [1, 0]])
    np.testing.assert_array_equal(found.lengths, [2, 1, 2])


def test_the_signed_log_keeps_the_sign_and_compresses_the_magnitude() -> None:
    found = signed_log(_panels())
    np.testing.assert_allclose(
        found.windows[:, 1], [-np.log(4.0), np.log(2.0), 0.0, np.log(8.0), -np.log(2.0)]
    )
    np.testing.assert_array_equal(found.lengths, [2, 1, 2])


def test_two_means_follow_the_cue_whichever_label_the_clusters_get() -> None:
    low = np.zeros((6, 3)) + np.arange(6)[:, np.newaxis] * 0.01
    features = np.concatenate([low, low + 5.0])
    rising: FloatVector = np.asarray(
        np.repeat([0.0, 1.0], 6) + np.arange(12) * 0.001, dtype=np.float64
    )
    falling: FloatVector = np.asarray(-rising, dtype=np.float64)
    np.testing.assert_array_equal(
        kmeans_groups(features, rising, Seed(3)), np.repeat([0.0, 1.0], 6)
    )
    np.testing.assert_array_equal(
        kmeans_groups(features, falling, Seed(3)), np.repeat([1.0, 0.0], 6)
    )


def test_a_constant_feature_does_not_move_the_two_means() -> None:
    features = np.concatenate([np.zeros((5, 2)), np.ones((5, 2)) * 4.0])
    constant = np.concatenate([features, np.full((10, 1), 7.0)], axis=1)
    cue = np.repeat([0.0, 1.0], 5)
    np.testing.assert_array_equal(
        kmeans_groups(constant, cue, Seed(3)), kmeans_groups(features, cue, Seed(3))
    )

import numpy as np
import pytest

from fedcueguard.core.partition import gap_cut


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

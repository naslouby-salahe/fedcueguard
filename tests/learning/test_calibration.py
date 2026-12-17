from math import comb
from math import pow as float_pow

import numpy as np
import pytest

from fedcueguard.learning.calibration import (
    calibration_rank,
    calibration_threshold,
    effective_alert_rate,
)
from fedcueguard.types import ItemCount, OperatingPoint


def test_the_marginal_rank_is_the_ceiling_of_95_percent_of_one_more_run() -> None:
    for count in range(1, 1001):
        rank = -(-95 * (count + 1) // 100)
        expected = rank if rank <= count else None
        assert calibration_rank(ItemCount(count), OperatingPoint.MARGINAL) == expected, count


def test_the_tail_rank_is_the_smallest_the_binomial_bound_allows() -> None:
    for count in range(1, 151):
        tail = [0] * (count + 2)
        for rank in range(count, -1, -1):
            tail[rank] = tail[rank + 1] + comb(count, rank) * 95**rank * 5 ** (count - rank)
        allowed = [rank for rank in range(count + 1) if tail[rank] * 100 <= 5 * 100**count]
        expected = allowed[0] if allowed else None
        assert calibration_rank(ItemCount(count), OperatingPoint.POPULATION_TAIL) == expected, count


@pytest.mark.parametrize(
    ("count", "point", "expected"),
    [
        (90, OperatingPoint.MARGINAL, 87),
        (90, OperatingPoint.POPULATION_TAIL, 90),
        (58, OperatingPoint.POPULATION_TAIL, None),
        (59, OperatingPoint.POPULATION_TAIL, 59),
        (18, OperatingPoint.MARGINAL, None),
    ],
)
def test_the_threshold_is_that_order_statistic_of_the_run_maxima(
    count: int, point: OperatingPoint, expected: int | None
) -> None:
    maxima = np.random.default_rng(1).permutation(np.arange(1.0, count + 1))
    assert calibration_threshold(maxima, point) == expected


def test_effective_alert_rate_gives_exact_finite_sample_tail_guarantee() -> None:
    assert effective_alert_rate(ItemCount(0)) is None
    below = effective_alert_rate(ItemCount(58))
    at_boundary = effective_alert_rate(ItemCount(59))
    small = effective_alert_rate(ItemCount(20))
    assert below is not None
    assert below > 0.05
    assert at_boundary is not None
    assert at_boundary <= 0.05
    assert small == pytest.approx(1 - float_pow(0.05, 1 / 20))

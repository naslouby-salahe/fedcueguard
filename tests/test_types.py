import json
from typing import cast

import pytest
from pydantic import ValidationError

from fedcueguard.types import (
    ByteCount,
    DurationSeconds,
    FiniteFloat,
    FrozenRecord,
    InvalidValueError,
    ItemCount,
    NonNegativeFloat,
    NonNegativeInt,
    Percent,
    PositiveFloat,
    PositiveInt,
    Seed,
    WorkerCount,
)

NAN = float("nan")
INFINITY = float("inf")


class _Limits(FrozenRecord):
    workers: WorkerCount
    seconds: DurationSeconds


@pytest.mark.parametrize(
    ("kind", "value"),
    [
        (FiniteFloat, NAN),
        (FiniteFloat, INFINITY),
        (FiniteFloat, -INFINITY),
        (NonNegativeFloat, -0.5),
        (PositiveFloat, 0.0),
        (Percent, 100.5),
        (DurationSeconds, NAN),
        (NonNegativeInt, -1),
        (PositiveInt, 0),
        (ItemCount, 2.5),
        (ByteCount, NAN),
        (WorkerCount, 0),
        (Seed, -41),
    ],
)
def test_a_value_outside_its_range_cannot_be_constructed(kind: type, value: float) -> None:
    constructor = cast("type[FiniteFloat]", kind)
    with pytest.raises(InvalidValueError, match=kind.__name__):
        _ = constructor(value)


def test_valid_values_still_behave_like_numbers() -> None:
    assert WorkerCount(4) + 1 == 5
    assert Percent(100) == 100.0
    assert json.dumps({"seconds": DurationSeconds(1.5), "workers": WorkerCount(2)}) == (
        '{"seconds": 1.5, "workers": 2}'
    )


def test_records_validate_the_same_types_when_loading() -> None:
    limits = _Limits.model_validate({"workers": 3, "seconds": 2})
    assert isinstance(limits.workers, WorkerCount)
    assert isinstance(limits.seconds, DurationSeconds)


@pytest.mark.parametrize(
    "document",
    [{"workers": 0, "seconds": 1}, {"workers": 1, "seconds": INFINITY}, {"workers": "x"}],
)
def test_records_reject_the_same_values(document: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        _ = _Limits.model_validate(document)

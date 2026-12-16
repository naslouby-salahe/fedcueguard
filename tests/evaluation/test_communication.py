import pytest

from fedcueguard.evaluation.communication import FitExchange, summarize_exchanges
from fedcueguard.types import (
    Architecture,
    ByteCount,
    ExchangePolicy,
    ItemCount,
    Rotation,
    RotationLab,
    Seed,
    Switch,
)


def _fit(payload: int, rounds: int, *, supported: bool, agrees: bool) -> FitExchange:
    rotation = Rotation(seed=Seed(41), recipient=Architecture.MIPS)
    return FitExchange(
        provider=RotationLab(rotation=rotation, lab=Architecture.ARM),
        supported=Switch(supported),
        payload={ExchangePolicy.PROGRESSIVE: ByteCount(payload)},
        rounds={ExchangePolicy.PROGRESSIVE: ItemCount(rounds)},
        agrees={ExchangePolicy.PROGRESSIVE: Switch(agrees)},
    )


def test_only_supported_fits_enter_the_means_and_maxima() -> None:
    report = summarize_exchanges(
        (
            _fit(200, 4, supported=True, agrees=True),
            _fit(301, 7, supported=True, agrees=False),
            _fit(900, 21, supported=False, agrees=True),
        )
    )
    found = report.policies[ExchangePolicy.PROGRESSIVE]
    assert report.supported_fits == 2
    assert (found.mean_bytes, found.max_bytes) == pytest.approx((250.5, 301))
    assert (found.mean_rounds, found.agreements) == pytest.approx((5.5, 1))


def test_no_supported_fit_means_no_summary() -> None:
    report = summarize_exchanges((_fit(2, 0, supported=False, agrees=True),))
    assert (report.supported_fits, report.policies) == (0, {})
    assert len(report.results) == 1

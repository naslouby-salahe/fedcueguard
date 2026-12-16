from collections.abc import Mapping
from statistics import fmean

from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ByteCount,
    ExchangePolicy,
    FrozenRecord,
    ItemCount,
    MeanBytes,
    MeanRounds,
    RotationLab,
    Switch,
)


class FitExchange(FrozenRecord):
    provider: RotationLab
    supported: Switch
    payload: Mapping[ExchangePolicy, ByteCount]
    rounds: Mapping[ExchangePolicy, ItemCount]
    agrees: Mapping[ExchangePolicy, Switch]


class PolicySummary(FrozenRecord):
    mean_bytes: MeanBytes
    max_bytes: ByteCount
    mean_rounds: MeanRounds
    agreements: ItemCount


class ExchangeReport(FrozenRecord):
    supported_fits: ItemCount
    policies: Mapping[ExchangePolicy, PolicySummary]
    results: tuple[FitExchange, ...]


def _policy_summary(fits: list[FitExchange], policy: ExchangePolicy) -> PolicySummary:
    return PolicySummary(
        mean_bytes=MeanBytes(fmean(fit.payload[policy] for fit in fits)),
        max_bytes=max(fit.payload[policy] for fit in fits),
        mean_rounds=MeanRounds(fmean(fit.rounds[policy] for fit in fits)),
        agreements=ItemCount(sum(fit.agrees[policy] for fit in fits)),
    )


@step
def summarize_exchanges(results: tuple[FitExchange, ...]) -> ExchangeReport:
    supported = [fit for fit in results if fit.supported]
    policies = tuple(supported[0].payload) if supported else ()
    return ExchangeReport(
        supported_fits=ItemCount(len(supported)),
        policies={policy: _policy_summary(supported, policy) for policy in policies},
        results=results,
    )

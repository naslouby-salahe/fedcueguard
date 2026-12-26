from collections.abc import Mapping, Sequence
from statistics import fmean, median

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Architecture,
    ComparisonRule,
    CoverageDifference,
    FrozenRecord,
    ItemCount,
    ProviderGroup,
    RotationLab,
    Share,
    Switch,
)


class FitDraws(FrozenRecord):
    provider: RotationLab
    supported: Switch
    plain: Mapping[ComparisonRule, Share]
    draws: Mapping[ComparisonRule, tuple[Share, ...]]


class IntervalRow(FrozenRecord):
    group: ProviderGroup
    rule: ComparisonRule
    fits: ItemCount
    mean: CoverageDifference
    median: CoverageDifference
    lower: CoverageDifference
    upper: CoverageDifference


class UncertaintyReport(FrozenRecord):
    draws: ItemCount
    rows: tuple[IntervalRow, ...]


def _member(group: ProviderGroup, lab: Architecture) -> Switch:
    match group:
        case ProviderGroup.ALL:
            return Switch(1)
        case ProviderGroup.ARM:
            return Switch(lab is Architecture.ARM)
        case ProviderGroup.OTHERS:
            return Switch(lab is not Architecture.ARM)


def _row(group: ProviderGroup, rule: ComparisonRule, fits: Sequence[FitDraws]) -> IntervalRow:
    rules = study_config().uncertainty
    observed = [fit.plain[ComparisonRule.FEDCUEGUARD] - fit.plain[rule] for fit in fits]
    replicates = np.mean(
        [np.subtract(fit.draws[ComparisonRule.FEDCUEGUARD], fit.draws[rule]) for fit in fits],
        axis=0,
    )
    bounds = np.quantile(replicates, [rules.lower, rules.upper])
    return IntervalRow(
        group=group,
        rule=rule,
        fits=ItemCount(len(fits)),
        mean=CoverageDifference(fmean(observed)),
        median=CoverageDifference(median(observed)),
        lower=CoverageDifference(bounds.take(0).item()),
        upper=CoverageDifference(bounds.take(1).item()),
    )


@step
def summarize_uncertainty(fits: Sequence[FitDraws]) -> UncertaintyReport:
    supported = [fit for fit in fits if fit.supported]
    return UncertaintyReport(
        draws=study_config().uncertainty.draws,
        rows=tuple(
            _row(group, rule, [fit for fit in supported if _member(group, fit.provider.lab)])
            for group in ProviderGroup
            for rule in study_config().uncertainty.comparators
        ),
    )

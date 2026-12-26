from collections.abc import Collection, Mapping
from statistics import fmean, median

from fedcueguard.config import study_config
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Architecture,
    ComparisonRule,
    CoverageDifference,
    DataIntegrityError,
    FitMetrics,
    FrozenRecord,
    ItemCount,
    Means,
    Metric,
    OperatingPoint,
    Rotation,
    RotationLab,
    Share,
    Switch,
)


class FitEvaluation(FrozenRecord):
    provider: RotationLab
    calibration_runs: ItemCount
    benign_runs: ItemCount
    positive_runs: ItemCount
    supported: Switch
    metrics: Mapping[ComparisonRule, FitMetrics]


class RuleSummary(FrozenRecord):
    means: Means
    weakest_provider_coverage: Share
    above_alert_rate: Mapping[OperatingPoint, ItemCount]


class PairedGain(FrozenRecord):
    mean_difference: CoverageDifference
    median_difference: CoverageDifference
    wins: ItemCount
    losses: ItemCount
    ties: ItemCount


class EvaluationReport(FrozenRecord):
    supported_fits: ItemCount
    rules: Mapping[ComparisonRule, RuleSummary]
    gains: Mapping[ComparisonRule, PairedGain]
    gains_by_provider: Mapping[Architecture, Mapping[ComparisonRule, PairedGain]]
    providers: Mapping[Architecture, Mapping[ComparisonRule, Means]]
    recipients: Mapping[Architecture, Mapping[ComparisonRule, Means]]
    results: tuple[FitEvaluation, ...]


def _covered(fit: FitEvaluation, rule: ComparisonRule) -> Share:
    value = fit.metrics[rule][OperatingPoint.RANKING][Metric.MATCHED_COVERAGE]
    if value is None:
        raise DataIntegrityError(f"A supported fit has no coverage for {rule}: {fit.provider}")
    return value


def _means(groups: Collection[list[FitEvaluation]], rule: ComparisonRule) -> Means:
    total = sum(map(len, groups))
    means: dict[OperatingPoint, dict[Metric, Share]] = {}
    for point, metrics in next(iter(groups))[0].metrics[rule].items():
        means[point] = {}
        for metric in metrics:
            values = [
                [value for fit in fits if (value := fit.metrics[rule][point][metric]) is not None]
                for fits in groups
            ]
            if sum(map(len, values)) == total:
                means[point][metric] = Share(fmean(map(fmean, values)))
    return means


def _above_alert_rate(
    fits: list[FitEvaluation], rule: ComparisonRule, means: Means
) -> Mapping[OperatingPoint, ItemCount]:
    limit = study_config().calibration.alert_rate
    counts: dict[OperatingPoint, ItemCount] = {}
    for point, found in means.items():
        if Metric.FALSE_ALERTS in found:
            alerts = [fit.metrics[rule][point][Metric.FALSE_ALERTS] for fit in fits]
            exceeding = [value for value in alerts if value is not None and value > limit]
            counts[point] = ItemCount(len(exceeding))
    return counts


def _rule_summary(rotations: Collection[list[FitEvaluation]], rule: ComparisonRule) -> RuleSummary:
    means = _means(rotations, rule)
    fits = [fit for group in rotations for fit in group]
    weakest = [min(_covered(fit, rule) for fit in group) for group in rotations]
    return RuleSummary(
        means=means,
        weakest_provider_coverage=Share(fmean(weakest)),
        above_alert_rate=_above_alert_rate(fits, rule, means),
    )


def _gain(fits: list[FitEvaluation], rule: ComparisonRule) -> PairedGain:
    differences = [_covered(fit, ComparisonRule.FEDCUEGUARD) - _covered(fit, rule) for fit in fits]
    return PairedGain(
        mean_difference=CoverageDifference(fmean(differences)),
        median_difference=CoverageDifference(median(differences)),
        wins=ItemCount(sum(value > 0 for value in differences)),
        losses=ItemCount(sum(value < 0 for value in differences)),
        ties=ItemCount(sum(value == 0 for value in differences)),
    )


def _by_recipient(
    results: tuple[FitEvaluation, ...],
) -> Mapping[Architecture, Mapping[ComparisonRule, Means]]:
    recipients: dict[Architecture, dict[Rotation, list[FitEvaluation]]] = {}
    for fit in results:
        rotations = recipients.setdefault(fit.provider.rotation.recipient, {})
        rotations.setdefault(fit.provider.rotation, []).append(fit)
    return {
        recipient: {
            rule: _means(rotations.values(), rule)
            for rule in next(iter(rotations.values()))[0].metrics
        }
        for recipient, rotations in recipients.items()
    }


def _gains_by_provider(
    providers: Mapping[Architecture, list[FitEvaluation]], comparators: list[ComparisonRule]
) -> Mapping[Architecture, Mapping[ComparisonRule, PairedGain]]:
    return {
        lab: {rule: _gain(fits, rule) for rule in comparators} for lab, fits in providers.items()
    }


@step
def summarize(results: tuple[FitEvaluation, ...]) -> EvaluationReport:
    supported = [fit for fit in results if fit.supported]
    rotations: dict[Rotation, list[FitEvaluation]] = {}
    providers: dict[Architecture, list[FitEvaluation]] = {}
    for fit in supported:
        rotations.setdefault(fit.provider.rotation, []).append(fit)
        providers.setdefault(fit.provider.lab, []).append(fit)
    rules = tuple(supported[0].metrics) if supported else ()
    comparators = [rule for rule in rules if rule is not ComparisonRule.FEDCUEGUARD]
    return EvaluationReport(
        supported_fits=ItemCount(len(supported)),
        rules={rule: _rule_summary(rotations.values(), rule) for rule in rules},
        gains={rule: _gain(supported, rule) for rule in comparators},
        gains_by_provider=_gains_by_provider(providers, comparators),
        providers={
            lab: {rule: _means([fits], rule) for rule in rules} for lab, fits in providers.items()
        },
        recipients=_by_recipient(results),
        results=results,
    )

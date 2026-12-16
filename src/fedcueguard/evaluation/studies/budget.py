from collections.abc import Sequence
from statistics import median

from fedcueguard.evaluation.compact import mean_metrics
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    BudgetVariant,
    ByteCount,
    FitMetrics,
    FrozenRecord,
    ItemCount,
    Means,
    Rotation,
    Switch,
)


class BudgetFit(FrozenRecord):
    variant: BudgetVariant
    metrics: FitMetrics
    size: ByteCount


class RotationBudget(FrozenRecord):
    rotation: Rotation
    supported: Switch
    fits: tuple[BudgetFit, ...]


class ForestSize(FrozenRecord):
    smallest: ByteCount
    median: ByteCount
    largest: ByteCount


class BudgetSummary(FrozenRecord):
    variant: BudgetVariant
    means: Means
    size: ForestSize


class BudgetReport(FrozenRecord):
    supported_fits: ItemCount
    variants: tuple[BudgetSummary, ...]
    results: tuple[RotationBudget, ...]


def _fits(results: Sequence[RotationBudget], variant: BudgetVariant) -> list[BudgetFit]:
    return [fit for result in results for fit in result.fits if fit.variant == variant]


def _summary(results: Sequence[RotationBudget], variant: BudgetVariant) -> BudgetSummary:
    fits = _fits(results, variant)
    sizes = sorted(fit.size for fit in fits)
    return BudgetSummary(
        variant=variant,
        means=mean_metrics([fit.metrics for fit in fits]),
        size=ForestSize(
            smallest=sizes[0], median=ByteCount(round(median(sizes))), largest=sizes[-1]
        ),
    )


@step
def summarize_budget(results: tuple[RotationBudget, ...]) -> BudgetReport:
    supported = [result for result in results if result.supported]
    return BudgetReport(
        supported_fits=ItemCount(len(supported)),
        variants=tuple(_summary(supported, fit.variant) for fit in results[0].fits),
        results=results,
    )

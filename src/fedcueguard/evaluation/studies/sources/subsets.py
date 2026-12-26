from collections.abc import Sequence

from fedcueguard.evaluation.compact import mean_metrics, variant_metrics
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    FitMetrics,
    FrozenRecord,
    ItemCount,
    Means,
    Rotation,
    SubsetVariant,
    Switch,
)


class SubsetFits(FrozenRecord):
    variant: SubsetVariant
    fits: tuple[FitMetrics, ...]


class RotationSubsets(FrozenRecord):
    rotation: Rotation
    supported: Switch
    results: tuple[SubsetFits, ...]


class SubsetSummary(FrozenRecord):
    variant: SubsetVariant
    means: Means


class SubsetReport(FrozenRecord):
    supported_fits: ItemCount
    variants: tuple[SubsetSummary, ...]
    results: tuple[RotationSubsets, ...]


def _summary(results: Sequence[RotationSubsets], variant: SubsetVariant) -> SubsetSummary:
    return SubsetSummary(
        variant=variant,
        means=mean_metrics([variant_metrics(result.results, variant) for result in results]),
    )


@step
def summarize_subsets(results: tuple[RotationSubsets, ...]) -> SubsetReport:
    supported = [result for result in results if result.supported]
    return SubsetReport(
        supported_fits=ItemCount(len(supported)),
        variants=tuple(_summary(supported, item.variant) for item in results[0].results),
        results=results,
    )

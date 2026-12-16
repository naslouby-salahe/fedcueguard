from collections.abc import Sequence

from fedcueguard.evaluation.compact import layout_means, mean_metrics
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    FitMetrics,
    ForestVariant,
    FrozenRecord,
    ItemCount,
    Means,
    Rotation,
    Switch,
)


class ForestFits(FrozenRecord):
    variant: ForestVariant
    fits: tuple[FitMetrics, ...]


class RotationForests(FrozenRecord):
    rotation: Rotation
    supported: Switch
    results: tuple[ForestFits, ...]


class ForestSummary(FrozenRecord):
    variant: ForestVariant
    means: Means


class ForestReport(FrozenRecord):
    supported_fits: ItemCount
    variants: tuple[ForestSummary, ...]
    results: tuple[RotationForests, ...]


def _rotation_metrics(result: RotationForests, variant: ForestVariant) -> FitMetrics:
    found = next(item for item in result.results if item.variant == variant)
    return layout_means(found.fits)


def _summary(results: Sequence[RotationForests], variant: ForestVariant) -> ForestSummary:
    return ForestSummary(
        variant=variant,
        means=mean_metrics([_rotation_metrics(result, variant) for result in results]),
    )


@step
def summarize_forests(results: tuple[RotationForests, ...]) -> ForestReport:
    supported = [result for result in results if result.supported]
    return ForestReport(
        supported_fits=ItemCount(len(supported)),
        variants=tuple(_summary(supported, item.variant) for item in results[0].results),
        results=results,
    )

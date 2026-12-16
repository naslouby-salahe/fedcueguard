from collections.abc import Sequence

from fedcueguard.evaluation.compact import mean_metrics, variant_metrics
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    FaultVariant,
    FitMetrics,
    FrozenRecord,
    ItemCount,
    Means,
    Rotation,
    Switch,
)


class FaultFits(FrozenRecord):
    variant: FaultVariant
    fits: tuple[FitMetrics, ...]


class RotationFaults(FrozenRecord):
    rotation: Rotation
    supported: Switch
    results: tuple[FaultFits, ...]


class FaultSummary(FrozenRecord):
    variant: FaultVariant
    means: Means


class FaultReport(FrozenRecord):
    supported_fits: ItemCount
    variants: tuple[FaultSummary, ...]
    results: tuple[RotationFaults, ...]


def _summary(results: Sequence[RotationFaults], variant: FaultVariant) -> FaultSummary:
    return FaultSummary(
        variant=variant,
        means=mean_metrics([variant_metrics(result.results, variant) for result in results]),
    )


@step
def summarize_faults(results: tuple[RotationFaults, ...]) -> FaultReport:
    supported = [result for result in results if result.supported]
    return FaultReport(
        supported_fits=ItemCount(len(supported)),
        variants=tuple(_summary(supported, item.variant) for item in results[0].results),
        results=results,
    )

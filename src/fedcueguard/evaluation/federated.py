from collections.abc import Sequence

from fedcueguard.evaluation.compact import mean_metrics, variant_metrics
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    FederatedVariant,
    FitMetrics,
    FrozenRecord,
    ItemCount,
    Means,
    Rotation,
    Switch,
)


class FederatedFits(FrozenRecord):
    variant: FederatedVariant
    fits: tuple[FitMetrics, ...]


class RotationFederated(FrozenRecord):
    rotation: Rotation
    supported: Switch
    results: tuple[FederatedFits, ...]


class FederatedSummary(FrozenRecord):
    variant: FederatedVariant
    means: Means


class FederatedReport(FrozenRecord):
    supported_fits: ItemCount
    variants: tuple[FederatedSummary, ...]
    results: tuple[RotationFederated, ...]


def _summary(results: Sequence[RotationFederated], variant: FederatedVariant) -> FederatedSummary:
    return FederatedSummary(
        variant=variant,
        means=mean_metrics([variant_metrics(result.results, variant) for result in results]),
    )


@step
def summarize_federated(results: tuple[RotationFederated, ...]) -> FederatedReport:
    supported = [result for result in results if result.supported]
    return FederatedReport(
        supported_fits=ItemCount(len(supported)),
        variants=tuple(_summary(supported, item.variant) for item in results[0].results),
        results=results,
    )
